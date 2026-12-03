"""视频维护小闭环验证：上传 → 解析 → 入库 → 可检索 → 可删除。

这是「个人上传视频维护」的核心链路，用真实文件跑一遍。

用法：
    python scripts/test_assets.py
    python scripts/test_assets.py --video "C:\\path\\to\\video.mp4"
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
USER = "asset-test"
DEFAULT_VIDEO = Path(
    os.getenv("TEST_VIDEO", "videos/[028]--2.3.1 同步与互斥的基本概念.mp4")
)

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", default=str(DEFAULT_VIDEO))
    parser.add_argument("--timeout", type=int, default=900, help="解析最长等待秒数")
    args = parser.parse_args()

    video = Path(args.video)
    print("=" * 72)
    print("视频维护小闭环验证")
    print("=" * 72)
    print(f"视频: {video}")
    print(f"大小: {video.stat().st_size / 1024 / 1024:.1f} MB" if video.exists() else "❌ 文件不存在")
    if not video.exists():
        return 1

    aid = ""

    # ---------- 1. 上传 ----------
    print("\n[1] 上传")
    with httpx.Client(timeout=300) as c:
        with open(video, "rb") as f:
            r = c.post(
                f"{BASE}/api/assets/upload",
                files={"file": (video.name, f, "video/mp4")},
                data={"title": "同步与互斥的基本概念", "user_id": USER, "auto_analyze": "true"},
            )
        if r.status_code != 200:
            print(f"  ✗ 上传失败 HTTP {r.status_code}: {r.text[:200]}")
            return 1
        asset = r.json()
        aid = asset["id"]
        print(f"    asset_id: {aid}")
        print(f"    status  : {asset['status']} ({asset.get('status_label')})")
        print(f"    大小    : {asset['size_bytes'] / 1024 / 1024:.1f} MB")
        print(f"    去重    : {asset.get('dedup')}")
        check("上传成功", bool(aid))
        check("初始状态 UPLOADED 或已开始", asset["status"] in ("UPLOADED", "ANALYZING"))

    # ---------- 2. 轮询解析进度 ----------
    print("\n[2] 解析进度（后台任务）")
    last_stage = ""
    t0 = time.time()
    final = None
    with httpx.Client(timeout=60) as c:
        while time.time() - t0 < args.timeout:
            st = c.get(f"{BASE}/api/assets/{aid}/status", params={"user_id": USER}).json()
            stage = st.get("stage") or ""
            if stage and stage != last_stage:
                print(
                    f"    [{int(time.time() - t0):>3}s] {st['status']:<9} "
                    f"{stage:<9} {st.get('stage_label') or '':<12} "
                    f"progress={st['progress']:.0%}"
                )
                last_stage = stage
            if st["status"] in ("READY", "FAILED"):
                final = st
                break
            time.sleep(2)

    if final is None:
        print(f"  ✗ 超时（{args.timeout}s）未完成")
        return 1

    print(f"    最终状态: {final['status']} ({final.get('status_label')})")
    if final["status"] == "FAILED":
        print(f"    错误: {final.get('error_message')}")
        check("解析成功", False, final.get("error_message", ""))
        return 1
    check("解析成功", final["status"] == "READY")
    check("产出知识点", final["node_count"] > 0, f"{final['node_count']} 个")

    # ---------- 3. 入库检查 ----------
    print("\n[3] 入库检查")
    with httpx.Client(timeout=30) as c:
        detail = c.get(f"{BASE}/api/assets/{aid}", params={"user_id": USER}).json()
        slug = detail.get("slug")
        print(f"    slug       : {slug}")
        print(f"    知识点数   : {detail.get('node_count')}")
        print(f"    时长       : {detail.get('duration')}s")
        print(f"    形态判定   : {detail.get('content_kind')} ({detail.get('kind_reason')}）")
        check("slug 已写入", bool(slug))
        check("时长已写入", (detail.get("duration") or 0) > 0)

        # 课程入库了没
        nodes_r = c.get(f"{BASE}/api/courses/{slug}/nodes")
        check("知识点已入库", nodes_r.status_code == 200, f"HTTP {nodes_r.status_code}")
        if nodes_r.status_code == 200:
            nodes = nodes_r.json()
            print(f"    接口返回   : {nodes.get('node_count')} 个知识点")
            for n in (nodes.get("nodes") or [])[:3]:
                print(f"      #{n['index']} {n['title'][:30]} [{n['start']:.0f}-{n['end']:.0f}s]")

    # ---------- 4. 可检索 ----------
    print("\n[4] 可检索（向量索引）")
    with httpx.Client(timeout=60) as c:
        q = "什么是同步和互斥？"
        r = c.get(f"{BASE}/api/courses/search", params={"q": q, "course_id": slug, "top_k": 3})
        hits = r.json().get("results", []) if r.status_code == 200 else []
        print(f"    查询「{q}」→ {len(hits)} 条")
        for h in hits[:2]:
            print(f"      {h.get('course_title') or h['course_id']} #{h['node_index']} "
                  f"{h['title'][:24]} @{h['start']:.0f}s score={h['score']:.3f}")
        check("检索有结果", len(hits) > 0)

    # ---------- 5. 删除 ----------
    print("\n[5] 删除")
    with httpx.Client(timeout=60) as c:
        d = c.delete(f"{BASE}/api/assets/{aid}", params={"user_id": USER})
        check("删除成功", d.status_code == 200, f"HTTP {d.status_code}")
        after = c.get(f"{BASE}/api/assets/{aid}", params={"user_id": USER})
        check("删除后查不到", after.status_code == 404, f"HTTP {after.status_code}")

    print("\n" + "=" * 72)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ 视频维护小闭环通过")
    print("  上传 → 后台解析 → 状态可见 → 入库 → 可检索 → 可删除")
    return 0


if __name__ == "__main__":
    sys.exit(main())

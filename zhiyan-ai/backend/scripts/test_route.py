"""路由验证（用 httpx 保证 UTF-8，避免 PowerShell 编码问题）。"""
from __future__ import annotations

import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> int:
    cases = [
        ("这里讲的什么？", "course", "keyword"),
        ("刚才那句什么意思？", "course", "keyword"),
        ("这一段在讲啥", "course", "keyword"),
        ("老师说的这个知识点是什么", "course", "keyword"),
        ("平台上有哪些课程？", "summary", "keyword"),
        ("哪门课讲过 PV 操作？", "summary", "keyword"),
        ("我的笔记里有没有 PV？", "summary", "keyword"),
        ("我学到哪了？", "summary", "keyword"),
        ("随便聊聊天气", "summary", None),  # 走 LLM 兜底
    ]

    print("=" * 68)
    print("意图路由验证")
    print("=" * 68)

    failures = []
    with httpx.Client(timeout=60) as c:
        for q, expect_target, expect_source in cases:
            t0 = time.perf_counter()
            r = c.post(f"{BASE}/api/chat/route", json={"message": q}).json()
            ms = round((time.perf_counter() - t0) * 1000)
            target = r.get("target")
            source = r.get("source")
            ok_t = target == expect_target
            ok_s = expect_source is None or source == expect_source
            flag = "✓" if ok_t and ok_s else "✗"
            print(f"  {flag} 「{q}」→ {target}/{source} ({ms}ms)  期望 {expect_target}/{expect_source or '任意'}")
            if not (ok_t and ok_s):
                failures.append(f"{q}: {target}/{source}")

    print("\n" + "=" * 68)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ 路由全部正确")
    return 0


if __name__ == "__main__":
    sys.exit(main())

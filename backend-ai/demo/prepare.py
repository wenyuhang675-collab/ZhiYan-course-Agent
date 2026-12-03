"""准备演示页数据：扫描 backend/video_out/ 下每个视频目录，汇总成课程清单。

产出：
  demo/data/courses.json          课程清单（供前端选择器使用）
  demo/data/<slug>/nodes.json     该视频的知识点
  demo/data/<slug>/frames/*.png   节点 PPT 帧图
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from videos import load as load_videos  # noqa: E402

BACKEND = Path(__file__).resolve().parent.parent
VIDEO_OUT = BACKEND / "video_out"
DEMO = Path(__file__).resolve().parent
DATA = DEMO / "data"


def prepare_one(slug: str, meta: dict) -> dict | None:
    src = VIDEO_OUT / slug / "nodes.json"
    if not src.exists():
        print(f"  跳过 {slug}：缺 {src}")
        return None

    payload = json.loads(src.read_text(encoding="utf-8"))
    out_dir = DATA / slug
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    nodes = []
    for n in payload["nodes"]:
        idx = n["index"]
        frame_src = Path(n.get("frame_path") or "")
        frame_name = ""
        if frame_src.exists():
            frame_name = f"node_{idx:03d}.png"
            shutil.copy2(frame_src, frames_dir / frame_name)
        nodes.append(
            {
                "index": idx,
                "start": n["start"],
                "end": n["end"],
                "duration": n["duration"],
                "title": n["title"],
                "summary": n["summary"],
                "key_points": n["key_points"],
                "terms": n["terms"],
                "slide_text": n["slide_text"],
                "narration": n["narration"],
                "teacher_additions": n["teacher_additions"],
                "ocr_confidence": n["ocr_confidence"],
                "merged_count": len(n.get("merged_from") or []) + 1,
                "frame": frame_name,
            }
        )

    # 用清单里的路径优先；否则回退到 nodes.json 里记录的 source_path
    video_path = meta.get("video") or payload.get("source_path", "")
    out = {
        "slug": slug,
        "title": meta.get("title") or payload.get("source", slug),
        "course": meta.get("course", ""),
        "note": meta.get("note", ""),
        "source": payload.get("source", ""),
        "video_exists": bool(video_path) and Path(video_path).exists(),
        "duration": payload["duration"],
        "node_count": len(nodes),
        "nodes": nodes,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "nodes.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"  ✓ {slug:<18} {len(nodes):>2} 个知识点  {out['title']}")
    return out


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    videos = load_videos()

    print("准备演示数据")
    print("=" * 62)
    courses = []
    # 以 video_out 下实际存在的目录为准，清单只提供元信息
    for slug in sorted(p.name for p in VIDEO_OUT.iterdir() if p.is_dir()):
        meta = videos.get(slug, {})
        item = prepare_one(slug, meta)
        if item:
            courses.append(
                {
                    "slug": slug,
                    "title": item["title"],
                    "course": item["course"],
                    "note": item["note"],
                    "source": item["source"],
                    "duration": item["duration"],
                    "node_count": item["node_count"],
                    "video_exists": item["video_exists"],
                }
            )

    (DATA / "courses.json").write_text(
        json.dumps({"courses": courses}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print("=" * 62)
    print(f"共 {len(courses)} 个视频，清单已写入 {DATA / 'courses.json'}")
    return 0 if courses else 1


if __name__ == "__main__":
    sys.exit(main())

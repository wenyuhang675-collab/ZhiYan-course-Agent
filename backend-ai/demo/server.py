"""只读演示页服务：把 P1 解析出的知识点与视频并排展示。

支持多个视频（slug 区分）。

- GET /                            演示页
- GET /api/courses                 课程清单
- GET /api/courses/{slug}/nodes    某视频的知识点
- GET /data/{slug}/frames/{name}   节点 PPT 帧图
- GET /media/{slug}/video          视频（**支持 Range**，否则浏览器无法拖进度条）

用法：
    python demo/server.py                 # http://127.0.0.1:8100
    python demo/server.py --port 8200
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
import httpx
import uvicorn

DEMO_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DEMO_DIR))

from videos import load as load_videos  # noqa: E402

DATA_DIR = DEMO_DIR / "data"
COURSES_JSON = DATA_DIR / "courses.json"
CHUNK = 1024 * 1024

app = FastAPI(title="知言 · 知识点解析演示")


def _resolve_video(slug: str) -> Path:
    """定位视频文件：优先清单，其次该视频目录下 nodes.json 记录的 source_path。"""
    meta = load_videos().get(slug)
    if meta and meta.get("video") and Path(meta["video"]).exists():
        return Path(meta["video"])

    nodes_json = DATA_DIR / slug / "nodes.json"
    if nodes_json.exists():
        payload = json.loads(nodes_json.read_text(encoding="utf-8"))
        sp = payload.get("source_path") or ""
        if sp and Path(sp).exists():
            return Path(sp)

    # 最后回退：清单里即使不存在也返回，便于报错信息更明确
    if meta and meta.get("video"):
        return Path(meta["video"])
    raise HTTPException(404, f"找不到视频: {slug}")


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    page = DEMO_DIR / "index.html"
    if not page.exists():
        raise HTTPException(404, "index.html 不存在")
    return HTMLResponse(page.read_text(encoding="utf-8"))


@app.get("/api/courses")
def courses() -> dict:
    if not COURSES_JSON.exists():
        raise HTTPException(404, "courses.json 不存在，请先运行 demo/prepare.py")
    return json.loads(COURSES_JSON.read_text(encoding="utf-8"))


@app.get("/api/courses/{slug}/nodes")
def nodes(slug: str) -> dict:
    path = DATA_DIR / Path(slug).name / "nodes.json"
    if not path.exists():
        raise HTTPException(404, f"知识点数据不存在: {slug}")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/data/{slug}/frames/{name}")
def frame(slug: str, name: str) -> FileResponse:
    safe_slug = Path(slug).name
    safe_name = Path(name).name
    path = DATA_DIR / safe_slug / "frames" / safe_name
    if not path.exists():
        raise HTTPException(404, f"帧图不存在: {safe_name}")
    return FileResponse(path, media_type="image/png")


@app.get("/media/{slug}/video")
def video(slug: str, request: Request):
    """带 Range 支持的视频流，浏览器才能 seek。"""
    path = _resolve_video(slug)
    if not path.exists():
        raise HTTPException(404, f"视频文件不存在: {path}")

    file_size = path.stat().st_size
    range_header = request.headers.get("range")

    if not range_header:
        return FileResponse(path, media_type="video/mp4", headers={"Accept-Ranges": "bytes"})

    try:
        _units, _, rng = range_header.partition("=")
        start_s, _, end_s = rng.partition("-")
        start = int(start_s) if start_s else 0
        end = int(end_s) if end_s else file_size - 1
    except ValueError:
        raise HTTPException(416, "Range 头格式错误") from None

    start = max(0, start)
    end = min(end, file_size - 1)
    if start > end:
        raise HTTPException(416, "Range 越界")

    length = end - start + 1

    def iter_chunk():
        with path.open("rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                data = fh.read(min(CHUNK, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    return StreamingResponse(
        iter_chunk(),
        status_code=206,
        media_type="video/mp4",
        headers={
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
        },
    )


# ---------------- 笔记代理（转发到 Zhiyan 后端，保持同源） ----------------

BACKEND = "http://127.0.0.1:8000"


async def _forward(method: str, path: str, params: dict | None = None, json_body: dict | None = None):
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.request(
                method, f"{BACKEND}{path}", params=params, json=json_body
            )
    except httpx.ConnectError:
        raise HTTPException(503, "知识服务未启动：请先运行 backend 的 uvicorn（端口 8000）") from None
    if resp.status_code >= 400:
        detail = resp.text[:200]
        try:
            detail = resp.json().get("detail", detail)
        except Exception:  # noqa: BLE001
            pass
        raise HTTPException(resp.status_code, detail)
    return resp.json()


@app.get("/api/notes")
async def proxy_list_notes(course_id: str | None = None, keyword: str = "", limit: int = 100):
    params: dict = {"limit": limit}
    if course_id:
        params["course_id"] = course_id
    if keyword:
        params["keyword"] = keyword
    return await _forward("GET", "/api/notes", params=params)


@app.get("/api/notes/stats")
async def proxy_note_stats():
    return await _forward("GET", "/api/notes/stats")


@app.get("/api/notes/search")
async def proxy_search_notes(q: str, course_id: str | None = None, top_k: int = 5):
    params: dict = {"q": q, "top_k": top_k}
    if course_id:
        params["course_id"] = course_id
    return await _forward("GET", "/api/notes/search", params=params)


@app.post("/api/notes")
async def proxy_create_note(request: Request):
    body = await request.json()
    return await _forward("POST", "/api/notes", json_body=body)


@app.delete("/api/notes/{note_id}")
async def proxy_delete_note(note_id: str):
    return await _forward("DELETE", f"/api/notes/{note_id}")


@app.get("/api/health")
def health() -> dict:
    result: dict = {"ok": COURSES_JSON.exists(), "courses": []}
    if COURSES_JSON.exists():
        payload = json.loads(COURSES_JSON.read_text(encoding="utf-8"))
        for c in payload.get("courses", []):
            try:
                v = _resolve_video(c["slug"])
                exists = v.exists()
            except HTTPException:
                exists = False
            result["courses"].append({"slug": c["slug"], "video_ok": exists})
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8100)
    args = parser.parse_args()

    print("=" * 62)
    print("知言 · 知识点解析演示页")
    print("=" * 62)
    if COURSES_JSON.exists():
        payload = json.loads(COURSES_JSON.read_text(encoding="utf-8"))
        for c in payload.get("courses", []):
            try:
                ok = _resolve_video(c["slug"]).exists()
            except HTTPException:
                ok = False
            print(f"  {c['slug']:<20} {c['node_count']:>2} 知识点  视频={'✓' if ok else '✗'}  {c['title']}")
    else:
        print("  ✗ courses.json 不存在，请先运行 demo/prepare.py")
    print(f"\n打开： http://{args.host}:{args.port}")
    print("=" * 62)

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())

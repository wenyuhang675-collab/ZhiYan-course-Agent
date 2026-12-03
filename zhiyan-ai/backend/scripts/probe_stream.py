"""检测 SSE token 是否真流式（逐块到达），并对比直连与 Vite 代理。"""
from __future__ import annotations

import json
import sys
import time

import httpx


def probe(base: str, label: str) -> None:
    print(f"\n=== {label} ({base}) ===")
    payload = {"message": "什么是 RAG 的双阶段架构？", "course_id": "all-in-rag"}
    arrivals: list[tuple[float, str]] = []
    t0 = time.perf_counter()

    try:
        with httpx.Client(timeout=180) as client:
            with client.stream("POST", f"{base}/api/chat/stream", json=payload) as resp:
                print(f"  status={resp.status_code}")
                print(f"  content-type={resp.headers.get('content-type')}")
                print(f"  content-encoding={resp.headers.get('content-encoding')}")
                name = "message"
                for line in resp.iter_lines():
                    if line.startswith("event:"):
                        name = line[6:].strip()
                    elif line.startswith("data:") and name == "token":
                        try:
                            data = json.loads(line[5:].strip())
                        except json.JSONDecodeError:
                            continue
                        arrivals.append((time.perf_counter() - t0, data.get("text", "")))
    except Exception as exc:  # noqa: BLE001
        print(f"  ERROR: {type(exc).__name__}: {exc}")
        return

    if not arrivals:
        print("  ✗ 没有收到 token")
        return

    total = t0 and arrivals[-1][0]
    span = arrivals[-1][0] - arrivals[0][0]
    print(f"  token 数    : {len(arrivals)}")
    print(f"  首 token 于 : {arrivals[0][0]:.2f}s")
    print(f"  末 token 于 : {arrivals[-1][0]:.2f}s")
    print(f"  流式跨度    : {span:.2f}s")
    print(f"  平均间隔    : {span / max(len(arrivals) - 1, 1) * 1000:.0f}ms")
    print(f"  前 12 个到达时刻: {[round(t, 2) for t, _ in arrivals[:12]]}")
    if span < 0.5:
        print("  ⚠ 所有 token 在极短时间内到达 → 被缓冲，不是真流式")
    else:
        print("  ✓ 逐步到达，是真流式")


def main() -> int:
    print("=" * 60)
    print("SSE 流式时序检测")
    print("=" * 60)
    probe("http://127.0.0.1:8000", "直连后端")
    probe("http://127.0.0.1:5173", "经 Vite 代理")
    return 0


if __name__ == "__main__":
    sys.exit(main())

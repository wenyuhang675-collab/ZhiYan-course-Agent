"""诊断：为什么上下文条落后于视频进度。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
DEADLOCK = "8959e440-c534-11f0-bbfe-d4939027e4ff"


def main() -> int:
    user = json.loads(
        (Path(__file__).resolve().parent / "_test_user.json").read_text(encoding="utf-8-sig")
    )
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME)
        pg = b.new_page(viewport={"width": 1600, "height": 950})

        # 记录所有 node-at 请求
        reqs: list[str] = []
        pg.on("request", lambda r: reqs.append(r.url) if "node-at" in r.url else None)

        pg.goto("http://127.0.0.1:5173", wait_until="domcontentloaded", timeout=60000)
        pg.evaluate(
            """(u) => localStorage.setItem('digital-human-auth', JSON.stringify({
                token: u.token, user: { id: u.userId, email: u.email } }))""",
            user,
        )
        pg.goto(f"http://127.0.0.1:5173/player/{DEADLOCK}", wait_until="networkidle", timeout=60000)
        pg.wait_for_timeout(4000)

        print("[1] 用真实播放推进到 523s 附近")
        # 先播放再跳转，模拟真实行为
        pg.evaluate("() => document.querySelector('video').play()")
        pg.wait_for_timeout(1500)
        pg.evaluate("() => { document.querySelector('video').currentTime = 523; }")
        pg.wait_for_timeout(3000)
        pg.evaluate("() => document.querySelector('video').pause()")

        vt = pg.evaluate("() => document.querySelector('video').currentTime")
        print(f"    video.currentTime = {vt:.2f}")

        print("\n[2] 页面上的捕获上下文条")
        ctx = pg.evaluate("""() => {
            const spans = [...document.querySelectorAll('span')];
            const times = spans.map(s => s.textContent.trim()).filter(t => /^\\d{2}:\\d{2}(–|$)/.test(t));
            const titles = spans.map(s => s.textContent.trim())
                .filter(t => t && t.length < 40 && (t.includes('死锁') || t.includes('条件') || t.includes('定位')));
            return { times: times.slice(0, 4), titles: titles.slice(0, 6) };
        }""")
        print(f"    时间文本: {ctx['times']}")
        print(f"    标题文本: {ctx['titles']}")

        print("\n[3] node-at 请求记录")
        for r in reqs:
            q = r.split("?")[1] if "?" in r else ""
            print(f"    {q}")

        print("\n[4] 手动请求 node-at 验证后端")
        for sec in (520.5, 520.97, 523, 600):
            data = pg.evaluate(
                """async (s) => {
                    const r = await fetch('/api/ai/courses/8959e440-c534-11f0-bbfe-d4939027e4ff/node-at?seconds=' + s);
                    const j = await r.json();
                    return { sec: s, idx: j.node ? j.node.index : null, title: j.node ? j.node.title : null };
                }""",
                sec,
            )
            print(f"    seconds={sec} → #{data['idx']} {data['title']}")

        print("\n[5] 截图")
        pg.screenshot(path=r"D:\rag\Zhiyan-Agent\docs\demo_shots\p3-debug.png")

        b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

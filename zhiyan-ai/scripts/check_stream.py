"""验证前端流式渲染：不发消息前的空态 → 发送 → 观察正文是否逐步增长。"""
from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
URL = "http://127.0.0.1:5173"


def main() -> int:
    errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1440, "height": 920})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        print("[1] 打开页面")
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1200)
        print(f"    title={page.title()}")

        print("[2] 发送问题（不切换会话，观察是否实时渲染）")
        ta = page.locator("textarea").first
        ta.fill("什么是 RAG 的双阶段架构？")
        ta.press("Enter")

        # 采样：每 400ms 记录一次消息区文本长度，看是否增长
        samples: list[int] = []
        for i in range(30):
            page.wait_for_timeout(400)
            # 取中间对话区的文本（排除输入框）
            try:
                txt = page.locator("main").inner_text()
            except Exception:  # noqa: BLE001
                txt = ""
            samples.append(len(txt))
            if i > 6 and samples[-1] > samples[0] and len(samples) > 3:
                pass

        print(f"    文本长度采样: {samples}")
        growth_points = sum(
            1 for a, b in zip(samples, samples[1:]) if b > a
        )
        print(f"    增长次数: {growth_points} 次")

        print("[3] 等待完成")
        try:
            page.wait_for_selector("button:has-text('发送')", timeout=90000)
            print("    完成")
        except Exception as exc:  # noqa: BLE001
            print(f"    超时: {exc}")
        page.wait_for_timeout(1500)

        body = page.locator("main").inner_text()
        print(f"\n[4] 结果检查")
        print(f"    正文长度: {len(body)}")
        print(f"    含 '双阶段': {'双阶段' in body}")
        print(f"    含工具卡片: {'检索课程知识库' in body}")
        right = page.locator("aside").last.inner_text()
        print(f"    右栏引用: {'知识来源' in right} | 片段数≈{right.count('相关度')}")

        realtime = growth_points >= 3
        print(f"\n[5] 实时渲染判定: {'✓ 是（文本逐步增长）' if realtime else '✗ 否（一次性出现）'}")
        print(f"[6] 控制台错误: {len(errors)}")
        for e in errors[:5]:
            print(f"    ! {e[:160]}")

        browser.close()

    ok = realtime and "双阶段" in body and len(errors) == 0
    print("\n" + ("✓ 通过" if ok else "✗ 未通过"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

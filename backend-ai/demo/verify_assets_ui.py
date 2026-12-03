"""「我的视频」页验证：上传 → 进度 → 完成。

验证点：
  1. 页面能打开、导航有入口
  2. 选择文件能上传（用 Playwright 注入文件）
  3. 上传后出现资产卡片，状态推进
  4. 解析完成后显示知识点数与「去学习」按钮
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)

# 用最小的那个视频，解析快
VIDEO = Path(str(Path(os.getenv("VIDEO_DIR", "videos")) / "[039]--2.4.1 死锁的概念.mp4"))


def main() -> int:
    user = json.loads(
        (Path(__file__).resolve().parent / "_test_user.json").read_text(encoding="utf-8-sig")
    )
    errors: list[str] = []
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> bool:
        print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
        if not ok:
            failures.append(label)
        return ok

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1600, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        print("[1] 打开「我的视频」页")
        page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded", timeout=60000)
        page.evaluate(
            """(u) => localStorage.setItem('digital-human-auth', JSON.stringify({
                token: u.token, user: { id: u.userId, email: u.email, nickname: 'AI测试' } }))""",
            user,
        )
        page.goto("http://127.0.0.1:5173/my-videos", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        print(f"    标题: {page.title()}")

        body = page.inner_text("body")
        check("页面已加载", "视频管理" in body or "我的视频" in body)
        check("导航有我的视频", "我的视频" in body)
        check("有上传区", "拖拽视频" in body or "点击选择文件" in body)
        page.screenshot(path=str(OUT / "asset-1-page.png"))
        print("    截图 asset-1-page.png")

        print("\n[2] 选择文件上传")
        # 用 file input 注入文件
        file_input = page.locator("input[type=file]").first
        if file_input.count() == 0:
            failures.append("找不到文件输入框")
            browser.close()
            return 1

        file_input.set_input_files(str(VIDEO))

        # 等上传完成（上传区消失）→ 资产卡片出现
        try:
            page.wait_for_selector("text=去学习", timeout=420000, state="attached")
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2000)

        body2 = page.inner_text("body")
        # 资产卡片判据：出现「已上传/解析中/已完成」这类状态标签
        has_card = any(k in body2 for k in ("解析中", "已完成", "待解析", "解析失败"))
        check("上传后出现资产卡片", has_card)
        page.screenshot(path=str(OUT / "asset-2-uploading.png"))
        print("    截图 asset-2-uploading.png")

        # 抓当前状态
        st = page.evaluate("""() => {
            const t = document.body.innerText;
            const m = t.match(/(\\d+)%/);
            const pct = m ? m[1] : null;
            const stages = ['探测视频信息','判定内容形态','切分知识点','识别画面文字','转写语音','生成总结','建立索引'];
            const found = stages.find(s => t.includes(s)) || null;
            return { pct, found };
        }""")
        print(f"    当前进度: {st}")

        print("\n[3] 等待解析完成（最长 12 分钟）")
        t0 = time.time()
        finished = False
        last_note = ""
        while time.time() - t0 < 720:
            page.wait_for_timeout(3000)
            try:
                body3 = page.inner_text("body")
            except Exception:  # noqa: BLE001
                continue
            # 只在「资产卡片区域」判完成，避免匹配到上传区的百分比
            if "已完成" in body3 and "个知识点" in body3:
                finished = True
                break
            if "解析失败" in body3:
                print("    ❌ 解析失败")
                break
            # 每 30 秒打印一次进度
            m = __import__("re").search(r"(\d+)%", body3)
            note = m.group(1) + "%" if m else "?"
            if note != last_note and int(time.time() - t0) % 30 < 4:
                print(f"    [{int(time.time() - t0):>3}s] {note}")
                last_note = note

        elapsed = int(time.time() - t0)
        print(f"    完成状态: {finished}（用时 {elapsed}s）")
        check("解析完成", finished)

        # 检查完成后的元素
        body4 = page.inner_text("body")
        has_nodes = "个知识点" in body4
        has_learn = "去学习" in body4
        check("显示知识点数", has_nodes)
        check("有「去学习」入口", has_learn)

        page.screenshot(path=str(OUT / "asset-3-ready.png"))
        print("    截图 asset-3-ready.png")

        print(f"\n[4] 控制台错误: {len(errors)}")
        for e in errors[:5]:
            print(f"    ! {e[:170]}")

        browser.close()

    rel = [e for e in errors if "409" not in e]
    print("\n" + "=" * 60)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
    if rel:
        print(f"控制台错误 {len(rel)} 条")
    print("✓ 我的视频页验证通过" if not failures and not rel else "✗ 有失败项")
    return 0 if not failures and not rel else 1


if __name__ == "__main__":
    sys.exit(main())

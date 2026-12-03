"""后台「视频管理」页验证：课程绑定 + 上传 + 进度。

核心验证点：
  1. 不做用户隔离，页面直接展示全站上传记录
  2. 上传前必须选择「绑定课程」，未选时上传区禁用
  3. 课程下拉里能看出哪些课程已有知识库
  4. 上传记录显示绑定的课程名
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)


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
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        print("[1] 打开后台视频管理页")
        page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded", timeout=60000)
        page.evaluate(
            """(u) => localStorage.setItem('digital-human-auth', JSON.stringify({
                token: u.token, user: { id: u.userId, email: u.email, nickname: '后台管理员' } }))""",
            user,
        )
        page.goto("http://127.0.0.1:5173/my-videos", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)

        body = page.inner_text("body")
        check("页面已加载", "视频管理" in body)
        check("标注为后台管理", "后台管理" in body)
        check("有课程绑定下拉", page.locator("select").count() > 0)
        page.screenshot(path=str(OUT / "admin-1-page.png"))
        print("    截图 admin-1-page.png")

        print("\n[2] 课程下拉内容（是否标注解析状态）")
        options = page.evaluate("""() => {
            const sel = document.querySelector('select');
            if (!sel) return [];
            return [...sel.options].map(o => ({ value: o.value, text: o.text }));
        }""")
        for o in options[:8]:
            mark = "（已解析" in o["text"]
            print(f"    {'✓' if mark else '·'} {o['text'][:46]}")
        parsed_opts = [o for o in options if "已解析" in o["text"]]
        check("下拉里标注了已解析课程", len(parsed_opts) >= 3, f"{len(parsed_opts)} 门")
        check("有未上传视频的课程", any("未上传视频" in o["text"] for o in options))

        print("\n[3] 未选课程时上传区应禁用")
        hint = page.locator("text=请先在上方选择要绑定的课程")
        check("提示先选课程", hint.count() > 0)

        print("\n[4] 选择课程后上传区启用")
        # 选第一个有真实 value 的课程
        target_value = next((o["value"] for o in options if o["value"]), "")
        if target_value:
            page.select_option("select", target_value)
            page.wait_for_timeout(800)
            body2 = page.inner_text("body")
            enabled = "点击选择文件" in body2 or "拖拽视频" in body2
            check("上传区已启用", enabled)
            page.screenshot(path=str(OUT / "admin-2-selected.png"))
            print("    截图 admin-2-selected.png")

        print("\n[5] 上传记录展示绑定课程")
        page.wait_for_timeout(1500)
        rec = page.evaluate("""() => {
            const t = document.body.innerText;
            const m = t.match(/绑定课程：\\s*(\\S+)/);
            const hasAnalyzing = t.includes('解析中') || t.includes('切分知识点')
                || t.includes('识别画面文字') || t.includes('转写语音') || t.includes('生成总结');
            const pct = t.match(/(\\d+)%/);
            return { course: m ? m[1] : null, hasAnalyzing, pct: pct ? pct[1] : null };
        }""")
        print(f"    {rec}")
        check("记录显示绑定课程", rec["course"] is not None, str(rec["course"]))
        check("正在解析的显示进度", rec["hasAnalyzing"] or rec["pct"] is not None)
        page.screenshot(path=str(OUT / "admin-3-records.png"))
        print("    截图 admin-3-records.png")

        print(f"\n[6] 控制台错误: {len(errors)}")
        for e in errors[:5]:
            print(f"    ! {e[:160]}")

        browser.close()

    rel = [e for e in errors if "409" not in e]
    print("\n" + "=" * 60)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
    if rel:
        print(f"控制台错误 {len(rel)} 条")
    print("✓ 后台视频管理页验证通过" if not failures and not rel else "✗ 有失败项")
    return 0 if not failures and not rel else 1


if __name__ == "__main__":
    sys.exit(main())

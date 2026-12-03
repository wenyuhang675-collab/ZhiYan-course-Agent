"""用 mock 验证重试逻辑（不调真实 API，零成本）。

覆盖：
  - 首次成功 → 不重试
  - 429 两次后成功 → 重试生效
  - 400 一次 → 不重试（4xx 不重试）
  - 全部失败 → 抛异常
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.video import mm  # noqa: E402


def make_resp(code, text="ok"):
    r = MagicMock()
    r.status_code = code
    r.message = f"mock-{code}"
    r.output = {"choices": [{"message": {"content": [{"text": text}]}}]}
    r.usage = {"input_tokens": 100, "output_tokens": 10}
    return r


def run_case(name, side_effects, expect_ok, expect_attempts=None):
    """side_effects: 每次调用返回什么（异常对象或 response）"""
    calls = []

    def fake_call(**kwargs):
        i = len(calls)
        calls.append(1)
        item = side_effects[min(i, len(side_effects) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    client = mm.DashScopeVideoClient(api_key="fake-key-for-test")

    # 跳过上传：直接传 oss:// 地址
    with patch("dashscope.MultiModalConversation.call", side_effect=fake_call):
        try:
            res = client.analyze(
                "oss://fake/video.mp4", "test prompt", use_cache=False
            )
            ok = res.ok
            err = ""
        except mm.MultimodalError as exc:
            ok = False
            err = str(exc)

    n = len(calls)
    status = "✓" if ok == expect_ok else "✗"
    extra = ""
    if expect_attempts is not None and n != expect_attempts:
        status = "✗"
        extra = f"  (期望 {expect_attempts} 次调用，实际 {n})"
    print(f"  {status} {name}: ok={ok}, 调用 {n} 次{extra}")
    if err:
        print(f"      错误: {err[:100]}")
    return ok == expect_ok and (expect_attempts is None or n == expect_attempts)


print("=" * 70)
print("重试逻辑验证（mock，不花钱）")
print("=" * 70)
print(f"配置: 超时 {mm.CALL_TIMEOUT_SEC}s, 最多重试 {mm.MAX_RETRIES} 次, 退避 {mm.RETRY_BACKOFF}")

# 为了测试快，把退避改成 0
mm.RETRY_BACKOFF = [0, 0, 0]

results = []

# 1. 首次成功，不应重试
results.append(run_case(
    "首次即成功",
    [make_resp(200, "答案")],
    expect_ok=True, expect_attempts=1,
))

# 2. 429 两次后成功
results.append(run_case(
    "429 两次后成功",
    [make_resp(429), make_resp(429), make_resp(200, "答案")],
    expect_ok=True, expect_attempts=3,
))

# 3. 500 一次后成功
results.append(run_case(
    "500 一次后成功",
    [make_resp(500), make_resp(200, "答案")],
    expect_ok=True, expect_attempts=2,
))

# 4. 400 不重试
results.append(run_case(
    "400 参数错误不重试",
    [make_resp(400), make_resp(200, "答案")],
    expect_ok=False, expect_attempts=1,
))

# 5. 一直 503 → 重试耗尽
results.append(run_case(
    "持续 503 重试耗尽",
    [make_resp(503)],
    expect_ok=False, expect_attempts=4,   # 首次 + 3 次重试
))

# 6. 异常（超时）后成功
results.append(run_case(
    "超时异常后成功",
    [TimeoutError("mock timeout"), make_resp(200, "答案")],
    expect_ok=True, expect_attempts=2,
))

print()
print("=" * 70)
print(f"通过 {sum(results)}/{len(results)}")
print("=" * 70)
sys.exit(0 if all(results) else 1)

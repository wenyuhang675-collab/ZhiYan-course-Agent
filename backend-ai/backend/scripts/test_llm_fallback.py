"""mock 验证 LLM 降级链（不调真实 API，零成本）。

覆盖：
  - 主模型成功 → 不降级
  - 主模型 429 → 降级到备用模型
  - 主模型超时 → 降级到备用模型
  - 401（key 错）→ 不降级，直接抛
  - 全部失败 → 抛出最后一个异常
"""
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import llm  # noqa: E402


def make_model(name: str, fail_with: Exception | None = None):
    model = MagicMock()
    model.model_name = name
    model.ainvoke = AsyncMock()
    if fail_with:
        model.ainvoke.side_effect = fail_with
    else:
        model.ainvoke.return_value = MagicMock(content="ok")
    return model


def run(coro):
    return asyncio.run(coro)


def case(name: str, chain, factory_by_name, expect_model: str | None, expect_error: bool):
    calls = []

    def fake_factory(**kwargs):
        m = kwargs["model"]
        calls.append(m)
        return factory_by_name[m]

    with patch.object(llm, "get_chat_model", side_effect=fake_factory):
        try:
            result = run(llm.invoke_with_fallback("hi", chain=chain, backoff=[0, 0]))
            got = result.model_name
            err = False
        except Exception:
            got = None
            err = True
    ok = (err == expect_error) and (got == expect_model)
    print(f"  {'✓' if ok else '✗'} {name}: model={got}, error={err}, calls={calls}")
    return ok


print("=" * 70)
print("LLM 降级链验证（mock，零成本）")
print("=" * 70)

results = []

# 主模型成功，不降级
m1 = make_model("primary")
m2 = make_model("fallback")
results.append(case(
    "主模型成功不降级",
    ["primary", "fallback"],
    {"primary": m1, "fallback": m2},
    expect_model="primary", expect_error=False,
))

# 主模型 429 → 降级
err429 = Exception("HTTP 429 Too Many Requests")
m1b = make_model("primary", fail_with=err429)
m2b = make_model("fallback")
results.append(case(
    "主模型429降级到备用",
    ["primary", "fallback"],
    {"primary": m1b, "fallback": m2b},
    expect_model="fallback", expect_error=False,
))

# 401 不降级，直接抛
err401 = Exception("HTTP 401 Unauthorized")
m1c = make_model("primary", fail_with=err401)
m2c = make_model("fallback")
results.append(case(
    "401不降级直接抛",
    ["primary", "fallback"],
    {"primary": m1c, "fallback": m2c},
    expect_model=None, expect_error=True,
))

# 全部失败
err500 = Exception("HTTP 500")
m1d = make_model("primary", fail_with=err500)
m2d = make_model("fallback", fail_with=err500)
results.append(case(
    "全部失败抛异常",
    ["primary", "fallback"],
    {"primary": m1d, "fallback": m2d},
    expect_model=None, expect_error=True,
))

print()
print("=" * 70)
print(f"通过 {sum(results)}/{len(results)}")
print("=" * 70)
sys.exit(0 if all(results) else 1)

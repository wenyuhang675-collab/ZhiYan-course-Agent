"""验证缓存：第一次调用付费，第二次应零 token、零延迟。"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm, mm_cache  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")
PROMPT = "用一句话概括这个视频，20字以内。"

print("=" * 70)
print("缓存功能验证")
print("=" * 70)
print(f"缓存目录: {mm_cache.CACHE_DIR}")
print(f"初始统计: {mm_cache.stats()}")
print()

client = mm.get_client()

# --- 第一次：必然未命中，会花钱 ---
print("[1] 第一次调用（应未命中，消耗 token）")
t = time.time()
r1 = client.analyze(VIDEO, PROMPT)
d1 = time.time() - t
print(f"    in_tokens={r1.input_tokens:,}  out={r1.output_tokens}")
print(f"    缓存命中: {r1.usage.get('cache_hit', False)}")
print(f"    耗时: {d1:.1f}s")
print(f"    输出: {r1.content[:80]}")
print()

# --- 第二次：应命中 ---
print("[2] 第二次调用（应命中缓存）")
t = time.time()
r2 = client.analyze(VIDEO, PROMPT)
d2 = time.time() - t
print(f"    in_tokens={r2.input_tokens:,}  out={r2.output_tokens}")
print(f"    缓存命中: {r2.usage.get('cache_hit', False)}")
print(f"    节省 token: {r2.usage.get('saved_tokens', 0):,}")
print(f"    耗时: {d2:.2f}s")
print()

# --- 第三次：换提示词，应未命中 ---
print("[3] 换提示词（应未命中，因为 prompt 变了）")
t = time.time()
r3 = client.analyze(VIDEO, "这个视频的教学目标是什么？一句话回答。")
print(f"    in_tokens={r3.input_tokens:,}")
print(f"    缓存命中: {r3.usage.get('cache_hit', False)}")
print(f"    耗时: {time.time()-t:.1f}s")
print()

# --- 校验 ---
print("=" * 70)
print("校验")
print("=" * 70)
checks = {
    "第一次未命中": not r1.usage.get("cache_hit"),
    "第二次命中": r2.usage.get("cache_hit") is True,
    "命中时 token 为 0": r2.input_tokens == 0,
    "两次内容一致": r1.content == r2.content,
    "第二次明显更快": d2 < d1 / 5,
    "换提示词不命中": not r3.usage.get("cache_hit"),
}
for k, v in checks.items():
    print(f"  {'✓' if v else '✗'} {k}")
print()
print(f"最终统计: {mm_cache.stats()}")
print()
if all(checks.values()):
    print("✓ 缓存功能正常")
else:
    print("✗ 有检查项未通过")
    sys.exit(1)

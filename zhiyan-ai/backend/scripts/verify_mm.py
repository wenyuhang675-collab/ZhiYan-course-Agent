"""端到端验证 mm.py：真实视频 → 上传 → qwen3-vl-plus 分析。
用法：先设环境变量 DASHSCOPE_API_KEY，再运行本脚本。
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 必须在 import config 之前设置，config 在 import 时读环境变量
if not os.getenv("DASHSCOPE_API_KEY"):
    print("缺少 DASHSCOPE_API_KEY 环境变量")
    sys.exit(2)

from app.video import mm  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")
PROMPT = "这个视频讲了什么？按时间段概括主要知识点，中文回答，每个知识点带起止时间。"

print("=" * 70)
print("多模态端到端验证")
print("=" * 70)
print(f"可用性: {mm.is_available()}")
print(f"模型:   {mm.DASHSCOPE_VL_MODEL}")
print(f"视频:   {VIDEO}  ({VIDEO.stat().st_size/1024/1024:.1f} MB)")
print()

client = mm.get_client()
t_all = time.time()

# --- 1. probe ---
print("[1] probe()")
t = time.time()
p = client.probe()
for k, v in p.items():
    print(f"    {k}: {v}")
print(f"    耗时 {time.time()-t:.1f}s")
print()

# --- 2. analyze ---
print("[2] analyze() 整段视频")
t = time.time()
res = client.analyze(VIDEO, PROMPT)
total = time.time() - t
print(f"    ok: {res.ok}")
print(f"    上传: {res.upload_sec:.1f}s   分析: {res.duration_sec:.1f}s   总计: {total:.1f}s")
print(f"    tokens: in={res.input_tokens} out={res.output_tokens}")
print(f"    video_ref: {res.video_ref[:90]}")
print()
print("    输出前 600 字:")
print("    " + (res.content[:600].replace("\n", "\n    ")))
print()

# --- 3. 缓存命中（第二次应跳过上传）---
print("[3] 第二次调用（验证上传缓存）")
t = time.time()
res2 = client.analyze(VIDEO, "用一句话概括这个视频")
print(f"    上传耗时: {res2.upload_sec:.1f}s（应为 0，说明命中缓存）")
print(f"    总耗时: {time.time()-t:.1f}s")
print()

print("=" * 70)
print(f"端到端总计: {time.time()-t_all:.1f}s")
print("=" * 70)

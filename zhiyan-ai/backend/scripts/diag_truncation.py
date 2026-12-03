"""诊断：为什么 1701 tokens 就被截断（max_tokens 明明 8192）。

假设：模型内部有输出上限，或 JSON 太长导致提前结束。
验证：提高 max_tokens 到 16000，看输出是否变长/完整。
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.video import mm  # noqa: E402
from app.video.mm_parse import parse_nodes_payload  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")

PROMPT = """把这段课程视频整理成 8 个知识点。每个必须含 7 个字段：
start,end(mm:ss) / title(4~20字) / summary(2句) / key_points(3条) /
slide_points(3条课件原文) / teacher_additions(2条) / terms(3个术语) /
visual_relations(图示关系，没有填空串)

严格精简：每条不超过 25 字。
只输出 JSON 数组，不要外层对象，不要 markdown：
[{"start":"00:00","end":"01:30","title":"...","summary":"...","key_points":["..."],
"slide_points":["..."],"teacher_additions":["..."],
"terms":[{"term":"...","meaning":"..."}],"visual_relations":""}]
"""

print("=" * 72)
print("诊断：为什么输出被截断")
print("=" * 72)

client = mm.get_client()

for mt in [8192, 16000]:
    client.max_tokens = mt
    print(f"\n[测试] max_tokens = {mt}")
    t = time.time()
    # 用不同 prompt 避免缓存
    p = PROMPT + f"\n（本次请求编号 {mt}）"
    try:
        r = client.analyze(VIDEO, p, use_cache=False)
    except Exception as exc:  # noqa: BLE001
        print(f"  调用失败: {type(exc).__name__}: {str(exc)[:120]}")
        continue

    dt = time.time() - t
    c = r.content
    q = chr(34)
    print(f"  耗时 {dt:.1f}s   out_tokens={r.output_tokens}   长度={len(c)}")
    print(f"  节点数(start)={c.count(q+'start'+q)}  terms={c.count(q+'terms'+q)}")
    print(f"  结尾: {c[-80:]}")
    print(f"  JSON 完整: ", end="")
    try:
        json.loads(c)
        print("是")
    except json.JSONDecodeError:
        print("否（被截断）")

    nodes = parse_nodes_payload(c)
    print(f"  解析出 {len(nodes)} 个节点")

client.max_tokens = mm.DASHSCOPE_MAX_TOKENS

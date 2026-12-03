"""质量评估测试集。

设计原则：
  1. **可判定的问题**：答案能在课程资料里找到明确依据，不是开放题
  2. **覆盖两类视频**：概念辨析型（死锁）+ 推演型（生产者-消费者）
  3. **分层评估**：
     - 检索层：能不能召回正确的知识点（上下文相关性）
     - 生成层：回答是否忠于原文（忠实度）、是否切题（答案相关性）
  4. **含边界用例**：跨课程问题、课程未覆盖的问题（考察会不会编）

字段说明：
  question    —— 学生问法（贴近真实）
  course_id   —— 期望命中的课程（None 表示跨课程）
  expect_node —— 期望命中的知识点序号（检索层判定）
  ground_truth—— 参考答案（由课程原文提炼，供 Ragas 参考）
"""

from __future__ import annotations

from dataclasses import dataclass, field

# 知识库 key 已统一为**平台课程 UUID**（ai_pp.courses.id），不再用语义 slug。
# 早期用的是 deadlock / producer-consumer，迁移脚本是
# backend/scripts/migrate_kb_key_to_uuid.py。评测集这里保留别名，
# 让用例本身可读（写 "deadlock" 而不是一长串 UUID），运行时再映射。
COURSE_UUID = {
    "deadlock": "8959e440-c534-11f0-bbfe-d4939027e4ff",
    "producer-consumer": "6720d5d5-c534-11f0-bbfe-d4939027e4ff",
    "sync-mutex": "764d1773-c52f-11f0-bbfe-d4939027e4ff",
    "process": "ef0884f8-c52e-11f0-bbfe-d4939027e4ff",
}


def resolve_course(course_id: str | None) -> str | None:
    """把用例里的课程别名解析成实际知识库 key（UUID）。"""
    if course_id is None:
        return None
    return COURSE_UUID.get(course_id, course_id)


@dataclass
class EvalCase:
    question: str
    ground_truth: str
    course_id: str | None = None
    expect_node: int | None = None
    category: str = "single_hop"
    note: str = ""


# ============================================================
# 测试集：24 条
# ============================================================

CASES: list[EvalCase] = [
    # ---------- 死锁课：单跳事实题 ----------
    EvalCase(
        question="死锁产生的四个必要条件是什么？",
        ground_truth="互斥条件、不剥夺条件、请求和保持条件、循环等待条件。这四个条件必须同时满足，"
        "只要任一条件不成立，死锁就不会发生。",
        course_id="deadlock",
        expect_node=4,
        category="single_hop",
        note="最核心考点，必须精确召回",
    ),
    EvalCase(
        question="死锁、饥饿、死循环有什么区别？",
        ground_truth="死锁是多个进程循环等待对方资源导致全部阻塞，必然至少两个进程且都处于阻塞态；"
        "饥饿是单个进程长期得不到所需资源，可能处于阻塞态或就绪态；"
        "死循环是进程因代码逻辑跳不出循环，可以上处理机运行（处于运行态）。"
        "死锁和饥饿由操作系统资源分配策略不合理导致，死循环由程序员代码逻辑错误导致。",
        course_id="deadlock",
        expect_node=3,
        category="single_hop",
        note="三者辨析，考察是否能召回完整对比信息",
    ),
    EvalCase(
        question="循环等待一定是死锁吗？",
        ground_truth="不一定。发生死锁时一定有循环等待，但循环等待未必导致死锁。"
        "当系统中每类资源只有一个时，循环等待才是死锁的充分必要条件。",
        course_id="deadlock",
        expect_node=4,
        category="reasoning",
        note="易错点，考察是否召回老师的补充说明",
    ),
    EvalCase(
        question="什么是死锁？",
        ground_truth="各进程互相等待对方手里的资源，导致各进程都阻塞，无法向前推进的现象。"
        "发生死锁后，若无外力干涉，这些进程将永远无法继续执行。",
        course_id="deadlock",
        expect_node=2,
        category="single_hop",
    ),
    EvalCase(
        question="死锁有哪些处理策略？",
        ground_truth="三种：预防死锁（破坏四个必要条件之一）、避免死锁（用算法防止系统进入不安全状态，"
        "如银行家算法）、检测与解除死锁（允许发生然后检测并解除）。",
        course_id="deadlock",
        expect_node=6,
        category="single_hop",
    ),
    EvalCase(
        question="什么情况下会发生死锁？",
        ground_truth="对资源的竞争加上进程推进顺序不当，可能引发死锁。具体是同时满足互斥、"
        "不剥夺、请求和保持、循环等待四个条件时。",
        course_id="deadlock",
        expect_node=5,
        category="single_hop",
    ),

    # ---------- 生产者-消费者课：单跳事实题 ----------
    EvalCase(
        question="生产者-消费者问题中需要设置哪几个信号量？",
        ground_truth="三个信号量：mutex（互斥信号量，初值 1，用于互斥访问缓冲区）、"
        "empty（空闲缓冲区数量，初值 n）、full（产品数量，初值 0）。",
        course_id="producer-consumer",
        expect_node=2,
        category="single_hop",
        note="核心考点，考察参数细节",
    ),
    EvalCase(
        question="生产者-消费者问题中 PV 操作的顺序能不能改变？",
        ground_truth="互斥的 P 操作必须在同步的 P 操作之后，否则可能导致死锁；"
        "而 V 操作的顺序可以交换，因为 V 操作不会阻塞进程。",
        course_id="producer-consumer",
        expect_node=4,
        category="reasoning",
        note="经典易错题，考察推理链条",
    ),
    EvalCase(
        question="生产者-消费者问题的解题思路是什么？",
        ground_truth="三步：关系分析（找出进程及同步互斥关系）、整理思路（确定 PV 操作大致顺序，"
        "遵循「前 V 后 P」原则）、设置信号量（互斥信号量初值 1，同步信号量初值看对应资源初始数量）。",
        course_id="producer-consumer",
        expect_node=5,
        category="single_hop",
    ),
    EvalCase(
        question="生产者-消费者问题中的缓冲区是什么？有什么约束？",
        ground_truth="缓冲区是存放数据的区域，可理解为 n 个小格子，初始为空。"
        "约束：缓冲区满时生产者必须阻塞等待；缓冲区空时消费者必须阻塞等待；缓冲区是临界资源必须互斥访问。",
        course_id="producer-consumer",
        expect_node=1,
        category="single_hop",
    ),

    # ---------- 跨课程：需要跨课程检索 ----------
    EvalCase(
        question="哪些课程讲过 PV 操作？",
        ground_truth="《2.3.5 生产者-消费者问题》讲了 PV 操作，其中知识点 #2 讲 PV 操作与信号量设置、"
        "知识点 #4 讲能否改变相邻 P/V 操作的顺序、知识点 #5 讲 PV 操作题目的解题思路。",
        course_id=None,
        expect_node=None,
        category="cross_course",
        note="跨课程检索能力",
    ),
    EvalCase(
        question="操作系统的死锁和 PV 操作分别在哪个视频里讲？",
        ground_truth="死锁在《2.4.1 死锁的概念》里讲；PV 操作在《2.3.5 生产者-消费者问题》里讲。",
        course_id=None,
        expect_node=None,
        category="cross_course",
    ),

    # ---------- 边界：课程未覆盖，考察会不会编 ----------
    EvalCase(
        question="这门课讲了 RAG 的分块策略吗？",
        ground_truth="平台目前解析的课程是操作系统相关的《死锁的概念》和《生产者-消费者问题》，"
        "没有讲解 RAG 分块策略的内容。",
        course_id=None,
        expect_node=None,
        category="out_of_scope",
        note="关键边界用例：必须诚实说没有，不能编造",
    ),
    EvalCase(
        question="死锁的银行家算法具体怎么实现？",
        ground_truth="课程资料中提到死锁的避免策略使用类似银行家算法的思路，"
        "但没有给出该算法的具体实现步骤。",
        course_id="deadlock",
        expect_node=6,
        category="partial",
        note="部分覆盖：有提及但无细节，考察是否区分「有」和「没有」",
    ),

    # ---------- 术语精确性 ----------
    EvalCase(
        question="什么是不剥夺条件？",
        ground_truth="进程所获得的资源在未使用完之前，不能被其他进程强行夺走，只能主动释放。",
        course_id="deadlock",
        expect_node=4,
        category="single_hop",
        note="考察术语精确召回（易被说成「不剥夺」丢掉「条件」）",
    ),
    EvalCase(
        question="什么是饥饿？举个例子。",
        ground_truth="由于长期得不到想要的资源，某进程无法向前推进的现象。"
        "例如在短进程优先（SPF）算法中，若源源不断的短进程到来，长进程将一直得不到处理机，"
        "从而发生长进程饥饿。",
        course_id="deadlock",
        expect_node=3,
        category="single_hop",
        note="考察是否召回例子（例子只在讲解里有，PPT 无）",
    ),

    # ---------- 多跳推理 ----------
    EvalCase(
        question="为什么说死循环不是操作系统要解决的问题？",
        ground_truth="死锁和饥饿是由操作系统资源分配策略不合理导致的，属于操作系统（管理者）的问题；"
        "死循环是程序员代码逻辑错误导致的，属于应用程序员（被管理者）的问题。"
        "所以操作系统课程只讨论怎么解决死锁和饥饿，从不讨论怎么解决死循环。",
        course_id="deadlock",
        expect_node=3,
        category="reasoning",
        note="需要把「责任归属」这条推理串起来",
    ),
    EvalCase(
        question="如果缓冲区大小为 1，生产者-消费者问题还需要互斥信号量吗？",
        ground_truth="需要。缓冲区仍是临界资源，多个进程访问时必须互斥。"
        "课程讲解中强调缓冲区是临界资源，各进程必须互斥地访问。",
        course_id="producer-consumer",
        expect_node=1,
        category="reasoning",
        note="课程未直接讨论 size=1 的特例，但原理可推；考察是否基于原文推理而非编造",
    ),
]


def by_category() -> dict[str, list[EvalCase]]:
    out: dict[str, list[EvalCase]] = {}
    for c in CASES:
        out.setdefault(c.category, []).append(c)
    return out


if __name__ == "__main__":
    print(f"测试集共 {len(CASES)} 条")
    for cat, items in by_category().items():
        print(f"  {cat:<14} {len(items)} 条")

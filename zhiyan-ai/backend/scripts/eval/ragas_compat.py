"""ragas 兼容层：补上 langchain-community 0.4.x 移除的 ChatVertexAI 模块。

背景：
  ragas 0.2.x ~ 0.4.x 的 ragas/llms/base.py 里有这行硬导入：
      from langchain_community.chat_models.vertexai import ChatVertexAI
  但 langchain-community 0.4.2（"sunset" 版本）把 chat_models.vertexai 移走了，
  只剩 llms.vertexai。于是 import ragas 直接 ModuleNotFoundError。

解法：
  在导入 ragas 之前，往 sys.modules 里注入一个桩模块，提供 ChaVertexAI 符号。
  我们并不使用 VertexAI（评估走的是本地 OpenAI 兼容网关），
  所以桩模块只需要「能被导入且符号存在」即可。

用法：任何要 import ragas 的脚本，在 import ragas 之前先 import 本文件。
"""
from __future__ import annotations

import sys
import types


def _install_vertexai_shim() -> None:
    """注入 langchain_community.chat_models.vertexai 桩模块。"""
    module_name = "langchain_community.chat_models.vertexai"
    if module_name in sys.modules:
        return

    try:
        import langchain_community.chat_models  # noqa: F401
    except ImportError:
        return

    shim = types.ModuleType(module_name)

    # ragas 只在这个符号上做 isinstance 检查 / 类型标注，不会真的实例化
    class ChatVertexAI:  # noqa: D101 - 桩类
        def __init__(self, *args, **kwargs) -> None:
            raise NotImplementedError(
                "ChatVertexAI 是 ragas 兼容桩，本评估不使用 VertexAI"
            )

    shim.ChatVertexAI = ChatVertexAI

    # 同时给 llms.vertexai 的 VertexAI 兜底（如果上游版本改了引用路径）
    try:
        from langchain_community.llms.vertexai import VertexAI  # noqa: F401
    except ImportError:
        shim.VertexAI = type("VertexAI", (), {})

    sys.modules[module_name] = shim

    # 挂到父包上，保证 `from langchain_community.chat_models import vertexai` 也能用
    parent = sys.modules.get("langchain_community.chat_models")
    if parent is not None:
        setattr(parent, "vertexai", shim)

    print("[compat] 已注入 langchain_community.chat_models.vertexai 桩模块")


_install_vertexai_shim()

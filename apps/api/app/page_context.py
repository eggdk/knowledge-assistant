"""Resolve short Agent Insight timeout questions using the host page as a hint."""

import re
from pathlib import Path, PurePosixPath
from typing import Literal

from app.retrieval import SearchHit, search_knowledge_base


PageContext = Literal["trace", "experiments", "general"]
CLARIFICATION = "你问的是链路追踪的超时状态，还是实验的 Agent 执行超时？可以补上场景后再问。"
_TOPICS = {
    "trace": ("链路追踪中的 Trace 状态", "view-traces.md"),
    "experiments": ("实验生成 Trace 时的 Agent 执行上限", "experiments.md"),
}
_TRACE = re.compile(r"链路追踪|Trace\s*(?:列表|详情|状态|超时)|采集|上报", re.IGNORECASE)
_EXPERIMENT = re.compile(r"实验|执行上限|生成\s*Trace|\bCase\b", re.IGNORECASE)
_OTHER = re.compile(r"模型注册|连接测试|健康检查|评测数据集|模型超时|接口超时|请求超时|网络超时|评估器|工具调用")
_TIMEOUT = re.compile(r"超时|time[ -]?out", re.IGNORECASE)


def _named_scope(text: str) -> PageContext | None:
    if _OTHER.search(text):
        return "general"
    trace, experiment = bool(_TRACE.search(text)), bool(_EXPERIMENT.search(text))
    if trace and experiment:
        return "general"
    if trace:
        return "trace"
    if experiment:
        return "experiments"
    return None


def retrieve_for_page(
    database_path: Path, kb_id: str, question: str, query: str, page: PageContext | None, limit: int,
) -> tuple[list[SearchHit], str | None, bool]:
    """Return matching evidence, its intended topic, and whether to clarify."""
    if page is None or not _TIMEOUT.search(query):
        return search_knowledge_base(database_path, kb_id, query, limit=limit), None, False
    named = _named_scope(question) or _named_scope(query)
    scope = named or page
    if scope == "general":
        if named is None and len(query) <= 24:
            return [], None, True
        return search_knowledge_base(database_path, kb_id, query, limit=limit), None, False

    topic, source = _TOPICS[scope]
    hits = search_knowledge_base(database_path, kb_id, query, limit=20)
    # Keep lexical order within each group and keep other documents as fallback.
    ranked = sorted(hits, key=lambda hit: PurePosixPath(hit.chunk.relative_path).name != source)
    return ranked[:limit], topic, False

"""HTTP contract for the teammate's first knowledge-base management page."""

import json
import logging
import re
from contextlib import aclosing
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from app.answer_generation import (
    MODEL_NAME,
    GeneratedAnswer,
    ModelAnswerError,
    ModelNotConfigured,
    generate_answer,
    require_model_key,
    stream_answer,
)
from app.config import get_database_path
from app.answer_impact import (
    CitationInspector, evidence_snapshot, impact_priority, new_document_paths_since,
    substantive_new_evidence_indices,
)
from app.answer_records import count_answer_records, list_answer_records, save_answer, set_feedback
from app.answer_revalidations import (
    RevalidationConflict, knowledge_revision, latest_review_counts, list_revalidations,
    load_impact_summary, review_revalidation, save_impact_summary, save_revalidation,
)
from app.knowledge_store import (
    create_knowledge_base,
    delete_document,
    DocumentVersionConflict,
    get_document_version,
    get_qa_pair_fields,
    import_document,
    knowledge_base_exists,
    list_document_records,
    list_knowledge_bases,
    validate_relative_path,
)
from app.page_context import CLARIFICATION, PageContext, retrieve_for_page
from app.retrieval import SearchHit
from app.text_parser import DocumentParseError


router = APIRouter(prefix="/api/knowledge-bases", tags=["knowledge bases"])
logger = logging.getLogger("uvicorn.error")

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_FILES_PER_REQUEST = 20


class CreateKnowledgeBaseRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class KnowledgeBaseView(BaseModel):
    id: str
    name: str


class DocumentView(BaseModel):
    id: str
    relative_path: str
    version_no: int
    sha256: str
    imported_at: str
    searchable: bool = Field(
        description="当前文档版本有当前策略的文本块可参与检索；不代表模型已配置或答案一定正确"
    )


class FileUploadResult(BaseModel):
    relative_path: str
    status: Literal["created", "updated", "unchanged", "failed"]
    version_no: int | None = None
    error: str | None = None
    searchable: bool = Field(
        default=False,
        description="本次成功导入后是否有文本块；失败为 false，旧文档状态请查询文档列表",
    )


class DocumentDetailView(BaseModel):
    id: str
    relative_path: str
    version_no: int
    sha256: str
    imported_at: str
    content: str
    original_available: bool
    original_size_bytes: int | None


class QAPairRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class QAPairView(FileUploadResult):
    document_id: str


class UpdateQAPairRequest(QAPairRequest):
    expected_version_no: int | None = Field(default=None, ge=1)


class QAPairDetailView(QAPairRequest):
    document_id: str
    relative_path: str
    version_no: int


def _save_qa_pair(
    database_path: Path, kb_id: str, relative_path: str, request: QAPairRequest,
    document_id: str | None = None,
    expected_version_no: int | None = None,
) -> QAPairView:
    # Plain text prevents administrator-entered Markdown from changing section boundaries.
    content = f"问题：\n{request.question}\n\n回答：\n{request.answer}\n"
    result = import_document(
        database_path, kb_id, relative_path, content.encode("utf-8"), retain_original=True,
        require_active_document_id=document_id,
        expected_version_no=expected_version_no, qa_pair=(request.question, request.answer),
    )
    return QAPairView(
        document_id=result.document_id, relative_path=result.relative_path,
        status=result.status, version_no=result.version_no, searchable=result.searchable,
    )


@router.post("/{kb_id}/qa-pairs", response_model=QAPairView, status_code=201)
def create_qa_pair(
    kb_id: str, request: QAPairRequest,
    background_tasks: BackgroundTasks,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> QAPairView:
    _require_knowledge_base(database_path, kb_id)
    result = _save_qa_pair(database_path, kb_id, f"qa/{uuid4().hex}.txt", request)
    background_tasks.add_task(_refresh_impact_after_change, database_path, kb_id)
    return result


@router.put("/{kb_id}/qa-pairs/{document_id}", response_model=QAPairView)
def update_qa_pair(
    kb_id: str, document_id: str, request: UpdateQAPairRequest,
    background_tasks: BackgroundTasks,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> QAPairView:
    document = _require_document(database_path, kb_id, document_id)
    relative_path = document["relative_path"]
    if not (relative_path.startswith("qa/") and relative_path.endswith(".txt")):
        raise HTTPException(status_code=422, detail="This document is not a QA-pair entry")
    try:
        result = _save_qa_pair(database_path, kb_id, relative_path, request, document_id, request.expected_version_no)
        if result.status != "unchanged":
            background_tasks.add_task(_refresh_impact_after_change, database_path, kb_id)
        return result
    except DocumentVersionConflict as exc:
        raise HTTPException(status_code=409, detail={
            "message": str(exc), "current_version_no": exc.current_version_no,
        }) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="QA entry was deleted before saving") from exc


@router.get("/{kb_id}/qa-pairs/{document_id}", response_model=QAPairDetailView)
def get_qa_pair(
    kb_id: str, document_id: str,
    database_path: Annotated[Path, Depends(get_database_path)],
    version_no: Annotated[int | None, Query(ge=1)] = None,
) -> QAPairDetailView:
    document = _require_document(database_path, kb_id, document_id, version_no)
    if not (document["relative_path"].startswith("qa/") and document["relative_path"].endswith(".txt")):
        raise HTTPException(status_code=422, detail="This document is not a QA-pair entry")
    fields = get_qa_pair_fields(database_path, document_id, document["version_no"])
    if fields is None:
        # Earlier releases retained only the canonical text. Do not guess ambiguous splits.
        content = document["content"]
        separator = "\n\n回答：\n"
        if not content.startswith("问题：\n") or content.count(separator) != 1:
            raise HTTPException(status_code=409, detail="Legacy entry needs manual review; open the document text")
        question, answer = content[len("问题：\n"):].split(separator)
        fields = (question.strip(), answer.strip())
        if not fields[0] or not fields[1] or len(fields[0]) > 1000 or len(fields[1]) > 10000:
            raise HTTPException(status_code=409, detail="Legacy entry needs manual review; open the document text")
    return QAPairDetailView(
        document_id=document_id, relative_path=document["relative_path"],
        version_no=document["version_no"], question=fields[0], answer=fields[1],
    )


class BatchUploadResponse(BaseModel):
    files: list[FileUploadResult]
    failed: int


HistoryQuestion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
_FOLLOW_UP = re.compile(r"刚才|前面提到|上面提到|上述|它|这个|那个|这种|那种|这两种|前者|后者|^那[，、 ]")


class QuestionWithHistory(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[HistoryQuestion] = Field(default_factory=list, max_length=3)
    page_context: PageContext | None = None


class AskQuestionRequest(QuestionWithHistory):
    limit: int = Field(default=5, ge=1, le=20)


class SourceMatchView(BaseModel):
    chunk_id: str
    relative_path: str
    version_no: int
    start_line: int
    end_line: int
    heading: str
    content: str
    score: float


class AskQuestionResponse(BaseModel):
    question: str
    answer: str | None = None
    answer_status: Literal["not_generated", "needs_clarification"] = "not_generated"
    matches: list[SourceMatchView]


class GenerateAnswerRequest(QuestionWithHistory):
    limit: int = Field(default=5, ge=1, le=8)


class CitationView(SourceMatchView):
    label: str


class GenerateAnswerResponse(BaseModel):
    answer_id: str | None
    question: str
    answer: str
    answer_status: Literal["generated", "insufficient_evidence", "needs_clarification"]
    model: str | None
    citations: list[CitationView]


class FeedbackRequest(BaseModel):
    rating: Literal["helpful", "unhelpful"]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class AnswerRecordView(BaseModel):
    answer_id: str
    question: str
    history: list[str]
    response: GenerateAnswerResponse
    created_at: str
    rating: Literal["helpful", "unhelpful"] | None
    comment: str | None
    feedback_updated_at: str | None


class CitationChangeView(BaseModel):
    relative_path: str
    old_version: int
    current_version: int | None
    reason: Literal["citation_changed", "document_removed"]
    old_content: str


class RevalidationSummary(BaseModel):
    review_id: str
    review_status: Literal["pending", "approved", "rejected"]
    review_comment: str | None
    created_at: str
    reviewed_at: str | None
    is_current: bool


class AnswerImpactView(BaseModel):
    record: AnswerRecordView
    status: Literal["needs_review", "same_evidence", "unknown"]
    reasons: list[Literal["citation_changed", "document_removed", "retrieval_changed", "new_evidence", "legacy_snapshot_missing"]]
    citation_changes: list[CitationChangeView]
    page_context: PageContext | None
    current_matches: list[SourceMatchView]
    latest_revalidation: RevalidationSummary | None = None
    priority: Literal["high", "medium", "none", "unknown"]


class AnswerReplayResult(BaseModel):
    old_response: GenerateAnswerResponse
    new_response: GenerateAnswerResponse
    page_context: PageContext | None
    context_available: bool
    usage: dict[str, int] | None = None


class AnswerReplayView(AnswerReplayResult, RevalidationSummary):
    pass


class RevalidationDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class ImpactSummaryView(BaseModel):
    knowledge_revision: str
    total: int
    counts: dict[str, int]
    current_review_counts: dict[str, int]
    scanned_at: str


class BatchRevalidationRequest(BaseModel):
    answer_ids: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]] = Field(min_length=1, max_length=20)
    reuse_current: bool = True


class BatchRevalidationItem(BaseModel):
    answer_id: str
    status: Literal["generated", "reused", "failed"]
    result: AnswerReplayView | None = None
    error_code: int | None = None
    error: str | None = None


class BatchRevalidationResponse(BaseModel):
    items: list[BatchRevalidationItem]
    usage: dict[str, int]


@router.put("/{kb_id}/answers/{answer_id}/feedback", status_code=204, response_class=Response)
def put_feedback(
    kb_id: str, answer_id: str, request: FeedbackRequest,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> Response:
    _require_knowledge_base(database_path, kb_id)
    if not set_feedback(database_path, kb_id, answer_id, request.rating, request.comment):
        raise HTTPException(status_code=404, detail="Answer not found in this knowledge base")
    return Response(status_code=204)


@router.get("/{kb_id}/answer-records", response_model=list[AnswerRecordView])
def get_answer_records(
    kb_id: str, database_path: Annotated[Path, Depends(get_database_path)],
    needs_review: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    _require_knowledge_base(database_path, kb_id)
    return list_answer_records(database_path, kb_id, needs_review=needs_review, limit=limit, offset=offset)


def _replay_input(database_path: Path, kb_id: str, record: dict):
    snapshot = record["retrieval_snapshot"]
    page = snapshot["page_context"] if snapshot else None
    limit = snapshot["limit"] if snapshot else 5
    question = record["question"]
    query, history = _resolve_follow_up(question, record["history"])
    hits, topic, clarify = retrieve_for_page(database_path, kb_id, question, query, page, limit)
    return page, hits, topic, history, clarify


@router.get("/{kb_id}/answer-impact", response_model=list[AnswerImpactView])
def inspect_answer_impact(
    kb_id: str, database_path: Annotated[Path, Depends(get_database_path)],
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AnswerImpactView]:
    """Check a page of historical answers against current documents and retrieval."""
    _require_knowledge_base(database_path, kb_id)
    revision = knowledge_revision(database_path, kb_id)
    inspector = CitationInspector(database_path, kb_id)
    records = list_answer_records(database_path, kb_id, needs_review=False, limit=limit, offset=offset)
    results = []
    for record in records:
        snapshot = record["retrieval_snapshot"]
        changes = inspector.changes(record["response"]["citations"])
        reasons = list(dict.fromkeys(change["reason"] for change in changes))
        page, hits, topic, _, clarify = _replay_input(database_path, kb_id, record)
        current_evidence = evidence_snapshot(hits)
        topic_changed = False
        if snapshot is None:
            status = "needs_review" if changes else "unknown"
            reasons.append("legacy_snapshot_missing")
            substantive_new: set[int] = set()
        else:
            topic_changed = topic != snapshot["topic"] or clarify
            changed = (current_evidence != snapshot["matches"]
                       or topic_changed)
            added_document_paths = new_document_paths_since(database_path, kb_id, record["created_at"])
            substantive_new = substantive_new_evidence_indices(
                record["question"], snapshot["matches"], current_evidence,
                new_document_paths=added_document_paths,
            )
            if changed:
                reasons.append("retrieval_changed")
                if (record["response"]["answer_status"] == "insufficient_evidence"
                        and bool(substantive_new)):
                    reasons.append("new_evidence")
            status = "needs_review" if reasons else "same_evidence"
        revalidations = list_revalidations(database_path, kb_id, record["answer_id"], limit=1, offset=0)
        results.append(AnswerImpactView(
            record=AnswerRecordView.model_validate(record), status=status, reasons=reasons,
            citation_changes=[CitationChangeView.model_validate(change) for change in changes],
            page_context=page, current_matches=[_source_match(hit) for hit in hits],
            latest_revalidation=RevalidationSummary.model_validate(revalidations[0]) if revalidations else None,
            priority=impact_priority(reasons, record["response"]["citations"],
                                     snapshot["matches"] if snapshot else [], current_evidence,
                                     topic_changed=topic_changed,
                                     substantive_new_indices=substantive_new),
        ))
    if not inspector.ensure_current() or knowledge_revision(database_path, kb_id) != revision:
        raise HTTPException(status_code=409, detail="Knowledge base changed during inspection; retry")
    return results


@router.get("/{kb_id}/answer-impact/summary", response_model=ImpactSummaryView)
def summarize_answer_impact(kb_id: str, database_path: Annotated[Path, Depends(get_database_path)]) -> ImpactSummaryView:
    """Scan all historical answers with no model calls, including unreviewed pages."""
    _require_knowledge_base(database_path, kb_id)
    revision = knowledge_revision(database_path, kb_id)
    total = count_answer_records(database_path, kb_id)
    cached = load_impact_summary(database_path, kb_id, revision, total)
    if cached:
        counts, scanned_at = cached
    else:
        counts = {name: 0 for name in ("high", "medium", "none", "unknown")}
        offset = 0
        while offset < total:
            items = inspect_answer_impact(kb_id, database_path, limit=20, offset=offset)
            for item in items:
                counts[item.priority] += 1
            offset += len(items)
            if len(items) < 20:
                break
        if offset != total:
            raise HTTPException(status_code=409, detail="Answer history changed during inspection; retry")
        try:
            scanned_at = save_impact_summary(database_path, kb_id, revision, total, counts)
        except RevalidationConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    review_counts = latest_review_counts(database_path, kb_id, revision)
    if knowledge_revision(database_path, kb_id) != revision or count_answer_records(database_path, kb_id) != total:
        raise HTTPException(status_code=409, detail="Knowledge base changed during inspection; retry")
    return ImpactSummaryView(knowledge_revision=revision, total=total, counts=counts,
                             current_review_counts=review_counts, scanned_at=scanned_at)


def _refresh_impact_after_change(database_path: Path, kb_id: str) -> None:
    """Precompute the new revision after a mutation; summary GET also repairs missed scans."""
    try:
        if count_answer_records(database_path, kb_id):
            summarize_answer_impact(kb_id, database_path)
    except HTTPException as exc:
        logger.info("impact scan deferred kb=%s status=%s", kb_id, exc.status_code)
    except Exception:
        logger.exception("impact scan failed kb=%s", kb_id)


@router.post("/{kb_id}/answers/{answer_id}/revalidate", response_model=AnswerReplayView)
def revalidate_answer(
    kb_id: str, answer_id: str, database_path: Annotated[Path, Depends(get_database_path)],
) -> AnswerReplayView:
    """Generate and retain a candidate against current evidence for human review."""
    return _run_revalidation(kb_id, answer_id, database_path)


def _run_revalidation(kb_id: str, answer_id: str, database_path: Path,
                      expected_revision: str | None = None) -> AnswerReplayView:
    _require_knowledge_base(database_path, kb_id)
    records = list_answer_records(database_path, kb_id, needs_review=False, limit=1, offset=0, answer_id=answer_id)
    if not records:
        raise HTTPException(status_code=404, detail="Answer not found in this knowledge base")
    record = records[0]
    question = record["question"]
    revision = knowledge_revision(database_path, kb_id)
    if expected_revision is not None and revision != expected_revision:
        raise HTTPException(status_code=409, detail="Knowledge base changed during batch; retry")
    inspector = CitationInspector(database_path, kb_id)
    page, hits, topic, history, clarify = _replay_input(database_path, kb_id, record)
    usage = None
    if clarify:
        preview = _clarification_view(question)
    else:
        try:
            result = generate_answer(question, hits, history=history, topic=topic)
        except ModelNotConfigured as exc:
            raise HTTPException(status_code=503, detail="Model API key is not configured") from exc
        except ModelAnswerError as exc:
            raise HTTPException(status_code=502, detail="Model could not produce a valid answer") from exc
        preview = _generated_view(question, result, bool(hits))
        usage = result.usage
    if not inspector.ensure_current():
        raise HTTPException(status_code=409, detail="Knowledge base changed during replay; retry")
    replay = AnswerReplayResult(
        old_response=GenerateAnswerResponse.model_validate(record["response"]),
        new_response=preview, page_context=page,
        context_available=record["retrieval_snapshot"] is not None, usage=usage,
    )
    try:
        saved = save_revalidation(database_path, kb_id, answer_id, revision, replay.model_dump())
    except RevalidationConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return AnswerReplayView.model_validate(saved)


@router.post("/{kb_id}/answer-revalidations/batch", response_model=BatchRevalidationResponse)
def batch_revalidate_answers(kb_id: str, request: BatchRevalidationRequest,
                             database_path: Annotated[Path, Depends(get_database_path)]) -> BatchRevalidationResponse:
    """Run only explicitly selected cases, reusing a current result on retry."""
    _require_knowledge_base(database_path, kb_id)
    if len(set(request.answer_ids)) != len(request.answer_ids):
        raise HTTPException(status_code=422, detail="Duplicate answer IDs")
    revision = knowledge_revision(database_path, kb_id)
    items = []
    usage: dict[str, int] = {}
    for answer_id in request.answer_ids:
        try:
            if knowledge_revision(database_path, kb_id) != revision:
                raise HTTPException(status_code=409, detail="Knowledge base changed during batch; retry")
            existing = list_revalidations(database_path, kb_id, answer_id, limit=1, offset=0)
            if request.reuse_current and existing and existing[0]["is_current"] and existing[0]["review_status"] != "rejected":
                if knowledge_revision(database_path, kb_id) != revision:
                    raise HTTPException(status_code=409, detail="Knowledge base changed during batch; retry")
                result = AnswerReplayView.model_validate(existing[0])
                items.append(BatchRevalidationItem(answer_id=answer_id, status="reused", result=result))
                continue
            result = _run_revalidation(kb_id, answer_id, database_path, expected_revision=revision)
            for key, value in (result.usage or {}).items():
                usage[key] = usage.get(key, 0) + value
            items.append(BatchRevalidationItem(answer_id=answer_id, status="generated", result=result))
        except HTTPException as exc:
            items.append(BatchRevalidationItem(answer_id=answer_id, status="failed", error_code=exc.status_code, error=str(exc.detail)))
    return BatchRevalidationResponse(items=items, usage=usage)


@router.get("/{kb_id}/answers/{answer_id}/revalidations", response_model=list[AnswerReplayView])
def get_revalidations(
    kb_id: str, answer_id: str, database_path: Annotated[Path, Depends(get_database_path)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    _require_knowledge_base(database_path, kb_id)
    if not list_answer_records(database_path, kb_id, needs_review=False, limit=1, offset=0, answer_id=answer_id):
        raise HTTPException(status_code=404, detail="Answer not found in this knowledge base")
    return list_revalidations(database_path, kb_id, answer_id, limit=limit, offset=offset)


@router.put("/{kb_id}/answers/{answer_id}/revalidations/{review_id}/review", response_model=AnswerReplayView)
def put_revalidation_review(
    kb_id: str, answer_id: str, review_id: str, request: RevalidationDecision,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> dict:
    _require_knowledge_base(database_path, kb_id)
    try:
        result = review_revalidation(database_path, kb_id, answer_id, review_id, request.decision, request.comment)
    except RevalidationConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Revalidation not found for this answer")
    return result


def _require_knowledge_base(database_path: Path, kb_id: str) -> None:
    if not knowledge_base_exists(database_path, kb_id):
        raise HTTPException(status_code=404, detail="Knowledge base not found")


def _resolve_follow_up(question: str, history: list[str]) -> tuple[str, list[str]]:
    if not history or not _FOLLOW_UP.search(question):
        return question, []
    # A recent independent question begins a new topic.
    start = next(
        (i for i in range(len(history) - 1, -1, -1) if not _FOLLOW_UP.search(history[i])),
        0,
    )
    context = history[start:]
    return "\n".join([*context, question]), context


@router.post("", response_model=KnowledgeBaseView, status_code=201)
def create_base(
    request: CreateKnowledgeBaseRequest,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> KnowledgeBaseView:
    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Knowledge-base name is empty")
    kb_id = create_knowledge_base(database_path, name)
    return KnowledgeBaseView(id=kb_id, name=name)


@router.get("", response_model=list[KnowledgeBaseView])
def get_bases(
    database_path: Annotated[Path, Depends(get_database_path)],
) -> list[KnowledgeBaseView]:
    return [
        KnowledgeBaseView(id=kb_id, name=name)
        for kb_id, name in list_knowledge_bases(database_path)
    ]


@router.get("/{kb_id}/documents", response_model=list[DocumentView])
def get_documents(
    kb_id: str,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> list[DocumentView]:
    _require_knowledge_base(database_path, kb_id)
    return [
        DocumentView(
            id=record.document_id,
            relative_path=record.relative_path,
            version_no=record.version_no,
            sha256=record.sha256,
            imported_at=record.imported_at,
            searchable=record.searchable,
        )
        for record in list_document_records(database_path, kb_id)
    ]


def _require_document(database_path: Path, kb_id: str, document_id: str, version_no: int | None = None) -> dict:
    _require_knowledge_base(database_path, kb_id)
    document = get_document_version(database_path, kb_id, document_id, version_no)
    if document is None:
        raise HTTPException(status_code=404, detail="Document version not found in this knowledge base")
    return document


@router.get("/{kb_id}/documents/{document_id}", response_model=DocumentDetailView)
def get_document(
    kb_id: str, document_id: str,
    database_path: Annotated[Path, Depends(get_database_path)],
    version_no: Annotated[int | None, Query(ge=1)] = None,
) -> DocumentDetailView:
    document = _require_document(database_path, kb_id, document_id, version_no)
    original = document.pop("original_bytes")
    return DocumentDetailView(
        **document, original_available=original is not None,
        original_size_bytes=len(original) if original is not None else None,
    )


@router.get("/{kb_id}/documents/{document_id}/download", response_class=Response)
def download_document(
    kb_id: str, document_id: str,
    database_path: Annotated[Path, Depends(get_database_path)],
    version_no: Annotated[int | None, Query(ge=1)] = None,
) -> Response:
    document = _require_document(database_path, kb_id, document_id, version_no)
    if document["original_bytes"] is None:
        raise HTTPException(status_code=404, detail="Original copy was not retained for this version")
    filename = document["relative_path"].rsplit("/", 1)[-1]
    return Response(
        content=document["original_bytes"], media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename, safe="")},
    )


@router.delete("/{kb_id}/documents/{document_id}", status_code=204, response_class=Response)
def remove_document(
    kb_id: str,
    document_id: str,
    background_tasks: BackgroundTasks,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> Response:
    """Remove a document from the list and retrieval, preserving its history."""
    _require_knowledge_base(database_path, kb_id)
    if not delete_document(database_path, kb_id, document_id):
        raise HTTPException(status_code=404, detail="Document not found in this knowledge base")
    background_tasks.add_task(_refresh_impact_after_change, database_path, kb_id)
    return Response(status_code=204)


@router.post("/{kb_id}/questions", response_model=AskQuestionResponse)
def ask_question(
    kb_id: str,
    request: AskQuestionRequest,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> AskQuestionResponse:
    """Accept a question and return candidate source passages, not an answer."""
    _require_knowledge_base(database_path, kb_id)
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be blank")

    query, _ = _resolve_follow_up(question, request.history)
    hits, _, clarify = retrieve_for_page(database_path, kb_id, question, query, request.page_context, request.limit)
    if clarify:
        return AskQuestionResponse(question=question, answer=CLARIFICATION, answer_status="needs_clarification", matches=[])
    logger.info("retrieval kb=%s matches=%d", kb_id, len(hits))
    return AskQuestionResponse(
        question=question,
        matches=[_source_match(hit) for hit in hits],
    )


def _source_match(hit: SearchHit) -> SourceMatchView:
    return SourceMatchView(
        chunk_id=hit.chunk.chunk_id,
        relative_path=hit.chunk.relative_path,
        version_no=hit.chunk.version_no,
        start_line=hit.chunk.start_line,
        end_line=hit.chunk.end_line,
        heading=hit.chunk.heading,
        content=hit.chunk.content,
        score=hit.score,
    )


@router.post("/{kb_id}/answers", response_model=GenerateAnswerResponse)
def answer_question(
    kb_id: str,
    request: GenerateAnswerRequest,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> GenerateAnswerResponse:
    """Retrieve current evidence, using recent questions to resolve follow-ups."""
    _require_knowledge_base(database_path, kb_id)
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be blank")

    query, context = _resolve_follow_up(question, request.history)
    hits, topic, clarify = retrieve_for_page(database_path, kb_id, question, query, request.page_context, request.limit)
    if clarify:
        return _clarification_view(question)
    try:
        result = generate_answer(question, hits, history=context, topic=topic)
    except ModelNotConfigured as exc:
        logger.warning("answer kb=%s matches=%d model_key=missing", kb_id, len(hits))
        raise HTTPException(status_code=503, detail="Model API key is not configured") from exc
    except ModelAnswerError as exc:
        logger.warning("answer kb=%s matches=%d model_result=invalid", kb_id, len(hits))
        raise HTTPException(status_code=502, detail="Model could not produce a valid answer") from exc

    logger.info(
        "answer kb=%s matches=%d status=%s citations=%d",
        kb_id,
        len(hits),
        result.status,
        len(result.citation_ids),
    )

    return _answer_view(database_path, kb_id, question, request, result, hits, topic)


def _clarification_view(question: str) -> GenerateAnswerResponse:
    return GenerateAnswerResponse(
        answer_id=None, question=question, answer=CLARIFICATION,
        answer_status="needs_clarification", model=None, citations=[],
    )


def _generated_view(question: str, result: GeneratedAnswer, has_matches: bool) -> GenerateAnswerResponse:
    return GenerateAnswerResponse(
        answer_id=None, question=question, answer=result.answer, answer_status=result.status,
        model=MODEL_NAME if has_matches else None,
        citations=[
            CitationView(label=label, **_source_match(hit).model_dump())
            for label, hit in zip(result.citation_ids, result.cited_hits, strict=True)
        ],
    )


def _answer_view(
    database_path: Path, kb_id: str, question: str, request: GenerateAnswerRequest,
    result: GeneratedAnswer, hits: list[SearchHit], topic: str | None,
) -> GenerateAnswerResponse:
    view = _generated_view(question, result, bool(hits))
    answer_id = save_answer(
        database_path, kb_id, question, request.history, view.model_dump(exclude={"answer_id"}),
        retrieval_snapshot={"page_context": request.page_context, "limit": request.limit,
                            "topic": topic, "matches": evidence_snapshot(hits)},
    )
    return view.model_copy(update={"answer_id": answer_id})


def _event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post(
    "/{kb_id}/answers/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
)
def stream_answer_question(
    kb_id: str,
    request: GenerateAnswerRequest,
    database_path: Annotated[Path, Depends(get_database_path)],
) -> StreamingResponse:
    """Send draft text deltas and a final answer with verified citation IDs."""
    _require_knowledge_base(database_path, kb_id)
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be blank")
    query, context = _resolve_follow_up(question, request.history)
    hits, topic, clarify = retrieve_for_page(database_path, kb_id, question, query, request.page_context, request.limit)
    if hits:
        try:
            require_model_key()
        except ModelNotConfigured as exc:
            raise HTTPException(status_code=503, detail="Model API key is not configured") from exc

    async def events():
        if clarify:
            yield _event("final", _clarification_view(question).model_dump())
            return
        try:
            async with aclosing(stream_answer(question, hits, history=context, topic=topic)) as output:
                async for part in output:
                    if isinstance(part, str):
                        yield _event("delta", {"text": part})
                    else:
                        view = _answer_view(database_path, kb_id, question, request, part, hits, topic)
                        logger.info("answer stream kb=%s status=%s citations=%d", kb_id, part.status, len(part.cited_hits))
                        yield _event("final", view.model_dump())
        except (ModelAnswerError, ModelNotConfigured):
            logger.warning("answer stream kb=%s failed", kb_id)
            yield _event("error", {"code": "model_error", "message": "生成中断或引用校验失败，请重试。"})

    return StreamingResponse(
        events(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{kb_id}/documents/import", response_model=BatchUploadResponse)
def upload_documents(
    kb_id: str,
    background_tasks: BackgroundTasks,
    files: Annotated[
        list[UploadFile],
        File(
            description=(
                "点击“选择文件”选取本机的 .md、.txt、.docx、.xlsx 或 .pdf 文件；"
                "不要在文本框中粘贴文件路径。需要多选时点击 Add string item。"
            ),
            json_schema_extra={"items": {"type": "string", "format": "binary"}},
        ),
    ],
    database_path: Annotated[Path, Depends(get_database_path)],
    relative_paths: Annotated[
        list[str] | None,
        Form(description="普通文件上传请留空；仅需保留文件夹层级时才逐个填写相对路径。"),
    ] = None,
) -> BatchUploadResponse:
    """从浏览器上传文件内容到知识库。先填 kb_id，再选文件并点 Execute。"""
    _require_knowledge_base(database_path, kb_id)
    # Swagger sends one empty form field when its optional path box is left blank.
    if relative_paths == [""]:
        relative_paths = None
    if len(files) > MAX_FILES_PER_REQUEST:
        raise HTTPException(status_code=422, detail="Too many files in one request")
    if relative_paths is not None and len(relative_paths) != len(files):
        raise HTTPException(
            status_code=422, detail="relative_paths must match files one-to-one"
        )

    paths = (
        relative_paths
        if relative_paths is not None
        else [upload.filename or "" for upload in files]
    )
    if len(paths) != len(set(paths)):
        raise HTTPException(status_code=422, detail="Duplicate relative path")

    # Validate the entire batch before writing its first file.
    for upload, relative_path in zip(files, paths, strict=True):
        filename = upload.filename or ""
        try:
            validate_relative_path(relative_path)
            validate_relative_path(filename)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if "/" in filename:
            raise HTTPException(
                status_code=422, detail="File name must not contain directories"
            )
        if relative_path.rsplit("/", 1)[-1] != filename:
            raise HTTPException(
                status_code=422, detail="Relative path must end with the file name"
            )

    outcomes: list[FileUploadResult] = []
    for upload, relative_path in zip(files, paths, strict=True):
        try:
            data = upload.file.read(MAX_UPLOAD_BYTES + 1)
        except OSError as exc:
            outcomes.append(
                FileUploadResult(
                    relative_path=relative_path,
                    status="failed",
                    error=f"Cannot read uploaded file: {exc}",
                )
            )
            continue
        if len(data) > MAX_UPLOAD_BYTES:
            outcomes.append(
                FileUploadResult(
                    relative_path=relative_path,
                    status="failed",
                    error=f"File exceeds {MAX_UPLOAD_BYTES} bytes",
                )
            )
            continue

        try:
            result = import_document(
                database_path, kb_id, relative_path, data, retain_original=True
            )
        except DocumentParseError as exc:
            outcomes.append(
                FileUploadResult(
                    relative_path=relative_path, status="failed", error=str(exc)
                )
            )
        else:
            outcomes.append(
                FileUploadResult(
                    relative_path=relative_path,
                    status=result.status,
                    version_no=result.version_no,
                    searchable=result.searchable,
                )
            )

    if any(outcome.status in {"created", "updated"} for outcome in outcomes):
        background_tasks.add_task(_refresh_impact_after_change, database_path, kb_id)
    return BatchUploadResponse(
        files=outcomes,
        failed=sum(outcome.status == "failed" for outcome in outcomes),
    )

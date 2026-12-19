"""Compare saved evidence with the current knowledge base without calling an LLM."""

from collections import defaultdict
from pathlib import Path

from app.knowledge_store import get_document_version, list_active_chunks, list_document_records
from app.retrieval import SearchHit


def evidence_snapshot(hits: list[SearchHit]) -> list[dict]:
    """Preserve evidence order, original wording and section, independent of line numbers."""
    return [
        {"relative_path": hit.chunk.relative_path, "heading": hit.chunk.heading,
         "content": hit.chunk.content}
        for hit in hits
    ]


def impact_priority(reasons: list[str], citations: list[dict], previous: list[dict], current: list[dict],
                    *, topic_changed: bool = False) -> str:
    """Rank review urgency while preserving all detected risks for manual review."""
    if not reasons:
        return "none"
    if any(reason in reasons for reason in ("citation_changed", "document_removed", "new_evidence")) or topic_changed:
        return "high"
    if "legacy_snapshot_missing" in reasons:
        return "unknown"
    cited_sections = {citation["heading"].strip().casefold() for citation in citations if citation["heading"].strip()}
    for index, candidate in enumerate(current):
        if candidate in previous:
            continue
        # Changes to the first-ranked passage or an explicitly cited section
        # warrant earlier review. Changes to lower-ranked unrelated sections
        # still remain in the review list.
        if index == 0 or candidate["heading"].strip().casefold() in cited_sections:
            return "high"
    return "medium"


class CitationInspector:
    """Reuse the current document and chunk index across one page of historical answers."""

    def __init__(self, database_path: Path, kb_id: str):
        self.database_path = database_path
        self.kb_id = kb_id
        self.documents = {doc.relative_path: doc for doc in list_document_records(database_path, kb_id)}
        self.chunks = defaultdict(list)
        for chunk in list_active_chunks(database_path, kb_id):
            self.chunks[chunk.relative_path].append(chunk)
        self.texts: dict[str, str | None] = {}

    def _contains_citation(self, citation: dict) -> bool:
        path, content = citation["relative_path"], citation["content"]
        heading = citation["heading"]
        chunks = [chunk for chunk in self.chunks[path] if chunk.heading == heading]
        if any(chunk.content == content for chunk in chunks):
            return True
        # A moved paragraph can be split differently after an insertion. Compare
        # the original text inside its heading even if chunk boundaries changed.
        if path not in self.texts:
            document = self.documents[path]
            version = get_document_version(self.database_path, self.kb_id, document.document_id, document.version_no)
            self.texts[path] = version["content"] if version else None
        text = self.texts[path]
        if text is None or not content:
            return False
        for chunk in chunks:
            start = text.find(content, chunk.start_offset, chunk.end_offset + len(content) - 1)
            if start != -1 and start < chunk.end_offset:
                return True
        return False

    def changes(self, citations: list[dict]) -> list[dict]:
        changes = []
        for citation in citations:
            path = citation["relative_path"]
            document = self.documents.get(path)
            if document and self._contains_citation(citation):
                continue
            changes.append({
                "relative_path": path,
                "old_version": citation["version_no"],
                "current_version": document.version_no if document else None,
                "reason": "citation_changed" if document else "document_removed",
                "old_content": citation["content"],
            })
        return changes

    def ensure_current(self) -> bool:
        """Avoid reporting a page of results across two different document revisions."""
        current = {doc.relative_path: doc for doc in list_document_records(self.database_path, self.kb_id)}
        return current == self.documents

"""SQLite documents, original copies, versions and retrievable text chunks."""

import hashlib
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from app.chunking import CHUNK_STRATEGY_VERSION, TextChunk, split_text_into_chunks
from app.text_parser import parse_text_bytes


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS knowledge_bases (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    kb_id TEXT NOT NULL REFERENCES knowledge_bases(id),
    source_path TEXT NOT NULL,
    active_version_no INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(kb_id, source_path)
);
CREATE TABLE IF NOT EXISTS document_deletions (
    document_id TEXT PRIMARY KEY REFERENCES documents(id),
    deleted_at TEXT NOT NULL
);
CREATE VIEW IF NOT EXISTS active_documents AS
    SELECT d.* FROM documents AS d
    WHERE NOT EXISTS (
        SELECT 1 FROM document_deletions AS x WHERE x.document_id = d.id
    );
CREATE TABLE IF NOT EXISTS document_versions (
    document_id TEXT NOT NULL REFERENCES documents(id),
    version_no INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    content TEXT NOT NULL,
    original_bytes BLOB,
    imported_at TEXT NOT NULL,
    PRIMARY KEY(document_id, version_no)
);
CREATE TABLE IF NOT EXISTS document_chunks (
    chunk_id TEXT PRIMARY KEY,
    kb_id TEXT NOT NULL REFERENCES knowledge_bases(id),
    document_id TEXT NOT NULL,
    version_no INTEGER NOT NULL,
    strategy_version TEXT NOT NULL,
    chunk_no INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    heading TEXT NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    FOREIGN KEY(document_id, version_no)
        REFERENCES document_versions(document_id, version_no),
    UNIQUE(document_id, version_no, strategy_version, chunk_no)
);
CREATE TABLE IF NOT EXISTS qa_pair_versions (
    document_id TEXT NOT NULL,
    version_no INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    PRIMARY KEY(document_id, version_no),
    FOREIGN KEY(document_id, version_no) REFERENCES document_versions(document_id, version_no)
);
CREATE INDEX IF NOT EXISTS idx_chunks_kb_version
    ON document_chunks(kb_id, document_id, version_no, strategy_version);
CREATE TABLE IF NOT EXISTS answer_records (
    id TEXT PRIMARY KEY,
    kb_id TEXT NOT NULL REFERENCES knowledge_bases(id),
    question TEXT NOT NULL,
    history_json TEXT NOT NULL,
    response_json TEXT NOT NULL,
    answer_status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_answers_kb_created
    ON answer_records(kb_id, created_at, id);
CREATE TABLE IF NOT EXISTS answer_retrieval_snapshots (
    answer_id TEXT PRIMARY KEY REFERENCES answer_records(id),
    context_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS answer_revalidations (
    id TEXT PRIMARY KEY,
    answer_id TEXT NOT NULL REFERENCES answer_records(id),
    knowledge_revision TEXT NOT NULL,
    result_json TEXT NOT NULL,
    review_status TEXT NOT NULL CHECK(review_status IN ('pending', 'approved', 'rejected')),
    review_comment TEXT,
    created_at TEXT NOT NULL,
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_revalidation_answer_created
    ON answer_revalidations(answer_id, created_at, id);
CREATE TABLE IF NOT EXISTS answer_impact_summaries (
    kb_id TEXT PRIMARY KEY REFERENCES knowledge_bases(id),
    knowledge_revision TEXT NOT NULL,
    answer_count INTEGER NOT NULL,
    scan_version TEXT NOT NULL,
    counts_json TEXT NOT NULL,
    scanned_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS answer_feedback (
    answer_id TEXT PRIMARY KEY REFERENCES answer_records(id),
    rating TEXT NOT NULL CHECK(rating IN ('helpful', 'unhelpful')),
    comment TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class ImportResult:
    relative_path: str
    status: str
    version_no: int
    searchable: bool
    document_id: str


class DocumentVersionConflict(ValueError):
    """The editor used an outdated version of a document."""

    def __init__(self, current_version_no: int | None):
        super().__init__("Document changed since it was opened; reload before saving")
        self.current_version_no = current_version_no


@dataclass(frozen=True)
class DocumentRecord:
    document_id: str
    relative_path: str
    version_no: int
    sha256: str
    imported_at: str
    searchable: bool


@dataclass(frozen=True)
class RebuildResult:
    documents: int
    chunks: int


@dataclass(frozen=True)
class StoredChunk:
    chunk_id: str
    kb_id: str
    document_id: str
    relative_path: str
    version_no: int
    chunk_no: int
    content: str
    content_hash: str
    heading: str
    start_offset: int
    end_offset: int
    start_line: int
    end_line: int


@contextmanager
def _connect(database_path: Path) -> Iterator[sqlite3.Connection]:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_knowledge_base(database_path: Path, name: str) -> str:
    if not name.strip():
        raise ValueError("Knowledge-base name must not be empty")

    kb_id = "kb_" + uuid4().hex
    with _connect(database_path) as connection:
        connection.execute(
            "INSERT INTO knowledge_bases (id, name, created_at) VALUES (?, ?, ?)",
            (kb_id, name.strip(), _now()),
        )
    return kb_id


def list_knowledge_bases(database_path: Path) -> list[tuple[str, str]]:
    with _connect(database_path) as connection:
        return connection.execute(
            "SELECT id, name FROM knowledge_bases ORDER BY created_at, id"
        ).fetchall()


def knowledge_base_exists(database_path: Path, kb_id: str) -> bool:
    with _connect(database_path) as connection:
        return connection.execute(
            "SELECT 1 FROM knowledge_bases WHERE id = ?", (kb_id,)
        ).fetchone() is not None


def get_document_version(
    database_path: Path, kb_id: str, document_id: str, version_no: int | None = None,
) -> dict | None:
    """Read an active document's current or explicitly selected saved version."""
    with _connect(database_path) as connection:
        row = connection.execute(
            """SELECT d.id, d.source_path, v.version_no, v.sha256, v.imported_at,
                      v.content, v.original_bytes
               FROM active_documents AS d JOIN document_versions AS v
                 ON v.document_id = d.id
                AND v.version_no = COALESCE(?, d.active_version_no)
               WHERE d.kb_id = ? AND d.id = ?""",
            (version_no, kb_id, document_id),
        ).fetchone()
    if row is None:
        return None
    return dict(zip(
        ("id", "relative_path", "version_no", "sha256", "imported_at", "content", "original_bytes"),
        row, strict=True,
    ))


def validate_relative_path(relative_path: str) -> None:
    """Reject absolute paths and path traversal before any import is written."""
    if (
        not relative_path
        or "\\" in relative_path
        or relative_path.startswith("/")
        or ":" in relative_path
        or "\x00" in relative_path
        or any(part in {"", ".", ".."} for part in relative_path.split("/"))
    ):
        raise ValueError("Document path must be a safe relative POSIX path")


def get_qa_pair_fields(database_path: Path, document_id: str, version_no: int) -> tuple[str, str] | None:
    with _connect(database_path) as connection:
        return connection.execute(
            "SELECT question, answer FROM qa_pair_versions WHERE document_id = ? AND version_no = ?",
            (document_id, version_no),
        ).fetchone()


def _insert_qa_fields(connection: sqlite3.Connection, document_id: str, version_no: int, qa_pair: tuple[str, str] | None) -> None:
    if qa_pair is not None:
        connection.execute(
            """INSERT INTO qa_pair_versions (document_id, version_no, question, answer)
               VALUES (?, ?, ?, ?) ON CONFLICT(document_id, version_no) DO NOTHING""",
            (document_id, version_no, *qa_pair),
        )


def _insert_chunks(
    connection: sqlite3.Connection,
    kb_id: str,
    document_id: str,
    version_no: int,
    chunks: list[TextChunk],
) -> None:
    rows = []
    for chunk in chunks:
        identity = f"{document_id}:{version_no}:{CHUNK_STRATEGY_VERSION}:{chunk.ordinal}"
        chunk_id = "chk_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
        rows.append(
            (
                chunk_id,
                kb_id,
                document_id,
                version_no,
                CHUNK_STRATEGY_VERSION,
                chunk.ordinal,
                chunk.text,
                hashlib.sha256(chunk.text.encode("utf-8")).hexdigest(),
                chunk.heading,
                chunk.start_offset,
                chunk.end_offset,
                chunk.start_line,
                chunk.end_line,
            )
        )
    connection.executemany(
        """INSERT INTO document_chunks
           (chunk_id, kb_id, document_id, version_no, strategy_version, chunk_no,
            content, content_hash, heading, start_offset, end_offset,
            start_line, end_line)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )


def import_document(
    database_path: Path,
    kb_id: str,
    relative_path: str,
    data: bytes,
    *,
    retain_original: bool,
    require_active_document_id: str | None = None,
    expected_version_no: int | None = None,
    qa_pair: tuple[str, str] | None = None,
) -> ImportResult:
    """Import one selected file; only a successful parse changes active data."""
    validate_relative_path(relative_path)

    content = parse_text_bytes(relative_path.rsplit("/", 1)[-1], data)
    digest = hashlib.sha256(data).hexdigest()
    chunks = split_text_into_chunks(content, Path(relative_path).suffix)

    with _connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute(
            "SELECT 1 FROM knowledge_bases WHERE id = ?", (kb_id,)
        ).fetchone() is None:
            raise ValueError(f"Unknown knowledge base: {kb_id}")

        existing = connection.execute(
            """SELECT d.id, d.active_version_no, v.sha256
               FROM documents AS d
               JOIN document_versions AS v
                 ON v.document_id = d.id AND v.version_no = d.active_version_no
               WHERE d.kb_id = ? AND d.source_path = ?""",
            (kb_id, relative_path),
        ).fetchone()

        if require_active_document_id is not None:
            active = connection.execute(
                "SELECT id FROM active_documents WHERE id = ? AND kb_id = ? AND source_path = ?",
                (require_active_document_id, kb_id, relative_path),
            ).fetchone()
            if active is None:
                raise LookupError("Document was deleted before the edit could be saved")

        if expected_version_no is not None and (existing is None or existing[1] != expected_version_no):
            raise DocumentVersionConflict(existing[1] if existing is not None else None)

        same_qa_fields = True
        if existing is not None and qa_pair is not None:
            saved_qa = connection.execute(
                "SELECT question, answer FROM qa_pair_versions WHERE document_id = ? AND version_no = ?",
                (existing[0], existing[1]),
            ).fetchone()
            same_qa_fields = saved_qa is None or saved_qa == qa_pair

        if existing is not None and existing[2] == digest and same_qa_fields:
            has_chunks = connection.execute(
                """SELECT 1 FROM document_chunks
                   WHERE document_id = ? AND version_no = ?
                     AND strategy_version = ? LIMIT 1""",
                (existing[0], existing[1], CHUNK_STRATEGY_VERSION),
            ).fetchone()
            if has_chunks is None:
                _insert_chunks(connection, kb_id, existing[0], existing[1], chunks)
            if retain_original:
                connection.execute(
                    """UPDATE document_versions SET original_bytes = ?
                       WHERE document_id = ? AND version_no = ?
                         AND original_bytes IS NULL""",
                    (data, existing[0], existing[1]),
                )
            connection.execute(
                "DELETE FROM document_deletions WHERE document_id = ?", (existing[0],)
            )
            _insert_qa_fields(connection, existing[0], existing[1], qa_pair)
            return ImportResult(relative_path, "unchanged", existing[1], bool(chunks), existing[0])

        if existing is None:
            document_id = "doc_" + uuid4().hex
            version_no = 1
            connection.execute(
                """INSERT INTO documents
                   (id, kb_id, source_path, active_version_no, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (document_id, kb_id, relative_path, version_no, _now()),
            )
            status = "created"
        else:
            document_id = existing[0]
            version_no = existing[1] + 1
            status = "updated"

        connection.execute(
            """INSERT INTO document_versions
               (document_id, version_no, sha256, content, original_bytes, imported_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                document_id,
                version_no,
                digest,
                content,
                data if retain_original else None,
                _now(),
            ),
        )
        _insert_chunks(connection, kb_id, document_id, version_no, chunks)
        _insert_qa_fields(connection, document_id, version_no, qa_pair)
        if existing is not None:
            connection.execute(
                "UPDATE documents SET active_version_no = ? WHERE id = ?",
                (version_no, document_id),
            )
            connection.execute(
                "DELETE FROM document_deletions WHERE document_id = ?", (document_id,)
            )

    return ImportResult(relative_path, status, version_no, bool(chunks), document_id)


def delete_document(database_path: Path, kb_id: str, document_id: str) -> bool:
    """Remove a document from active use while preserving its version history."""
    with _connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute(
            "SELECT 1 FROM documents WHERE kb_id = ? AND id = ?", (kb_id, document_id)
        ).fetchone() is None:
            return False
        connection.execute(
            """INSERT INTO document_deletions (document_id, deleted_at) VALUES (?, ?)
               ON CONFLICT(document_id) DO NOTHING""",
            (document_id, _now()),
        )
    return True


def list_documents(database_path: Path, kb_id: str) -> list[tuple[str, int]]:
    with _connect(database_path) as connection:
        return connection.execute(
            """SELECT source_path, active_version_no FROM active_documents
               WHERE kb_id = ? ORDER BY source_path""",
            (kb_id,),
        ).fetchall()


def rebuild_chunks(database_path: Path, kb_id: str) -> RebuildResult:
    """Rebuild current chunks atomically from saved text, preserving source history.

    Old strategies remain available for historical references. Only this
    strategy's chunks for active document versions are replaced.
    """
    with _connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute(
            "SELECT 1 FROM knowledge_bases WHERE id = ?", (kb_id,)
        ).fetchone() is None:
            raise ValueError(f"Unknown knowledge base: {kb_id}")
        rows = connection.execute(
            """SELECT d.id, d.source_path, d.active_version_no, v.content
               FROM active_documents AS d JOIN document_versions AS v
                 ON v.document_id = d.id AND v.version_no = d.active_version_no
               WHERE d.kb_id = ? ORDER BY d.source_path""",
            (kb_id,),
        ).fetchall()
        chunk_count = 0
        for document_id, source_path, version_no, content in rows:
            chunks = split_text_into_chunks(content, Path(source_path).suffix)
            connection.execute(
                """DELETE FROM document_chunks
                   WHERE document_id = ? AND version_no = ? AND strategy_version = ?""",
                (document_id, version_no, CHUNK_STRATEGY_VERSION),
            )
            _insert_chunks(connection, kb_id, document_id, version_no, chunks)
            chunk_count += len(chunks)
    return RebuildResult(len(rows), chunk_count)


def list_document_records(database_path: Path, kb_id: str) -> list[DocumentRecord]:
    with _connect(database_path) as connection:
        rows = connection.execute(
            """SELECT d.id, d.source_path, d.active_version_no,
                      v.sha256, v.imported_at,
                      EXISTS (
                          SELECT 1 FROM document_chunks AS c
                          WHERE c.document_id = d.id AND c.kb_id = d.kb_id
                            AND c.version_no = d.active_version_no
                            AND c.strategy_version = ?
                      )
               FROM active_documents AS d
               JOIN document_versions AS v
                 ON v.document_id = d.id AND v.version_no = d.active_version_no
               WHERE d.kb_id = ? ORDER BY d.source_path""",
            (CHUNK_STRATEGY_VERSION, kb_id),
        ).fetchall()
    return [DocumentRecord(*row[:-1], searchable=bool(row[-1])) for row in rows]


def list_active_chunks(database_path: Path, kb_id: str) -> list[StoredChunk]:
    """Return only chunks for each document's active version and current strategy."""
    with _connect(database_path) as connection:
        rows = connection.execute(
            """SELECT c.chunk_id, c.kb_id, c.document_id, d.source_path,
                      c.version_no, c.chunk_no, c.content, c.content_hash,
                      c.heading, c.start_offset, c.end_offset,
                      c.start_line, c.end_line
               FROM document_chunks AS c
               JOIN active_documents AS d ON d.id = c.document_id
               WHERE d.kb_id = ? AND c.kb_id = d.kb_id
                 AND c.version_no = d.active_version_no
                 AND c.strategy_version = ?
               ORDER BY d.source_path, c.chunk_no""",
            (kb_id, CHUNK_STRATEGY_VERSION),
        ).fetchall()
    return [StoredChunk(*row) for row in rows]

"""Persist replay results and human decisions against a known knowledge revision."""

import hashlib
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

from app.chunking import CHUNK_STRATEGY_VERSION
from app.knowledge_store import _connect, _now


class RevalidationConflict(ValueError):
    """The knowledge base or review changed since the operation started."""


IMPACT_SCAN_VERSION = "impact-v1"


def _revision(connection: sqlite3.Connection, kb_id: str) -> str:
    documents = connection.execute(
        """SELECT d.id, d.source_path, d.active_version_no, v.sha256
           FROM active_documents AS d
           JOIN document_versions AS v ON v.document_id = d.id AND v.version_no = d.active_version_no
           WHERE d.kb_id = ? ORDER BY d.id""",
        (kb_id,),
    ).fetchall()
    payload = json.dumps([CHUNK_STRATEGY_VERSION, documents], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def knowledge_revision(database_path: Path, kb_id: str) -> str:
    with _connect(database_path) as connection:
        return _revision(connection, kb_id)


def load_impact_summary(database_path: Path, kb_id: str, revision: str, total: int) -> tuple[dict, str] | None:
    with _connect(database_path) as connection:
        row = connection.execute(
            """SELECT counts_json, scanned_at FROM answer_impact_summaries
               WHERE kb_id = ? AND knowledge_revision = ? AND answer_count = ? AND scan_version = ?""",
            (kb_id, revision, total, IMPACT_SCAN_VERSION),
        ).fetchone()
    return (json.loads(row[0]), row[1]) if row else None


def save_impact_summary(database_path: Path, kb_id: str, revision: str, total: int, counts: dict) -> str:
    scanned_at = _now()
    with _connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        current_count = connection.execute("SELECT COUNT(*) FROM answer_records WHERE kb_id = ?", (kb_id,)).fetchone()[0]
        if _revision(connection, kb_id) != revision or current_count != total:
            raise RevalidationConflict("Knowledge base or answer history changed during inspection; retry")
        connection.execute(
            """INSERT INTO answer_impact_summaries
               (kb_id, knowledge_revision, answer_count, scan_version, counts_json, scanned_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(kb_id) DO UPDATE SET knowledge_revision = excluded.knowledge_revision,
               answer_count = excluded.answer_count, scan_version = excluded.scan_version,
               counts_json = excluded.counts_json, scanned_at = excluded.scanned_at""",
            (kb_id, revision, total, IMPACT_SCAN_VERSION, json.dumps(counts), scanned_at),
        )
    return scanned_at


def latest_review_counts(database_path: Path, kb_id: str, revision: str) -> dict[str, int]:
    counts = {name: 0 for name in ("pending", "approved", "rejected", "stale", "not_reviewed")}
    with _connect(database_path) as connection:
        rows = connection.execute(
            """WITH ranked AS (
                   SELECT r.answer_id, r.review_status, r.knowledge_revision,
                          ROW_NUMBER() OVER (PARTITION BY r.answer_id ORDER BY r.created_at DESC, r.id DESC) AS rn
                   FROM answer_revalidations AS r JOIN answer_records AS a ON a.id = r.answer_id
                   WHERE a.kb_id = ?
               )
               SELECT CASE WHEN r.answer_id IS NULL THEN 'not_reviewed'
                           WHEN r.knowledge_revision != ? THEN 'stale'
                           ELSE r.review_status END AS state, COUNT(*)
               FROM answer_records AS a LEFT JOIN ranked AS r ON r.answer_id = a.id AND r.rn = 1
               WHERE a.kb_id = ? GROUP BY state""",
            (kb_id, revision, kb_id),
        ).fetchall()
    counts.update(rows)
    return counts


def _view(row: tuple, current_revision: str) -> dict:
    review_id, revision, result, status, comment, created_at, reviewed_at = row
    return {
        **json.loads(result), "review_id": review_id, "review_status": status,
        "review_comment": comment, "created_at": created_at, "reviewed_at": reviewed_at,
        "is_current": revision == current_revision,
    }


_SELECT_REVIEWS = """SELECT r.id, r.knowledge_revision, r.result_json, r.review_status,
                           r.review_comment, r.created_at, r.reviewed_at
                    FROM answer_revalidations AS r
                    JOIN answer_records AS a ON a.id = r.answer_id
                    WHERE a.kb_id = ? AND a.id = ?"""


def save_revalidation(database_path: Path, kb_id: str, answer_id: str, revision: str, result: dict) -> dict:
    review_id, created_at = "rev_" + uuid4().hex, _now()
    encoded = json.dumps(result, ensure_ascii=False)
    with _connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if _revision(connection, kb_id) != revision:
            raise RevalidationConflict("Knowledge base changed during replay; retry")
        connection.execute(
            """INSERT INTO answer_revalidations
               (id, answer_id, knowledge_revision, result_json, review_status, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (review_id, answer_id, revision, encoded, created_at),
        )
    return _view((review_id, revision, encoded, "pending", None, created_at, None), revision)


def list_revalidations(database_path: Path, kb_id: str, answer_id: str, *, limit: int, offset: int) -> list[dict]:
    with _connect(database_path) as connection:
        connection.execute("BEGIN")
        current = _revision(connection, kb_id)
        rows = connection.execute(
            _SELECT_REVIEWS + " ORDER BY r.created_at DESC, r.id DESC LIMIT ? OFFSET ?",
            (kb_id, answer_id, limit, offset),
        ).fetchall()
    return [_view(row, current) for row in rows]


def review_revalidation(database_path: Path, kb_id: str, answer_id: str, review_id: str,
                        decision: str, comment: str) -> dict | None:
    """Finalize once; repeated identical requests return the saved decision."""
    with _connect(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(_SELECT_REVIEWS + " AND r.id = ?", (kb_id, answer_id, review_id)).fetchone()
        if row is None:
            return None
        current = _revision(connection, kb_id)
        view = _view(row, current)
        if view["review_status"] != "pending":
            if view["review_status"] == decision and view["review_comment"] == comment:
                return view
            raise RevalidationConflict("Review already finalized; create a new replay")
        if not view["is_current"]:
            raise RevalidationConflict("Knowledge base changed since replay; revalidate again")
        reviewed_at = _now()
        connection.execute(
            """UPDATE answer_revalidations SET review_status = ?, review_comment = ?, reviewed_at = ?
               WHERE id = ?""",
            (decision, comment, reviewed_at, review_id),
        )
        return {**view, "review_status": decision, "review_comment": comment, "reviewed_at": reviewed_at}

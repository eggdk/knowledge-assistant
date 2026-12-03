import { useEffect, useState } from 'react'
import { listReviewRecords } from './api'
import { formatTime, PAGE_SIZE } from './model'
import type { ReviewRecord } from './types'

export function ReviewPanel({ kbId, onRecord }: {
  kbId: string
  onRecord: (question: string) => void
}) {
  const [records, setRecords] = useState<ReviewRecord[] | null>(null)
  const [page, setPage] = useState(1)
  const [reload, setReload] = useState(0)
  const [error, setError] = useState('')
  const loading = records === null && !error

  useEffect(() => {
    const controller = new AbortController()
    listReviewRecords(kbId, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setRecords(data)
      })
      .catch((reason: Error) => {
        if (!controller.signal.aborted) setError(reason.message)
      })
    return () => controller.abort()
  }, [kbId, page, reload])

  function goToPage(next: number) {
    setRecords(null)
    setError('')
    setPage(next)
    if (next === page) setReload((value) => value + 1)
  }

  return (
    <section className="fm-list-card fm-review-panel" aria-labelledby="review-heading" aria-busy={loading}>
      <div className="fm-list-heading">
        <h2 id="review-heading">待补充问题</h2>
        <button className="fm-button" disabled={loading} onClick={() => goToPage(1)}>刷新问题</button>
      </div>
      {loading && <p className="fm-review-state" role="status">正在读取待补充问题…</p>}
      {error && <p className="fm-review-state fm-error-text" role="alert">{error}</p>}
      {records?.length === 0 && <p className="fm-review-state">此页没有待补充问题。</p>}
      {records && records.length > 0 && (
        <ul className="fm-review-list">
          {records.slice(0, PAGE_SIZE).map((record) => (
            <li key={record.id}>
              <article className="fm-review-item">
                <div className="fm-review-meta">
                  {record.insufficientEvidence && <span className="fm-status fm-status-failed">资料不足</span>}
                  {record.rating === 'unhelpful' && <span className="fm-status fm-status-failed">无用反馈</span>}
                  {record.rating === 'helpful' && <span className="fm-status fm-status-imported">有用反馈</span>}
                  <time dateTime={record.createdAt}>{formatTime(record.createdAt)}</time>
                </div>
                <div className="fm-review-question">
                  <h3>{record.question}</h3>
                  <button className="fm-button" onClick={() => onRecord(record.question)}>录入为问答对</button>
                </div>
                {record.comment && (
                  <p className="fm-review-text"><strong>反馈备注</strong> {record.comment}</p>
                )}
                <details className="fm-review-answer">
                  <summary>查看回答{record.citations.length > 0 && `与引用（${record.citations.length}）`}</summary>
                  <p className="fm-review-text">{record.answer}</p>
                  {record.citations.map((citation, index) => (
                    <div className="fm-review-citation" key={index}>
                      <strong>{citation.label} · {citation.path} · v{citation.version} · 第 {citation.startLine}–{citation.endLine} 行</strong>
                      <p className="fm-review-text">{citation.content}</p>
                    </div>
                  ))}
                </details>
              </article>
            </li>
          ))}
        </ul>
      )}
      {(page > 1 || (records && records.length > PAGE_SIZE)) && (
        <nav className="fm-list-footer fm-review-pagination" aria-label="待补充问题分页">
          <button className="fm-button" disabled={page === 1 || loading} onClick={() => goToPage(page - 1)}>上一页</button>
          <span>第 {page} 页</span>
          <button
            className="fm-button"
            disabled={!records || records.length <= PAGE_SIZE}
            onClick={() => goToPage(page + 1)}
          >下一页</button>
        </nav>
      )}
    </section>
  )
}

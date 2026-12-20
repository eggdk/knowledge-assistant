import { useEffect, useState } from 'react'
import { pageLabels } from '../../page-context'
import { ApiError } from './api'
import { Icon, Modal } from './components'
import { impactError, listReplays, revalidate, reviewReplay } from './impact-api'
import {
  answerLabels, canReview, impactLabels, priorityLabels, reasonLabels, reviewLabels, usageText,
} from './impact-model'
import type { Decision, Impact, Replay, Source } from './impact-model'
import { formatTime, PAGE_SIZE } from './model'
import type { FileRecord } from './types'

type VersionLinks = {
  files: FileRecord[]
  onVersion: (file: FileRecord, version: number) => void
}

function Sources({ title, sources, changes, files, onVersion }: VersionLinks & {
  title: string
  sources: (Source & { label?: string })[]
  changes?: Impact['citation_changes']
}) {
  return (
    <div className="fm-impact-sources">
      <h4>{title} · {sources.length}</h4>
      {sources.map((source, index) => {
        const { relative_path: path, version_no: version, start_line: start, end_line: end } = source
        const change = changes?.find(c => c.relative_path === path && c.old_version === version && c.old_content === source.content)
        const file = files.find(f => f.path === path)
        return (
          <details className="fm-review-answer" key={`${path}:${version}:${index}`}>
            <summary>
              {source.label || `片段 ${index + 1}`} · {path} · v{version} · 第 {start}{end !== start && `–${end}`} 行
              {change && <span className="fm-impact-change">
                {change.current_version === null ? '文件已删除' : `引用变化 · 当前 v${change.current_version}`}
              </span>}
            </summary>
            <div className="fm-review-citation">
              {source.heading && <strong>{source.heading}</strong>}
              <p className="fm-review-text">{source.content}</p>
              {file && change?.current_version !== null
                ? <button className="fm-text-button" onClick={() => onVersion(file, version)}>查看文件 v{version}</button>
                : <span className="fm-impact-muted">当前文件不可用，以上为保存的片段。</span>}
            </div>
          </details>
        )
      })}
    </div>
  )
}

function AnswerColumn({ title, answer, changes, ...links }: VersionLinks & {
  title: string
  answer: Replay['old_response']
  changes?: Impact['citation_changes']
}) {
  const { answer_status: status } = answer
  return (
    <section className="fm-impact-column">
      <div className="fm-impact-line">
        <h3>{title}</h3>
        {status !== 'generated' && <span className="fm-status fm-impact-medium">{answerLabels[status]}</span>}
        {answer.model && <span className="fm-impact-muted">{answer.model}</span>}
      </div>
      <p className="fm-review-text">{answer.answer}</p>
      <Sources title="引用依据" sources={answer.citations} changes={changes} {...links} />
    </section>
  )
}

function replayTime(time: string) {
  return new Date(time).toLocaleString('zh-CN', { hour12: false })
}

export function ImpactDetail({ kbId, item, onClose, onChange, onRecord, ...links }: VersionLinks & {
  kbId: string
  item: Impact
  onClose: () => void
  onChange: () => void
  onRecord: (question: string, answer: string) => void
}) {
  const { record, priority, page_context: page } = item
  const id = record.answer_id
  const [history, setHistory] = useState<Replay[]>([])
  const [selected, setSelected] = useState('')
  const [hasMore, setHasMore] = useState(false)
  const [query, setQuery] = useState<{ offset: number; prefer?: string }>({ offset: 0 })
  const [loading, setLoading] = useState(true)
  const [readError, setReadError] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<'generate' | Decision | null>(null)
  const [comment, setComment] = useState('')
  const replay = history.find(entry => entry.review_id === selected)
  const pending = replay && canReview(replay)
  const locked = loading || !!busy
  const tokens = usageText(replay?.usage ?? null)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    listReplays(kbId, id, PAGE_SIZE + 1, query.offset, signal)
      .then(data => {
        if (signal.aborted) return
        const entries = data.slice(0, PAGE_SIZE)
        setHistory(previous => query.offset === 0 ? entries :
          [...previous, ...entries.filter(entry => !previous.some(old => old.review_id === entry.review_id))])
        if (query.offset === 0) {
          const target = entries.find(entry => entry.review_id === query.prefer) ?? entries[0]
          setSelected(target?.review_id ?? '')
        }
        setHasMore(data.length > PAGE_SIZE)
      })
      .catch(reason => { if (!signal.aborted) setReadError(impactError(reason)) })
      .finally(() => { if (!signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [kbId, id, query])

  function read(offset: number) {
    setReadError('')
    setLoading(true)
    if (!offset) {
      setHistory([])
      setSelected('')
      setComment('')
      setHasMore(false)
    }
    setQuery({ offset })
  }

  async function submit(action: 'generate' | Decision) {
    if (locked || (action !== 'generate' && !pending)) return
    setBusy(action)
    setError('')
    try {
      const result = action === 'generate'
        ? await revalidate(kbId, id)
        : await reviewReplay(kbId, id, selected, action, comment)
      if (action === 'generate') {
        // A new replay may be against a newer revision. Recheck older entries before allowing a decision.
        setHistory([result])
        setHasMore(false)
        setLoading(true)
        setQuery({ offset: 0, prefer: result.review_id })
      } else {
        setHistory(previous => previous.map(entry => entry.review_id === selected ? result : entry))
      }
      setSelected(result.review_id)
      setComment('')
      onChange()
    } catch (reason) {
      setError(impactError(reason))
      if (reason instanceof ApiError && (reason.status === 409 || reason.status === 404)) {
        read(0)
        onChange()
      } else if (reason instanceof ApiError && (reason.status === null || reason.status === 500 || reason.status === 504)) {
        // The server may have committed a write before the response was interrupted.
        setError('未收到完整的提交结果，已请求刷新核验历史。请核对最新记录后再操作。')
        read(0)
        onChange()
      }
    } finally {
      setBusy(null)
    }
  }

  return (
    <Modal title="历史回答核验详情" wide onClose={onClose} busy={!!busy}>
      <div className="fm-dialog-body fm-impact-detail">
        <div className="fm-impact-line">
          <span className={`fm-status fm-impact-${priority}`}>{priorityLabels[priority]}</span>
          <span>{impactLabels[item.status]}</span>
          {item.reasons.map(reason => <span key={reason}>{reasonLabels[reason]}</span>)}
          <span className="fm-impact-muted">{formatTime(record.created_at)} · {page ? pageLabels[page] : '未指定页面'}</span>
        </div>
        <h3 className="fm-impact-question">{record.question}</h3>
        {record.history.length > 0 && <details className="fm-review-answer">
          <summary>前序问题（{record.history.length}）</summary>
          <ol>{record.history.map((question, index) => <li key={index}>{question}</li>)}</ol>
        </details>}
        <div className="fm-impact-toolbar">
          <label className="fm-select-filter">核验历史
            <select aria-label="核验历史" value={selected} disabled={locked || !history.length}
              onChange={event => { setSelected(event.target.value); setComment(''); setError('') }}>
              {!history.length && <option value="">{loading ? '正在读取…' : readError ? '未能读取' : '暂无记录'}</option>}
              {history.map((entry, index) => <option value={entry.review_id} key={entry.review_id}>
                {index === 0 && '最新 · '}{replayTime(entry.created_at)} · {reviewLabels[entry.review_status]}
                {!entry.is_current && '（已过期）'}
              </option>)}
            </select>
          </label>
          {hasMore && !readError && <button className="fm-text-button" disabled={locked}
            onClick={() => read(history.length)}>{loading ? '加载中…' : '加载更早记录'}</button>}
          <span className="fm-impact-cost">重新核验可能产生模型费用</span>
          <button className="fm-button fm-primary" disabled={locked || !!readError}
            onClick={() => void submit('generate')}>
            <Icon name="refresh" size={15} />{busy === 'generate' ? '核验中…' : '重新核验'}
          </button>
        </div>
        {readError && <div className="fm-error" role="alert">{readError} <button className="fm-text-button"
          disabled={locked} onClick={() => read(query.offset)}>重试读取</button></div>}
        {error && <p className="fm-error" role="alert">{error}</p>}
        {replay && !replay.is_current && <p className="fm-impact-warning" role="status">
          知识库已更新，需重新核验。这条记录仅供查看。
        </p>}
        {(replay ? !replay.context_available : item.reasons.includes('legacy_snapshot_missing')) &&
          <p className="fm-impact-warning">原检索配置不完整，按当前默认设置重新核验。</p>}
        <div className="fm-impact-compare" key={selected}>
          <AnswerColumn title="原始回答" answer={replay?.old_response ?? record.response}
            changes={item.citation_changes} {...links} />
          {replay ? <AnswerColumn title="候选新回答" answer={replay.new_response} {...links} /> : (
            <section className="fm-impact-column">
              <h3>当前候选资料</h3>
              <p className="fm-impact-muted">可先检查检索片段，点击「重新核验」生成候选答案。</p>
              <Sources title="检索片段" sources={item.current_matches} {...links} />
            </section>
          )}
        </div>
        {replay && <>
          <div className="fm-impact-line fm-impact-result" role="status">
            <span className={`fm-status fm-impact-${replay.review_status}`}>{reviewLabels[replay.review_status]}</span>
            <span>核验于 {replayTime(replay.created_at)}</span>
            {tokens && <span>{tokens}</span>}
          </div>
          <details className="fm-review-answer fm-impact-current">
            <summary>当前候选资料（{item.current_matches.length}）</summary>
            <Sources title="当前检索片段" sources={item.current_matches} {...links} />
          </details>
          {pending ? <label className="fm-impact-comment">审核备注（选填）
            <textarea className="fm-text-input" rows={2} maxLength={2000} value={comment}
              placeholder="记录核对依据或驳回原因" disabled={locked} onChange={event => setComment(event.target.value)} />
          </label> : <>
            {replay.reviewed_at && <p className="fm-impact-muted">审核于 {replayTime(replay.reviewed_at)}</p>}
            {replay.review_comment && <p className="fm-review-text">审核备注 · {replay.review_comment}</p>}
          </>}
        </>}
      </div>
      <footer className="fm-dialog-footer fm-impact-footer">
        <span className="fm-impact-muted">审核只保存决定和备注，补录问答对需另行确认。</span>
        <button className="fm-button" onClick={onClose} disabled={!!busy}>关闭</button>
        {pending && <>
          <button className="fm-button" disabled={locked} onClick={() => void submit('rejected')}>
            {busy === 'rejected' ? '提交中…' : '驳回'}
          </button>
          <button className="fm-button fm-primary" disabled={locked} onClick={() => void submit('approved')}>
            {busy === 'approved' ? '提交中…' : '审核通过'}
          </button>
        </>}
        {replay?.is_current && replay.review_status === 'approved' &&
          <button className="fm-button fm-primary" disabled={locked} onClick={() =>
            onRecord(record.question, replay.new_response.answer_status === 'generated' ? replay.new_response.answer : '')
          }><Icon name="plus" size={16} />补录问答对</button>}
      </footer>
    </Modal>
  )
}

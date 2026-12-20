import { useState } from 'react'
import { Modal } from './components'
import { impactError, revalidateBatch } from './impact-api'
import { answerLabels, priorityLabels, usageText } from './impact-model'
import type { BatchItem, Impact } from './impact-model'

export function BatchDialog({ kbId, items, onClose, onChange, onView }: {
  kbId: string
  items: Impact[]
  onClose: () => void
  onChange: () => void
  onView: (item: Impact) => void
}) {
  const [reuse, setReuse] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [results, setResults] = useState<BatchItem[]>([])
  const [usage, setUsage] = useState('')
  const failures = results.filter(row => row.status === 'failed')
  const changed = failures.some(row => row.error_code === 409 || row.error_code === 404)
  const ids = results.length ? failures.map(row => row.answer_id) : items.map(item => item.record.answer_id)

  async function run() {
    if (busy || !ids.length || changed) return
    setBusy(true)
    setError('')
    try {
      const batch = await revalidateBatch(kbId, ids, reuse)
      setResults(previous => previous.length
        ? previous.map(row => batch.items.find(next => next.answer_id === row.answer_id) ?? row)
        : batch.items)
      setUsage(usageText(batch.usage))
    } catch (reason) {
      setError(impactError(reason))
      // A lost response may still have created reviews on the server.
      setReuse(true)
    } finally {
      setBusy(false)
      onChange()
    }
  }

  return (
    <Modal title="批量核验" wide busy={busy} onClose={onClose}
      description={`已选择 ${items.length} 条回答，逐条核验可能产生模型费用。`}>
      <div className="fm-dialog-body fm-impact-batch">
        {!results.length && <label>
          <input type="checkbox" checked={reuse} disabled={busy} onChange={event => setReuse(event.target.checked)} />
          复用当前版本待审核或已通过的结果
        </label>}
        {!reuse && !results.length && <p className="fm-impact-warning">已关闭复用，所有选中的回答都会重新核验。</p>}
        {results.length > 0 && <div className="fm-impact-line" role="status">
          <strong>新核验 {results.filter(row => row.status === 'generated').length}</strong>
          <strong>已复用 {results.filter(row => row.status === 'reused').length}</strong>
          <strong>失败 {failures.length}</strong>
          {usage && <span>本次请求 · {usage}</span>}
        </div>}
        <ol className="fm-impact-batch-list">
          {items.map((item, index) => {
            const row = results[index]
            return (
              <li key={item.record.answer_id}>
                <div className="fm-impact-line">
                  <span className={`fm-status fm-impact-${item.priority}`}>{priorityLabels[item.priority]}</span>
                  <span>{item.record.question}</span>
                  {row && row.status !== 'failed' && <>
                    <span className={`fm-status fm-impact-${row.status === 'reused' ? 'pending' : 'approved'}`}>
                      {row.status === 'reused' ? '已复用' : '核验完成'} · {answerLabels[row.result.new_response.answer_status]}
                    </span>
                    <button className="fm-text-button" disabled={busy} onClick={() => onView(item)}>查看详情</button>
                  </>}
                </div>
                {row?.status === 'failed' && <p className="fm-error">失败（{row.error_code}）{impactError(row.error_code)}</p>}
              </li>
            )
          })}
        </ol>
        {error && <p className="fm-error" role="alert">{error} 重试时建议保留复用选项。</p>}
        {changed && <p className="fm-impact-warning" role="alert">记录或知识库已变化，清单已请求刷新。请返回清单重新选择。</p>}
        {busy && <p role="status" className="fm-impact-muted">正在核验 {ids.length} 条回答，请等待本次请求完成…</p>}
      </div>
      <footer className="fm-dialog-footer">
        <button className="fm-button" disabled={busy} onClick={onClose}>{results.length ? '返回清单' : '取消'}</button>
        {!changed && ids.length > 0 && <button className="fm-button fm-primary" disabled={busy} onClick={() => void run()}>
          {busy ? '核验中…' : results.length ? `重试失败项（${ids.length}）` : error ? '重新提交' : '开始核验'}
        </button>}
      </footer>
    </Modal>
  )
}

import { useEffect, useRef, useState } from 'react'
import { ApiError, createQaPair, getConflictVersion, getQaPair, updateQaPair } from './api'
import { Modal } from './components'
import type { FileRecord, QaPair } from './types'

export function QaDialog({ kbId, kbName, initialQuestion, initialAnswer = '', file, onSaved, onClose, onRefresh, onViewText }: {
  kbId: string
  kbName: string
  initialQuestion: string
  initialAnswer?: string
  file?: FileRecord
  onSaved: (searchable: boolean, status: 'created' | 'updated' | 'unchanged') => Promise<void>
  onClose: () => void
  onRefresh: () => void
  onViewText: (file: FileRecord) => void
}) {
  const [fields, setFields] = useState({ question: initialQuestion, answer: initialAnswer })
  const [version, setVersion] = useState<number | null>(null)
  const [latest, setLatest] = useState<QaPair | null>(null)
  const [blocked, setBlocked] = useState<'conflict' | 'missing' | 'legacy' | null>(null)
  const [readAttempt, setReadAttempt] = useState({ compare: false })
  const [loading, setLoading] = useState(!!file)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const saving = useRef(false)
  const ready = !file || version !== null

  useEffect(() => {
    if (!file) return
    const controller = new AbortController()
    const { signal } = controller
    getQaPair(file, signal).then((entry) => {
      if (signal.aborted) return
      if (readAttempt.compare) setLatest(entry)
      else {
        setFields({ question: entry.question, answer: entry.answer })
        setVersion(entry.versionNo)
      }
    }).catch((reason: unknown) => {
      if (signal.aborted) return
      if (reason instanceof ApiError && reason.status === 409) {
        setBlocked('legacy')
        setError('这条旧问答对无法自动拆分，请查看提取文本。')
      } else {
        if (reason instanceof ApiError && reason.status === 404) setBlocked('missing')
        setError(reason instanceof Error ? reason.message : '读取问答对失败，请重试。')
      }
    }).finally(() => {
      if (!signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [file, readAttempt])

  function read(compare: boolean) {
    setLoading(true)
    setError('')
    setReadAttempt({ compare })
  }

  function useLatest(keepDraft: boolean) {
    if (!latest) return
    if (!keepDraft) setFields({ question: latest.question, answer: latest.answer })
    setVersion(latest.versionNo)
    setLatest(null)
    setBlocked(null)
    setError('')
  }

  return (
    <Modal title={file ? '编辑问答对' : '录入问答对'} description={`保存到「${kbName}」`} onClose={onClose} busy={busy}>
      <form onSubmit={async (event) => {
        event.preventDefault()
        if (saving.current || !ready || loading || blocked) return
        const question = fields.question.trim()
        const answer = fields.answer.trim()
        if (!question || !answer) {
          setError('请填写问题和答案。')
          return
        }
        saving.current = true
        setBusy(true)
        setError('')
        try {
          if (file && version !== null) {
            const result = await updateQaPair(file, { question, answer }, version)
            await onSaved(result.searchable, result.status)
          } else {
            await onSaved(await createQaPair(kbId, question, answer), 'created')
          }
        } catch (reason) {
          if (file && reason instanceof ApiError && reason.status === 409) {
            const current = getConflictVersion(reason)
            setBlocked('conflict')
            setError(`问答对版本已变化${current === null ? '' : `（当前 v${current}）`}。草稿已保留，请加载最新内容。`)
          } else {
            if (file && reason instanceof ApiError && reason.status === 404) setBlocked('missing')
            setError(reason instanceof Error ? reason.message : '保存失败，请重试。')
          }
        } finally {
          setBusy(false)
          saving.current = false
        }
      }}>
        <div className="fm-dialog-body fm-qa-fields">
          {initialAnswer && <p className="fm-inline-note">已填入核验通过的候选答案。请核对内容并整理引用标记，保存后才会新增问答对。</p>}
          {version !== null && <p className="fm-help" role="status">编辑基于 v{version}</p>}
          {ready && <div>
            <label className="fm-field-label" htmlFor="qa-question">问题</label>
            <textarea
              id="qa-question"
              autoFocus={!file}
              required
              className="fm-text-input"
              rows={2}
              maxLength={1000}
              disabled={busy}
              value={fields.question}
              onChange={(event) => {
                setFields({ ...fields, question: event.target.value })
                if (!blocked) setError('')
              }}
            />
          </div>}
          {ready && <div>
            <label className="fm-field-label" htmlFor="qa-answer">答案</label>
            <textarea
              id="qa-answer"
              required
              className="fm-text-input"
              rows={6}
              maxLength={10000}
              disabled={busy}
              value={fields.answer}
              onChange={(event) => {
                setFields({ ...fields, answer: event.target.value })
                if (!blocked) setError('')
              }}
            />
          </div>}
          {loading && <p className="fm-help" role="status">正在读取问答对…</p>}
          {error && <p className="fm-error" role="alert">{error}</p>}
          {blocked === 'missing' && <button type="button" className="fm-button" onClick={onRefresh}>刷新文件列表</button>}
          {file && blocked === 'legacy' && (
            <button type="button" className="fm-button" onClick={() => onViewText(file)}>查看提取文本</button>
          )}
          {file && error && !blocked && !ready && (
            <button type="button" className="fm-button" onClick={() => read(false)}>重试</button>
          )}
          {blocked === 'conflict' && !latest && (
            <button type="button" className="fm-button" disabled={loading} onClick={() => read(true)}>加载最新内容</button>
          )}
          {latest && (
            <section aria-label="最新问答对">
              <h3 className="fm-preview-label">最新版本 v{latest.versionNo}</h3>
              <pre className="fm-document-preview" tabIndex={0}>{`问题\n${latest.question}\n\n答案\n${latest.answer}`}</pre>
              <div className="fm-qa-actions">
                <button type="button" className="fm-button" onClick={() => useLatest(false)}>采用最新内容</button>
                <button type="button" className="fm-button" onClick={() => useLatest(true)}>保留草稿并继续编辑</button>
              </div>
            </section>
          )}
        </div>
        <footer className="fm-dialog-footer">
          <button type="button" className="fm-button" disabled={busy} onClick={onClose}>取消</button>
          <button type="submit" className="fm-button fm-primary" disabled={busy || loading || !ready || !!blocked}>
            {busy ? '正在保存…' : '保存问答对'}
          </button>
        </footer>
      </form>
    </Modal>
  )
}

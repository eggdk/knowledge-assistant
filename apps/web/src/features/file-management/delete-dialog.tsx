import { useEffect, useRef, useState } from 'react'
import { deleteDocument } from './api'
import { Modal } from './components'
import { isQaPair } from './model'
import type { FileRecord } from './types'

export function DeleteDialog({
  file,
  question,
  onDeleted,
  onClose,
}: {
  file: FileRecord
  question?: string
  onDeleted: () => Promise<void>
  onClose: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [deleted, setDeleted] = useState(false)
  const [error, setError] = useState('')
  const action = useRef<HTMLButtonElement>(null)
  const qa = isQaPair(file.path)
  const itemLabel = qa ? '问答对' : '文件'
  useEffect(() => {
    if (error && !busy) action.current?.focus()
  }, [error, busy])

  async function remove() {
    if (busy || deleted) return
    setBusy(true)
    setError('')
    try {
      await deleteDocument(file.kbId, file.id)
      setDeleted(true)
      try {
        await onDeleted()
      } catch {
        setError(`${itemLabel}已删除，但列表刷新失败。请关闭弹窗后点击“刷新列表”核对，无需重复删除。`)
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '删除失败，请刷新列表核对后再试。')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      title={deleted ? `${itemLabel}已删除` : `删除${itemLabel}`}
      description="从当前知识库移除这份资料"
      busy={busy}
      onClose={onClose}
    >
      <div className="fm-dialog-body" aria-busy={busy}>
        <p className="fm-delete-path">{question || file.path}</p>
        <p>
          {qa
            ? '删除后，该问答对将从列表和当前知识库的检索结果中移除。'
            : '删除后，这份文件不再出现在列表或参与后续问答检索。历史版本和原件仍由后端保留，重新上传同路径文件可以恢复。'}
        </p>
        {error && (
          <p className="fm-error" role="alert">
            {error}
          </p>
        )}
      </div>
      <footer className="fm-dialog-footer">
        {!deleted && (
          <button className="fm-button" autoFocus disabled={busy} onClick={onClose}>
            取消
          </button>
        )}
        <button
          ref={action}
          className={`fm-button ${deleted ? 'fm-primary' : 'fm-danger'}`}
          disabled={busy}
          onClick={deleted ? onClose : () => { void remove() }}
        >
          {deleted ? '完成' : busy ? '正在删除…' : '确认删除'}
        </button>
      </footer>
    </Modal>
  )
}

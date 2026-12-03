import { useEffect, useState } from 'react'
import { ApiError, getQaPair } from './api'
import { Status } from './components'
import { fileName, formatTime } from './model'
import type { FileRecord, QaPair } from './types'

export function QaListRow({ file, onEdit, onDetail, onDelete }: {
  file: FileRecord
  onEdit: () => void
  onDetail: () => void
  onDelete: (question?: string) => void
}) {
  const [entry, setEntry] = useState<QaPair | null>(null)
  const [readError, setReadError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    getQaPair(file, controller.signal, file.versionNo)
      .then((result) => {
        if (!controller.signal.aborted) setEntry(result)
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.status === 409) setReadError('旧条目，请查看详情')
        else if (error instanceof ApiError && error.status === 404) setReadError('条目已移除，请刷新列表')
        else setReadError('暂时无法读取问题')
      })
    return () => controller.abort()
  }, [file])

  const label = entry?.question || fileName(file.path)

  return (
    <tr>
      <td>
        {entry ? (
          <span className="fm-qa-question" title={entry.question}>{entry.question}</span>
        ) : (
          <>
            <span className="fm-cell-muted">{readError || '正在读取问题…'}</span>
            {readError && <span className="fm-path" title={file.path}>{file.path}</span>}
          </>
        )}
      </td>
      <td className="fm-cell-muted">v{file.versionNo}</td>
      <td className="fm-cell-muted fm-time">{formatTime(file.importedAt)}</td>
      <td><Status searchable={file.searchable} /></td>
      <td>
        <div className="fm-row-actions">
          <button className="fm-text-button" aria-label={`编辑问答对 ${label}`} onClick={onEdit}>编辑</button>
          <span aria-hidden="true" />
          <button className="fm-text-button" aria-label={`查看问答对 ${label} 详情`} onClick={onDetail}>详情</button>
          <span aria-hidden="true" />
          <button className="fm-text-button fm-delete-link" aria-label={`删除问答对 ${label}`} onClick={() => onDelete(entry?.question)}>删除</button>
        </div>
      </td>
    </tr>
  )
}

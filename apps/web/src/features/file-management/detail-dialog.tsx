import { useEffect, useRef, useState } from 'react'
import { downloadDocument, getDocumentDetail } from './api'
import { Icon, Modal, Status } from './components'
import { fileName, fileTypeLabel, formatSize, formatTime } from './model'
import type { DocumentDetail, FileRecord } from './types'

export function DetailDialog({ file, kbName, initialVersion, onClose }: {
  file: FileRecord
  kbName: string
  initialVersion?: number
  onClose: () => void
}) {
  const [version, setVersion] = useState<number | null>(initialVersion ?? null)
  const [currentVersion, setCurrentVersion] = useState(Math.max(file.versionNo, initialVersion ?? 0))
  const [reload, setReload] = useState(0)
  const [detail, setDetail] = useState<DocumentDetail | null>(null)
  const [error, setError] = useState('')
  const [downloadError, setDownloadError] = useState('')
  const [downloading, setDownloading] = useState(false)
  const downloadRequest = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getDocumentDetail(file, version, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return
        setDetail(result)
        if (version === null) setCurrentVersion(result.versionNo)
      })
      .catch((reason: Error) => {
        if (!controller.signal.aborted) setError(reason.message)
      })
    return () => controller.abort()
  }, [file, version, reload])

  useEffect(() => () => downloadRequest.current?.abort(), [])

  async function saveOriginal(loaded: DocumentDetail) {
    if (downloadRequest.current) return
    const controller = new AbortController()
    downloadRequest.current = controller
    setDownloading(true)
    setDownloadError('')
    try {
      const blob = await downloadDocument(file, loaded.versionNo, controller.signal)
      if (controller.signal.aborted) return
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = fileName(loaded.path)
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (reason) {
      if (!controller.signal.aborted)
        setDownloadError(reason instanceof Error ? reason.message : '下载失败，请重试。')
    } finally {
      downloadRequest.current = null
      if (!controller.signal.aborted) setDownloading(false)
    }
  }

  return (
    <Modal title="文件详情" side onClose={onClose}>
      <div className="fm-dialog-body">
        <div className="fm-detail-title">
          <span className={`fm-file-icon fm-file-${file.type?.toLowerCase() ?? 'unknown'}`}>
            <Icon name="files" size={26} />
          </span>
          <h3>{fileName(file.path)}</h3>
        </div>
        {version === null && <Status searchable={file.searchable} />}
        <div className="fm-version-field">
          <label htmlFor="detail-version">文件版本</label>
          <select id="detail-version" className="fm-text-input" disabled={downloading} value={version ?? ''} onChange={(event) => {
            setDetail(null)
            setError('')
            setDownloadError('')
            setVersion(event.target.value ? Number(event.target.value) : null)
          }}>
            <option value="">当前版本（v{currentVersion}）</option>
            {initialVersion === currentVersion && <option value={initialVersion}>引用版本（v{initialVersion}）</option>}
            {Array.from({ length: currentVersion - 1 }, (_, index) => currentVersion - index - 1)
              .map((number) => <option key={number} value={number}>v{number}</option>)}
          </select>
        </div>
        {error && (
          <div className="fm-detail-error">
            <p className="fm-error" role="alert">{error}</p>
            <button className="fm-button" onClick={() => {
              setError('')
              setReload((value) => value + 1)
            }}>重试</button>
          </div>
        )}
        {!detail && !error && <p className="fm-help" role="status">正在读取文件详情…</p>}
        {detail && (
          <>
            <h4 className="fm-preview-label">提取文本</h4>
            <pre className="fm-document-preview" tabIndex={0} aria-label="提取文本">
              {detail.content || '此版本没有可预览的文本。'}
            </pre>
            {!detail.originalAvailable && <p className="fm-help">此版本未保存原件。</p>}
            {downloadError && <p className="fm-error" role="alert">{downloadError}</p>}
            <dl className="fm-detail-list">
              {[
                ['所属知识库', kbName],
                ['文件 ID', file.id],
                ['相对路径', detail.path],
                ['文件类型', fileTypeLabel(file.type)],
                ['原件大小', formatSize(detail.originalSize)],
                ['导入时间', formatTime(detail.importedAt)],
                ['版本', `v${detail.versionNo}`],
                ['SHA-256', detail.sha256],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </div>
      <footer className="fm-dialog-footer">
        <button className="fm-button" onClick={onClose}>关闭</button>
        <button
          className="fm-button fm-primary"
          disabled={!detail?.originalAvailable || downloading}
          onClick={() => detail && void saveOriginal(detail)}
        >
          {downloading ? '正在下载…' : '下载原件'}
        </button>
      </footer>
    </Modal>
  )
}

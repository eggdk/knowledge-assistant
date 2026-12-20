import { fileName, fileType } from './model'
import type { DocumentDetail, FileRecord, ImportCandidate, ImportResult, KnowledgeBase, QaFields, QaPair, QaUpdate, ReviewRecord } from './types'

export const BASE_PATH = '/api/knowledge-bases'
export const BAD_RESPONSE = '后端返回的数据格式异常，请刷新列表核对实际结果后再操作。'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null = null,
    readonly detail?: unknown,
  ) {
    super(message)
  }
}

export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

type RequestOptions = RequestInit & {
  timeoutMs?: number
  responseType?: 'json' | 'empty' | 'download'
  notFound?: string
}

export async function request(path: string, options: RequestOptions = {}): Promise<unknown> {
  const { responseType = 'json', notFound = '知识库不存在，请刷新知识库列表。', timeoutMs = 60_000, ...init } = options
  const timeout = new AbortController()
  const timer = window.setTimeout(() => timeout.abort(), timeoutMs)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout.signal]) : timeout.signal
  try {
    const response = await fetch(path, { ...init, signal })
    if (!response.ok) {
      if ([500, 502, 503, 504].includes(response.status))
        throw new ApiError(
          '后端暂时不可用，请确认本地 8000 端口的服务已启动，然后重试。',
          response.status,
        )
      if (response.status === 404) throw new ApiError(notFound, 404)
      if (response.status === 413) throw new ApiError('上传内容过大，请减少文件数量或大小。', 413)
      let detail: unknown
      try {
        const body: unknown = await response.json()
        if (isObject(body)) detail = body.detail
      } catch {
        /* A proxy may return HTML rather than the API error shape. */
      }
      throw new ApiError(
        typeof detail === 'string' && detail
          ? `请求被拒绝：${detail}`
          : `请求失败（HTTP ${response.status}），请检查输入后重试。`,
        response.status,
        detail,
      )
    }
    if (responseType === 'empty') {
      if (response.status !== 204) throw new ApiError(BAD_RESPONSE)
      return
    }
    if (responseType === 'download') {
      if (response.headers.get('content-type')?.split(';')[0] !== 'application/octet-stream')
        throw new ApiError(BAD_RESPONSE)
      return await response.blob()
    }
    try {
      return (await response.json()) as unknown
    } catch {
      throw new ApiError(BAD_RESPONSE)
    }
  } catch (error) {
    if (options.signal?.aborted || error instanceof ApiError) throw error
    if (timeout.signal.aborted)
      throw new ApiError('等待后端超时，请先刷新列表核对结果，避免重复提交。')
    throw new ApiError(
      '无法连接本地后端，请确认 8000 端口服务已启动。若操作中断，请先刷新列表核对结果。',
    )
  } finally {
    window.clearTimeout(timer)
  }
}

function parseBase(value: unknown): KnowledgeBase {
  if (
    !isObject(value) ||
    typeof value.id !== 'string' ||
    !value.id ||
    typeof value.name !== 'string'
  )
    throw new ApiError(BAD_RESPONSE)
  return { id: value.id, name: value.name }
}

export async function listBases(signal?: AbortSignal): Promise<KnowledgeBase[]> {
  const data = await request(BASE_PATH, { signal })
  if (!Array.isArray(data)) throw new ApiError(BAD_RESPONSE)
  return data.map(parseBase)
}

export async function createBase(name: string): Promise<KnowledgeBase> {
  return parseBase(
    await request(BASE_PATH, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    }),
  )
}

export async function listDocuments(kbId: string, signal?: AbortSignal): Promise<FileRecord[]> {
  const data = await request(`${BASE_PATH}/${encodeURIComponent(kbId)}/documents`, { signal })
  if (!Array.isArray(data)) throw new ApiError(BAD_RESPONSE)
  return data.map((value: unknown): FileRecord => {
    if (
      !isObject(value) ||
      typeof value.id !== 'string' ||
      typeof value.relative_path !== 'string' ||
      typeof value.version_no !== 'number' ||
      !Number.isInteger(value.version_no) ||
      value.version_no < 1 ||
      typeof value.sha256 !== 'string' ||
      typeof value.imported_at !== 'string' ||
      !Number.isFinite(Date.parse(value.imported_at)) ||
      typeof value.searchable !== 'boolean'
    )
      throw new ApiError(BAD_RESPONSE)
    return {
      id: value.id,
      kbId,
      path: value.relative_path,
      type: fileType(value.relative_path),
      size: null,
      importedAt: value.imported_at,
      versionNo: value.version_no,
      sha256: value.sha256,
      searchable: value.searchable,
    }
  })
}

export async function deleteDocument(kbId: string, documentId: string): Promise<void> {
  await request(documentPath(kbId, documentId), {
    method: 'DELETE',
    responseType: 'empty',
    notFound: '文件或知识库不存在，请关闭弹窗后刷新列表核对。',
  })
}

function documentPath(kbId: string, documentId: string) {
  return `${BASE_PATH}/${encodeURIComponent(kbId)}/documents/${encodeURIComponent(documentId)}`
}

export function positiveInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value > 0
}

export async function getDocumentDetail(
  file: FileRecord,
  version: number | null,
  signal: AbortSignal,
): Promise<DocumentDetail> {
  const query = version === null ? '' : `?version_no=${version}`
  const data = await request(`${documentPath(file.kbId, file.id)}${query}`, {
    signal,
    notFound: '文件或指定版本不存在，请刷新列表核对。',
  })
  if (
    !isObject(data) || data.id !== file.id || typeof data.relative_path !== 'string' ||
    !positiveInteger(data.version_no) || (version !== null && data.version_no !== version) ||
    typeof data.imported_at !== 'string' || !Number.isFinite(Date.parse(data.imported_at)) ||
    typeof data.sha256 !== 'string' || typeof data.content !== 'string' ||
    typeof data.original_available !== 'boolean' ||
    !(data.original_size_bytes === null ||
      (typeof data.original_size_bytes === 'number' &&
        Number.isSafeInteger(data.original_size_bytes) && data.original_size_bytes >= 0))
  ) throw new ApiError(BAD_RESPONSE)
  return {
    path: data.relative_path,
    versionNo: data.version_no,
    importedAt: data.imported_at,
    sha256: data.sha256,
    content: data.content,
    originalAvailable: data.original_available,
    originalSize: data.original_size_bytes,
  }
}

export async function downloadDocument(file: FileRecord, version: number, signal: AbortSignal): Promise<Blob> {
  const data = await request(`${documentPath(file.kbId, file.id)}/download?version_no=${version}`, {
    responseType: 'download',
    signal,
    notFound: '该版本的原件已不可用，请重新读取文件详情。',
  })
  if (!(data instanceof Blob)) throw new ApiError(BAD_RESPONSE)
  return data
}

export async function createQaPair(kbId: string, question: string, answer: string): Promise<boolean> {
  const data = await request(`${BASE_PATH}/${encodeURIComponent(kbId)}/qa-pairs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, answer }),
  })
  if (!isObject(data) || data.status !== 'created' || typeof data.document_id !== 'string' ||
    typeof data.searchable !== 'boolean') throw new ApiError(BAD_RESPONSE)
  return data.searchable
}

const QA_NOT_FOUND = '问答对已删除或不存在，请刷新文件列表。'

export function getConflictVersion(error: ApiError): number | null {
  const detail = error.detail
  return error.status === 409 && isObject(detail) && positiveInteger(detail.current_version_no)
    ? detail.current_version_no
    : null
}

function qaPairPath(file: FileRecord) {
  return `${BASE_PATH}/${encodeURIComponent(file.kbId)}/qa-pairs/${encodeURIComponent(file.id)}`
}

export async function getQaPair(file: FileRecord, signal: AbortSignal, version?: number): Promise<QaPair> {
  const query = version === undefined ? '' : `?version_no=${version}`
  const data = await request(`${qaPairPath(file)}${query}`, { signal, notFound: QA_NOT_FOUND })
  if (!isObject(data) || data.document_id !== file.id || !positiveInteger(data.version_no) ||
    (version !== undefined && data.version_no !== version) ||
    typeof data.question !== 'string' || typeof data.answer !== 'string') throw new ApiError(BAD_RESPONSE)
  return { question: data.question, answer: data.answer, versionNo: data.version_no }
}

export async function updateQaPair(file: FileRecord, fields: QaFields, version: number): Promise<QaUpdate> {
  const data = await request(qaPairPath(file), {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...fields, expected_version_no: version }),
    notFound: QA_NOT_FOUND,
  })
  if (!isObject(data) || data.document_id !== file.id || !positiveInteger(data.version_no) ||
    (data.status !== 'updated' && data.status !== 'unchanged') || typeof data.searchable !== 'boolean')
    throw new ApiError(BAD_RESPONSE)
  return { status: data.status, searchable: data.searchable }
}

function parseCitation(value: unknown): ReviewRecord['citations'][number] {
  if (!isObject(value) || typeof value.label !== 'string' || typeof value.relative_path !== 'string' ||
    !positiveInteger(value.version_no) || !positiveInteger(value.start_line) ||
    !positiveInteger(value.end_line) || typeof value.content !== 'string') throw new ApiError(BAD_RESPONSE)
  return {
    label: value.label,
    path: value.relative_path,
    version: value.version_no,
    startLine: value.start_line,
    endLine: value.end_line,
    content: value.content,
  }
}

export async function listReviewRecords(
  kbId: string, limit: number, offset: number, signal: AbortSignal,
): Promise<ReviewRecord[]> {
  const data = await request(
    `${BASE_PATH}/${encodeURIComponent(kbId)}/answer-records?needs_review=true&limit=${limit}&offset=${offset}`,
    { signal },
  )
  if (!Array.isArray(data)) throw new ApiError(BAD_RESPONSE)
  return data.map((value: unknown): ReviewRecord => {
    if (!isObject(value) || typeof value.answer_id !== 'string' || typeof value.question !== 'string' ||
      typeof value.created_at !== 'string' || !Number.isFinite(Date.parse(value.created_at)) ||
      !(value.rating === null || value.rating === 'helpful' || value.rating === 'unhelpful') ||
      !(value.comment === null || typeof value.comment === 'string') || !isObject(value.response) ||
      typeof value.response.answer !== 'string' || !Array.isArray(value.response.citations) ||
      (value.response.answer_status !== 'insufficient_evidence' && value.rating !== 'unhelpful'))
      throw new ApiError(BAD_RESPONSE)
    return {
      id: value.answer_id,
      question: value.question,
      answer: value.response.answer,
      insufficientEvidence: value.response.answer_status === 'insufficient_evidence',
      rating: value.rating,
      comment: value.comment,
      createdAt: value.created_at,
      citations: value.response.citations.map(parseCitation),
    }
  })
}

export async function uploadDocuments(
  kbId: string,
  candidates: ImportCandidate[],
): Promise<ImportResult[]> {
  const form = new FormData()
  for (const candidate of candidates) {
    form.append('files', candidate.file, fileName(candidate.path))
    form.append('relative_paths', candidate.path)
  }
  const data = await request(`${BASE_PATH}/${encodeURIComponent(kbId)}/documents/import`, {
    method: 'POST',
    body: form,
  })
  if (
    !isObject(data) ||
    !Array.isArray(data.files) ||
    data.files.length !== candidates.length ||
    typeof data.failed !== 'number'
  )
    throw new ApiError(BAD_RESPONSE)
  const pending = new Set(candidates.map((candidate) => candidate.path))
  const results = data.files.map((value: unknown): ImportResult => {
    if (
      !isObject(value) ||
      typeof value.relative_path !== 'string' ||
      !pending.delete(value.relative_path) ||
      !['created', 'updated', 'unchanged', 'failed'].includes(String(value.status)) ||
      typeof value.searchable !== 'boolean' ||
      !(value.version_no === null || typeof value.version_no === 'number')
    )
      throw new ApiError(BAD_RESPONSE)
    const status = value.status as 'created' | 'updated' | 'unchanged' | 'failed'
    const labels = {
      created: '新增成功',
      updated: '更新成功',
      unchanged: '内容未变化',
      failed: '导入失败',
    }
    return {
      path: value.relative_path,
      status,
      versionNo: value.version_no as number | null,
      searchable: value.searchable,
      reason:
        status === 'failed'
          ? typeof value.error === 'string'
            ? value.error
            : '后端未返回具体失败原因'
          : `${labels[status]} · ${value.searchable ? '可检索' : '待建立文本块'}`,
    }
  })
  if (pending.size || results.filter((result) => result.status === 'failed').length !== data.failed)
    throw new ApiError(BAD_RESPONSE)
  return results
}

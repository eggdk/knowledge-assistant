import { isPageContext } from '../../page-context'
import { ApiError, BAD_RESPONSE, BASE_PATH, isObject, positiveInteger, request } from './api'
import { answerLabels, impactLabels, priorityLabels, reasonLabels, reviewLabels } from './impact-model'
import type { Batch, Decision, Impact, ImpactSummary, Replay, Usage } from './impact-model'

export function impactError(reason: unknown) {
  const status = reason instanceof ApiError ? reason.status : reason
  switch (status) {
    case 404: return '知识库、历史回答或核验记录不存在，请刷新列表。'
    case 409: return '知识库或审核状态已变化，请刷新清单并重新检查，过期结果需重新核验。'
    case 422: return '请求参数无效，请检查所选记录和审核备注。'
    case 503: return '模型未配置，请联系管理员启用模型服务。仍可查看和检查原文。'
    case 502: return '模型核验失败，请稍后重试。历史回答已保留。'
    default: return reason instanceof Error ? reason.message : '核验请求失败，请重试。'
  }
}

function validTime(value: unknown) {
  return typeof value === 'string' && Number.isFinite(Date.parse(value))
}

function known(labels: object, value: unknown) {
  return typeof value === 'string' && Object.hasOwn(labels, value)
}

function validUsage(value: unknown): value is Usage {
  return isObject(value) && Object.values(value).every(n => typeof n === 'number' && Number.isSafeInteger(n) && n >= 0)
}

function validSource(value: unknown) {
  return isObject(value) && typeof value.relative_path === 'string' && positiveInteger(value.version_no)
    && positiveInteger(value.start_line) && positiveInteger(value.end_line) && value.start_line <= value.end_line
    && typeof value.heading === 'string' && typeof value.content === 'string'
}

function validAnswer(value: unknown) {
  return isObject(value) && typeof value.answer === 'string' && known(answerLabels, value.answer_status)
    && (value.model === null || typeof value.model === 'string') && Array.isArray(value.citations)
    && value.citations.every(c => validSource(c) && typeof c.label === 'string')
}

function validReview(value: unknown) {
  return isObject(value) && typeof value.review_id === 'string' && !!value.review_id
    && typeof value.review_status === 'string' && ['pending', 'approved', 'rejected'].includes(value.review_status)
    && (value.review_comment === null || typeof value.review_comment === 'string')
    && validTime(value.created_at) && (value.reviewed_at === null || validTime(value.reviewed_at))
    && typeof value.is_current === 'boolean'
}

function validReplay(value: unknown, id: string): value is Replay {
  return isObject(value) && validReview(value) && validAnswer(value.old_response) && validAnswer(value.new_response)
    && isObject(value.old_response) && value.old_response.answer_id === id
    && (value.page_context === null || isPageContext(value.page_context))
    && typeof value.context_available === 'boolean' && (value.usage === null || validUsage(value.usage))
}

function validImpact(value: unknown): value is Impact {
  if (!isObject(value) || !isObject(value.record)) return false
  const record = value.record
  return typeof record.answer_id === 'string' && !!record.answer_id && typeof record.question === 'string'
    && Array.isArray(record.history) && record.history.every(q => typeof q === 'string')
    && validTime(record.created_at) && validAnswer(record.response)
    && known(impactLabels, value.status) && known(priorityLabels, value.priority)
    && (value.page_context === null || isPageContext(value.page_context))
    && Array.isArray(value.reasons) && value.reasons.every(reason => known(reasonLabels, reason))
    && Array.isArray(value.current_matches) && value.current_matches.every(validSource)
    && Array.isArray(value.citation_changes) && value.citation_changes.every(change =>
      isObject(change) && typeof change.relative_path === 'string' && positiveInteger(change.old_version)
      && (change.current_version === null || positiveInteger(change.current_version))
      && (change.reason === 'citation_changed' || change.reason === 'document_removed')
      && typeof change.old_content === 'string')
    && (value.latest_revalidation === null || validReview(value.latest_revalidation))
}

function base(kbId: string) {
  return `${BASE_PATH}/${encodeURIComponent(kbId)}`
}
function answerPath(kbId: string, id: string) {
  return `${base(kbId)}/answers/${encodeURIComponent(id)}`
}

export async function getImpactSummary(kbId: string, signal: AbortSignal): Promise<ImpactSummary> {
  const data = await request(`${base(kbId)}/answer-impact/summary`, { signal, timeoutMs: 120_000 })
  if (!isObject(data) || !validTime(data.scanned_at) || typeof data.knowledge_revision !== 'string'
    || !(data.total === 0 || positiveInteger(data.total))) throw new ApiError(BAD_RESPONSE)
  const { counts, current_review_counts: reviews } = data
  if (!validUsage(counts) || !validUsage(reviews)
    || !Object.keys(priorityLabels).every(key => Object.hasOwn(counts, key))
    || !Object.keys(reviewLabels).every(key => Object.hasOwn(reviews, key))) throw new ApiError(BAD_RESPONSE)
  return data as ImpactSummary
}

export async function listImpacts(kbId: string, limit: number, offset: number, signal: AbortSignal): Promise<Impact[]> {
  const data = await request(`${base(kbId)}/answer-impact?limit=${limit}&offset=${offset}`, { signal })
  if (!Array.isArray(data) || !data.every(validImpact)) throw new ApiError(BAD_RESPONSE)
  return data
}

export async function listReplays(kbId: string, id: string, limit: number, offset: number, signal: AbortSignal): Promise<Replay[]> {
  const data = await request(`${answerPath(kbId, id)}/revalidations?limit=${limit}&offset=${offset}`, { signal })
  if (!Array.isArray(data) || !data.every(item => validReplay(item, id))) throw new ApiError(BAD_RESPONSE)
  return data
}

export async function revalidate(kbId: string, id: string): Promise<Replay> {
  const data = await request(`${answerPath(kbId, id)}/revalidate`, { method: 'POST', timeoutMs: 90_000 })
  if (!validReplay(data, id)) throw new ApiError(BAD_RESPONSE)
  return data
}

const headers = { 'Content-Type': 'application/json' }

export async function reviewReplay(kbId: string, id: string, reviewId: string, decision: Decision, comment: string) {
  const path = `${answerPath(kbId, id)}/revalidations/${encodeURIComponent(reviewId)}/review`
  const data = await request(path, { method: 'PUT', headers, body: JSON.stringify({ decision, comment: comment.trim() }) })
  if (!validReplay(data, id) || data.review_id !== reviewId || data.review_status !== decision)
    throw new ApiError(BAD_RESPONSE)
  return data
}

export async function revalidateBatch(kbId: string, ids: string[], reuse: boolean): Promise<Batch> {
  if (!ids.length || ids.length > 20 || ids.length !== new Set(ids).size)
    throw new ApiError('请勾选 1 至 20 条不同的历史回答。')
  const data = await request(`${base(kbId)}/answer-revalidations/batch`, {
    method: 'POST', headers, body: JSON.stringify({ answer_ids: ids, reuse_current: reuse }),
    // The API processes selected records sequentially.
    timeoutMs: 60_000 + ids.length * 45_000,
  })
  if (!isObject(data) || !validUsage(data.usage) || !Array.isArray(data.items)
    || data.items.length !== ids.length || !data.items.every((item, index) =>
      isObject(item) && item.answer_id === ids[index] && (item.status === 'failed'
        ? positiveInteger(item.error_code) && typeof item.error === 'string'
        : (item.status === 'generated' || item.status === 'reused') && validReplay(item.result, ids[index]))))
    throw new ApiError(BAD_RESPONSE)
  return data as Batch
}

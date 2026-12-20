import type { PageContext } from '../../page-context'

export const priorityLabels = {
  high: '高优先级', medium: '常规复核', none: '证据未变化', unknown: '历史数据不足',
}
export const impactLabels = {
  needs_review: '需核验', same_evidence: '证据未变化', unknown: '历史数据不足',
}
export const reasonLabels = {
  citation_changed: '原引用变化', document_removed: '引用文件已删除',
  retrieval_changed: '检索结果变化', new_evidence: '出现新证据', legacy_snapshot_missing: '缺少历史快照',
}
export const reviewLabels = {
  not_reviewed: '未核验', pending: '待审核', approved: '已通过', rejected: '已驳回', stale: '已过期',
}
export const answerLabels = {
  generated: '已生成', insufficient_evidence: '资料不足', needs_clarification: '需澄清问题',
}

export type Priority = keyof typeof priorityLabels
export type ReviewState = keyof typeof reviewLabels
export type Decision = 'approved' | 'rejected'
export type Usage = Record<string, number>
export type Source = {
  relative_path: string
  version_no: number
  start_line: number
  end_line: number
  heading: string
  content: string
}
type Answer = {
  answer: string
  answer_status: keyof typeof answerLabels
  model: string | null
  citations: (Source & { label: string })[]
}
type Review = {
  review_id: string
  review_status: Decision | 'pending'
  review_comment: string | null
  created_at: string
  reviewed_at: string | null
  is_current: boolean
}
export type Replay = Review & {
  old_response: Answer
  new_response: Answer
  page_context: PageContext | null
  context_available: boolean
  usage: Usage | null
}
export type Impact = {
  record: {
    answer_id: string
    question: string
    history: string[]
    response: Answer
    created_at: string
  }
  status: keyof typeof impactLabels
  priority: Priority
  reasons: (keyof typeof reasonLabels)[]
  citation_changes: {
    relative_path: string
    old_version: number
    current_version: number | null
    reason: 'citation_changed' | 'document_removed'
    old_content: string
  }[]
  page_context: PageContext | null
  current_matches: Source[]
  latest_revalidation: Review | null
}
export type ImpactSummary = {
  total: number
  counts: Record<Priority, number>
  current_review_counts: Record<ReviewState, number>
  scanned_at: string
  knowledge_revision: string
}
export type BatchItem = { answer_id: string } & (
  | { status: 'generated' | 'reused'; result: Replay }
  | { status: 'failed'; error_code: number; error: string }
)
export type Batch = { items: BatchItem[]; usage: Usage }

export function reviewState(review: Review | null): ReviewState {
  if (!review) return 'not_reviewed'
  return review.is_current ? review.review_status : 'stale'
}

export function canReview(review: Review) {
  return review.is_current && review.review_status === 'pending'
}

export function usageText(usage: Usage | null) {
  if (!usage) return ''
  const values = [
    ['total_tokens', '总计'], ['prompt_tokens', '输入'], ['completion_tokens', '输出'],
  ].filter(([key]) => usage[key] !== undefined)
  return values.map(([key, label]) => `${label} ${usage[key].toLocaleString('zh-CN')} Token`).join(' · ')
}

export function filterImpacts(items: Impact[], priority: string, state: string, byRisk: boolean) {
  const filtered = items.filter(item =>
    (!priority || priority === item.priority || priority === item.status)
    && (!state || state === reviewState(item.latest_revalidation)))
  if (byRisk) {
    const rank = { high: 0, medium: 1, unknown: 2, none: 3 }
    filtered.sort((a, b) => rank[a.priority] - rank[b.priority])
  }
  return filtered
}

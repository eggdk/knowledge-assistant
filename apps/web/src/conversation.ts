import type { FeedbackState } from './answer-feedback'
import type { Feedback } from './feedback-api'
import { isPageContext } from './page-context'
import type { PageContext } from './page-context'

export type Source = {
  label?: string
  relative_path: string
  start_line: number
  end_line: number
  content: string
}

export type Reply = {
  question: string
  answer: string
  status: 'generated' | 'not_generated' | 'insufficient_evidence' | 'needs_clarification'
  pageContext?: PageContext
  sources: Source[]
  answerId?: string
  feedback?: FeedbackState
}

type StoredReply = Omit<Reply, 'feedback'> & { feedback?: Feedback }

function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object'
}

function isStoredSource(value: unknown): value is Source {
  return isObject(value) &&
    typeof value.relative_path === 'string' &&
    typeof value.start_line === 'number' &&
    typeof value.end_line === 'number' &&
    typeof value.content === 'string' &&
    (value.label === undefined || typeof value.label === 'string')
}

function isStoredFeedback(value: unknown): value is Feedback {
  return isObject(value) &&
    (value.rating === 'helpful' || value.rating === 'unhelpful') &&
    typeof value.comment === 'string'
}

function isStoredReply(value: unknown): value is StoredReply {
  return isObject(value) &&
    typeof value.question === 'string' &&
    typeof value.answer === 'string' &&
    (value.status === 'generated' || value.status === 'not_generated' || value.status === 'insufficient_evidence' || value.status === 'needs_clarification') &&
    (value.pageContext === undefined || isPageContext(value.pageContext)) &&
    Array.isArray(value.sources) && value.sources.every(isStoredSource) &&
    (value.answerId === undefined || typeof value.answerId === 'string') &&
    (value.feedback === undefined || isStoredFeedback(value.feedback))
}

export function loadConversation(key: string | null): Reply[] {
  if (!key) return []
  try {
    const saved = window.sessionStorage.getItem(key)
    const data: unknown = saved === null ? [] : JSON.parse(saved)
    if (!Array.isArray(data)) return []
    return data.filter(isStoredReply).map(({ feedback, ...reply }) =>
      feedback ? { ...reply, feedback: { saved: feedback } } : reply,
    )
  } catch {
    return []
  }
}

export function saveConversation(key: string | null, replies: Reply[]): boolean {
  if (!key) return true
  try {
    if (replies.length === 0) {
      window.sessionStorage.removeItem(key)
    } else {
      const data = replies.map(({ feedback, ...reply }): StoredReply => ({
        ...reply,
        feedback: feedback?.saved,
      }))
      window.sessionStorage.setItem(key, JSON.stringify(data))
    }
    return true
  } catch {
    return false
  }
}

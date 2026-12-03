export type FeedbackRating = 'helpful' | 'unhelpful'

export type Feedback = {
  rating: FeedbackRating
  comment: string
}

export async function putAnswerFeedback(kbId: string, answerId: string, { rating, comment }: Feedback): Promise<void> {
  const path = `/api/knowledge-bases/${encodeURIComponent(kbId)}/answers/${encodeURIComponent(answerId)}/feedback`
  const response = await fetch(path, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(comment ? { rating, comment } : { rating }),
    signal: AbortSignal.timeout(15000),
  })
  if (response.status === 204) return
  if (response.status === 404) throw new Error('找不到这条回答，无法保存反馈。')
  throw new Error('反馈保存失败，请重试。')
}

import { useEffect, useId, useRef, useState } from 'react'
import type { Feedback, FeedbackRating } from './feedback-api'

export type FeedbackState = {
  saved?: Feedback
  pending?: boolean
  error?: string
}

const ratings = [
  { value: 'helpful', label: '有用' },
  { value: 'unhelpful', label: '无用' },
] as const

export function AnswerFeedback({ state, onSubmit }: {
  state?: FeedbackState
  onSubmit: (feedback: Feedback) => Promise<boolean>
}) {
  const [draft, setDraft] = useState<{ rating: FeedbackRating | null; comment: string } | null>(null)
  const commentId = useId()
  const choices = useRef<HTMLDivElement>(null)
  const commentInput = useRef<HTMLTextAreaElement>(null)
  const restoreChoiceFocus = useRef(false)
  const pending = state?.pending ?? false
  const saved = state?.saved
  const active = draft?.rating ?? saved?.rating
  const editing = draft !== null

  useEffect(() => {
    const input = commentInput.current
    if (!editing || !input) return
    input.focus({ preventScroll: true })
    input.form?.scrollIntoView({ block: 'nearest' })
  }, [editing])

  useEffect(() => {
    if (editing || pending || !restoreChoiceFocus.current) return
    restoreChoiceFocus.current = false
    const selected = choices.current?.querySelector<HTMLButtonElement>('button[aria-pressed="true"]')
    const button = selected ?? choices.current?.querySelector('button')
    button?.focus()
  }, [editing, pending])

  async function chooseRating(rating: FeedbackRating, button: HTMLButtonElement) {
    if (draft) {
      setDraft({ ...draft, rating })
      return
    }
    await onSubmit({ rating, comment: saved?.comment ?? '' })
    requestAnimationFrame(() => {
      if (document.activeElement === document.body) button.focus()
    })
  }

  function closeEditor() {
    restoreChoiceFocus.current = true
    setDraft(null)
  }

  return (
    <div className="answer-feedback">
      <div className="feedback-actions" role="group" aria-label="评价这条回答" aria-busy={pending} ref={choices}>
        {ratings.map(({ value, label }) => (
          <button
            key={value}
            type="button"
            aria-pressed={active === value}
            disabled={pending}
            onClick={(event) => { void chooseRating(value, event.currentTarget) }}
          >{label}</button>
        ))}
        {!editing && <button
          type="button"
          disabled={pending}
          onClick={() => setDraft({ rating: saved?.rating ?? null, comment: saved?.comment ?? '' })}
        >{saved?.comment ? '编辑备注' : '添加备注'}</button>}
        {saved && <span role={pending ? undefined : 'status'}>已反馈：{saved.rating === 'helpful' ? '有用' : '无用'}</span>}
      </div>
      {draft && (
        <form onSubmit={async (event) => {
          event.preventDefault()
          if (draft.rating && await onSubmit({ rating: draft.rating, comment: draft.comment.trim() })) {
            closeEditor()
          }
        }}>
          <label htmlFor={commentId}>反馈备注（选填）</label>
          <textarea
            ref={commentInput}
            id={commentId}
            rows={2}
            maxLength={2000}
            disabled={pending}
            value={draft.comment}
            onChange={(event) => setDraft({ ...draft, comment: event.target.value })}
          />
          <div className="feedback-actions">
            <button type="submit" disabled={pending || !draft.rating}>{pending ? '正在提交…' : '提交反馈'}</button>
            <button type="button" disabled={pending} onClick={closeEditor}>取消</button>
          </div>
        </form>
      )}
      {pending && <p className="response-notice" role="status">正在提交反馈…</p>}
      {state?.error && <p className="response-error" role="alert">{state.error}</p>}
    </div>
  )
}

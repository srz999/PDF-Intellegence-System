import { useEffect, useRef, useState } from 'react'
import { Send, Loader2, MessagesSquare } from 'lucide-react'
import type { CommentItem } from '../types'
import * as commentsApi from '../api/comments'

interface Props {
  pdfId: string
  shareToken?: string | null
  isGuest: boolean
  guestName?: string | null
  onGuestNameChange?: (name: string) => void
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function initials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join('')
}

export default function CommentsPanel({ pdfId, shareToken, isGuest, guestName, onGuestNameChange }: Props) {
  const [comments, setComments] = useState<CommentItem[]>([])
  const [content, setContent] = useState('')
  const [nameInput, setNameInput] = useState(guestName || '')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    commentsApi
      .listComments(pdfId, shareToken)
      .then((data) => !cancelled && setComments(data))
      .catch(() => !cancelled && setError('Could not load comments.'))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [pdfId, shareToken])

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    if (!content.trim()) return
    if (isGuest && !nameInput.trim()) {
      setError('Please enter your name so others know who commented.')
      return
    }
    setSubmitting(true)
    try {
      const created = await commentsApi.createComment(pdfId, content.trim(), {
        shareToken,
        guestName: isGuest ? nameInput.trim() : undefined,
      })
      setComments((prev) => [...prev, created])
      setContent('')
      if (isGuest && onGuestNameChange) onGuestNameChange(nameInput.trim())
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 50)
    } catch {
      setError('Could not post your comment. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex h-full flex-col bg-zinc-50/50">
      <div className="flex-1 overflow-y-auto px-4 py-3">
        {loading && (
          <p className="flex items-center gap-1.5 text-sm text-zinc-400">
            <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={2} />
            Loading comments...
          </p>
        )}
        {!loading && comments.length === 0 && (
          <div className="flex flex-col items-center gap-2 py-6 text-center">
            <MessagesSquare className="h-5 w-5 text-zinc-300" strokeWidth={2} />
            <p className="text-sm text-zinc-400">No comments yet. Start the discussion below.</p>
          </div>
        )}
        <ul className="space-y-3">
          {comments.map((c) => (
            <li key={c.id} className="flex gap-2">
              <div className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-zinc-900 text-xs font-semibold text-white">
                {initials(c.author_name)}
              </div>
              <div className="min-w-0 flex-1 rounded-2xl bg-white px-3 py-2 shadow-sm ring-1 ring-zinc-200">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="truncate text-sm font-medium text-zinc-800">
                    {c.author_name}
                    {c.is_guest && <span className="ml-1 text-xs font-normal text-zinc-400">(guest)</span>}
                  </span>
                  <span className="flex-none text-[11px] text-zinc-400">{formatDate(c.created_at)}</span>
                </div>
                <p className="mt-0.5 whitespace-pre-wrap break-words text-sm text-zinc-700">{c.content}</p>
              </div>
            </li>
          ))}
        </ul>
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSubmit} className="flex-none border-t border-zinc-200 bg-white p-3">
        {isGuest && (
          <input
            value={nameInput}
            onChange={(e) => setNameInput(e.target.value)}
            placeholder="Your name"
            className="mb-2 w-full rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-900 outline-none transition focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10"
          />
        )}
        {error && <p className="mb-2 text-xs text-red-600">{error}</p>}
        <div className="flex gap-2">
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Add a comment..."
            rows={2}
            className="flex-1 resize-none rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-900 outline-none transition focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10"
          />
          <button
            type="submit"
            disabled={submitting || !content.trim()}
            className="flex flex-none items-center justify-center self-end rounded-lg bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-zinc-800 active:bg-zinc-950 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send className="h-4 w-4" strokeWidth={2} />
          </button>
        </div>
      </form>
    </div>
  )
}

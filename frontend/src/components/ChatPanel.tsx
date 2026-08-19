import { useEffect, useRef, useState } from 'react'
import { Send, Sparkles, Loader2 } from 'lucide-react'
import type { ChatMessageItem } from '../types'
import * as chatApi from '../api/chat'

interface Props {
  pdfId: string
  shareToken?: string | null
  guestId?: string
}

export default function ChatPanel({ pdfId, shareToken, guestId }: Props) {
  const [messages, setMessages] = useState<ChatMessageItem[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    chatApi
      .getChatHistory(pdfId, { shareToken, guestId })
      .then((data) => !cancelled && setMessages(data))
      .catch(() => {})
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [pdfId, shareToken, guestId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const question = input.trim()
    if (!question) return
    setError(null)
    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: question, created_at: new Date().toISOString() }])
    setSending(true)
    try {
      const res = await chatApi.sendChatMessage(pdfId, question, { shareToken, guestId })
      setMessages(res.history)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Something went wrong answering that. Please try again.')
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="flex h-full flex-col bg-zinc-50/50">
      <div className="flex-1 overflow-y-auto px-4 py-3">
        {loading && (
          <p className="flex items-center gap-1.5 text-sm text-zinc-400">
            <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={2} />
            Loading conversation...
          </p>
        )}
        {!loading && messages.length === 0 && (
          <div className="flex items-start gap-2 rounded-lg bg-zinc-900 p-3 text-sm text-zinc-100">
            <Sparkles className="mt-0.5 h-4 w-4 flex-none text-zinc-400" strokeWidth={2} />
            <span>Ask anything about this document — e.g. "What are the key dates?" or "Summarize section 2".</span>
          </div>
        )}
        <ul className="space-y-3">
          {messages.map((m, i) => (
            <li key={i} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
              <div
                className={
                  'max-w-[85%] whitespace-pre-wrap rounded-2xl px-3.5 py-2 text-sm shadow-sm ' +
                  (m.role === 'user' ? 'bg-zinc-900 text-white' : 'bg-white text-zinc-800 ring-1 ring-zinc-200')
                }
              >
                {m.content}
              </div>
            </li>
          ))}
          {sending && (
            <li className="flex justify-start">
              <div className="flex items-center gap-1.5 rounded-2xl bg-white px-3.5 py-2 text-sm text-zinc-400 shadow-sm ring-1 ring-zinc-200">
                <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={2} />
                Thinking...
              </div>
            </li>
          )}
        </ul>
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSubmit} className="flex-none border-t border-zinc-200 bg-white p-3">
        {error && <p className="mb-2 text-xs text-red-600">{error}</p>}
        <div className="flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about this PDF..."
            className="flex-1 rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-900 outline-none transition focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="flex flex-none items-center justify-center rounded-lg bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-zinc-800 active:bg-zinc-950 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send className="h-4 w-4" strokeWidth={2} />
          </button>
        </div>
      </form>
    </div>
  )
}

import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Share2, Sparkles, AlertCircle, FileWarning, MessageSquare, MessagesSquare } from 'lucide-react'
import type { PDFItem } from '../types'
import PdfCanvas from './PdfCanvas'
import CommentsPanel from './CommentsPanel'
import ChatPanel from './ChatPanel'
import ShareDialog from './ShareDialog'
import { pdfFileUrl, getSummaryStatus } from '../api/pdfs'
import { getGuestId, getGuestName, setGuestName, getToken } from '../api/client'

interface Props {
  pdf: PDFItem
  isGuest: boolean
  shareToken?: string | null
  onPdfUpdate?: (pdf: PDFItem) => void
  showBackLink?: boolean
}

export default function PdfWorkspace({ pdf, isGuest, shareToken, onPdfUpdate, showBackLink }: Props) {
  const [tab, setTab] = useState<'comments' | 'chat'>('chat')
  const [shareOpen, setShareOpen] = useState(false)
  const [guestName, setGuestNameState] = useState(getGuestName() || '')
  const guestId = getGuestId()

  // Poll for the AI summary while it's still generating in the background.
  useEffect(() => {
    if (pdf.summary_status !== 'pending') return
    const interval = setInterval(async () => {
      try {
        const updated = await getSummaryStatus(pdf.id, shareToken)
        if (updated.summary_status !== 'pending') {
          onPdfUpdate?.(updated)
          clearInterval(interval)
        }
      } catch {
        clearInterval(interval)
      }
    }, 3000)
    return () => clearInterval(interval)
  }, [pdf.id, pdf.summary_status, shareToken, onPdfUpdate])

  const authHeaders: Record<string, string> = useMemo(() => {
    const headers: Record<string, string> = {}
    if (shareToken) {
      headers['X-Share-Token'] = shareToken
    } else {
      const token = getToken()
      if (token) headers['Authorization'] = `Bearer ${token}`
    }
    return headers
  }, [shareToken])

  return (
    <div className="flex h-screen flex-col bg-white">
      <header className="flex flex-none items-center justify-between gap-4 border-b border-zinc-800 bg-zinc-900 px-4 py-3 sm:px-6">
        <div className="min-w-0">
          {showBackLink && (
            <Link
              to="/"
              className="mb-0.5 inline-flex items-center gap-1 text-xs font-medium text-zinc-400 hover:text-white"
            >
              <ArrowLeft className="h-3 w-3" strokeWidth={2} />
              Back to dashboard
            </Link>
          )}
          <h1 className="truncate text-lg font-semibold text-white">{pdf.filename}</h1>
        </div>
        {!isGuest && (
          <button
            onClick={() => setShareOpen(true)}
            className="flex flex-none items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-white/20"
          >
            <Share2 className="h-3.5 w-3.5" strokeWidth={2} />
            Share
          </button>
        )}
      </header>

      <div className="flex-none border-b border-zinc-800 bg-zinc-900 px-4 py-3 sm:px-6">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-zinc-400">
          <Sparkles className="h-3.5 w-3.5" strokeWidth={2} />
          AI Summary
        </p>
        {pdf.summary_status === 'completed' && pdf.summary && (
          <p className="mt-1.5 text-sm text-zinc-100">{pdf.summary}</p>
        )}
        {pdf.summary_status === 'pending' && (
          <p className="mt-1.5 flex items-center gap-2 text-sm text-zinc-400">
            <span className="h-2 w-2 animate-pulse rounded-full bg-zinc-400" />
            Generating summary...
          </p>
        )}
        {pdf.summary_status === 'failed' && (
          <p className="mt-1.5 flex items-center gap-1.5 text-sm text-red-400">
            <AlertCircle className="h-3.5 w-3.5 flex-none" strokeWidth={2} />
            We couldn't generate a summary for this document (check the server's OpenAI configuration).
          </p>
        )}
        {pdf.summary_status === 'no_text' && (
          <p className="mt-1.5 flex items-start gap-1.5 text-sm text-amber-400">
            <FileWarning className="mt-0.5 h-3.5 w-3.5 flex-none" strokeWidth={2} />
            No extractable text was found in this PDF — it's likely a scanned document or image-only
            file. Summary and chat aren't available for it.
          </p>
        )}
      </div>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <div className="min-h-0 flex-1">
          <PdfCanvas fileUrl={pdfFileUrl(pdf.id)} authHeaders={authHeaders} />
        </div>

        <aside className="flex min-h-0 flex-none flex-col border-t border-zinc-200 md:h-full md:w-[380px] md:border-l md:border-t-0">
          <div className="flex flex-none border-b border-zinc-200">
            <button
              onClick={() => setTab('chat')}
              className={
                'flex flex-1 items-center justify-center gap-1.5 px-4 py-2.5 text-sm font-medium transition ' +
                (tab === 'chat'
                  ? 'border-b-2 border-zinc-900 text-zinc-900'
                  : 'border-b-2 border-transparent text-zinc-500 hover:text-zinc-800')
              }
            >
              <MessageSquare className="h-3.5 w-3.5" strokeWidth={2} />
              AI Chat
            </button>
            <button
              onClick={() => setTab('comments')}
              className={
                'flex flex-1 items-center justify-center gap-1.5 px-4 py-2.5 text-sm font-medium transition ' +
                (tab === 'comments'
                  ? 'border-b-2 border-zinc-900 text-zinc-900'
                  : 'border-b-2 border-transparent text-zinc-500 hover:text-zinc-800')
              }
            >
              <MessagesSquare className="h-3.5 w-3.5" strokeWidth={2} />
              Comments
            </button>
          </div>
          <div className="min-h-0 flex-1">
            {tab === 'chat' ? (
              <ChatPanel pdfId={pdf.id} shareToken={shareToken} guestId={isGuest ? guestId : undefined} />
            ) : (
              <CommentsPanel
                pdfId={pdf.id}
                shareToken={shareToken}
                isGuest={isGuest}
                guestName={guestName}
                onGuestNameChange={(name) => {
                  setGuestName(name)
                  setGuestNameState(name)
                }}
              />
            )}
          </div>
        </aside>
      </div>

      {shareOpen && <ShareDialog pdf={pdf} onClose={() => setShareOpen(false)} onPdfUpdate={onPdfUpdate} />}
    </div>
  )
}

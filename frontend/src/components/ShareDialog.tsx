import { useState } from 'react'
import { Share2, Copy, Check, X, Link2 } from 'lucide-react'
import type { PDFItem } from '../types'
import { createShareLink } from '../api/pdfs'

interface Props {
  pdf: PDFItem
  onClose: () => void
  onPdfUpdate?: (pdf: PDFItem) => void
}

export default function ShareDialog({ pdf, onClose, onPdfUpdate }: Props) {
  const [shareUrl, setShareUrl] = useState<string | null>(pdf.share_url)
  const [loading, setLoading] = useState(false)
  const [copied, setCopied] = useState(false)

  async function handleGenerate() {
    setLoading(true)
    try {
      const res = await createShareLink(pdf.id)
      setShareUrl(res.share_url)
      onPdfUpdate?.({ ...pdf, share_token: res.share_token, share_url: res.share_url })
    } finally {
      setLoading(false)
    }
  }

  async function handleCopy() {
    if (!shareUrl) return
    await navigator.clipboard.writeText(shareUrl)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/50 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl bg-white p-5 shadow-xl ring-1 ring-zinc-200"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 flex-none items-center justify-center rounded-xl bg-zinc-900">
            <Share2 className="h-4.5 w-4.5 text-white" strokeWidth={2} />
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold text-zinc-900">Share this PDF</h2>
            <p className="mt-0.5 text-sm text-zinc-500">
              Anyone with this link can view the PDF and add comments — no account required.
            </p>
          </div>
        </div>

        {shareUrl ? (
          <div className="mt-4 flex gap-2">
            <div className="flex flex-1 items-center gap-2 truncate rounded-lg border border-zinc-300 bg-zinc-50 px-3 py-2 text-sm text-zinc-700">
              <Link2 className="h-3.5 w-3.5 flex-none text-zinc-400" strokeWidth={2} />
              <span className="truncate">{shareUrl}</span>
            </div>
            <button
              onClick={handleCopy}
              className="flex flex-none items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 text-sm font-medium text-white transition hover:bg-zinc-800 active:bg-zinc-950"
            >
              {copied ? <Check className="h-4 w-4" strokeWidth={2} /> : <Copy className="h-4 w-4" strokeWidth={2} />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
        ) : (
          <button
            onClick={handleGenerate}
            disabled={loading}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-zinc-900 px-3 py-2 text-sm font-medium text-white transition hover:bg-zinc-800 active:bg-zinc-950 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Link2 className="h-4 w-4" strokeWidth={2} />
            {loading ? 'Generating...' : 'Generate share link'}
          </button>
        )}

        <button
          onClick={onClose}
          className="mt-4 flex items-center gap-1.5 text-sm text-zinc-500 hover:text-zinc-900"
        >
          <X className="h-3.5 w-3.5" strokeWidth={2} />
          Close
        </button>
      </div>
    </div>
  )
}

import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FileText,
  Search,
  Upload,
  LogOut,
  Trash2,
  ArrowRight,
  Loader2,
  AlertCircle,
  FileWarning,
  Inbox,
} from 'lucide-react'
import type { PDFItem } from '../types'
import * as pdfsApi from '../api/pdfs'
import { useAuth } from '../context/AuthContext'

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

export default function DashboardPage() {
  const { user, logout } = useAuth()
  const [pdfs, setPdfs] = useState<PDFItem[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const load = useCallback(async (q?: string) => {
    setLoading(true)
    try {
      const res = await pdfsApi.listPdfs(q)
      setPdfs(res.items)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    const t = setTimeout(() => load(search || undefined), 300)
    return () => clearTimeout(t)
  }, [search, load])

  // Poll while any visible PDF's summary is still pending.
  useEffect(() => {
    if (!pdfs.some((p) => p.summary_status === 'pending')) return
    const interval = setInterval(() => load(search || undefined), 4000)
    return () => clearInterval(interval)
  }, [pdfs, search, load])

  async function handleFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setError(null)
    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      setError('Only PDF files can be uploaded.')
      return
    }
    setUploading(true)
    setUploadProgress(0)
    try {
      const created = await pdfsApi.uploadPdf(file, setUploadProgress)
      setPdfs((prev) => [created, ...prev])
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Upload failed. Please try again.')
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  async function handleDelete(id: string) {
    if (!confirm('Delete this PDF? This cannot be undone.')) return
    await pdfsApi.deletePdf(id)
    setPdfs((prev) => prev.filter((p) => p.id !== id))
  }

  return (
    <div className="min-h-screen bg-zinc-50">
      <header className="border-b border-zinc-800 bg-zinc-900">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10">
              <FileText className="h-4.5 w-4.5 text-white" strokeWidth={2} />
            </div>
            <h1 className="text-base font-semibold tracking-tight text-white">PDF Intelligence</h1>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-zinc-400 sm:inline">{user?.name}</span>
            <button
              onClick={logout}
              className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-zinc-300 transition hover:bg-white/10 hover:text-white"
            >
              <LogOut className="h-3.5 w-3.5" strokeWidth={2} />
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" strokeWidth={2} />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search your PDFs by filename..."
              className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm text-zinc-900 outline-none transition focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10"
            />
          </div>
          <div>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf,.pdf"
              className="hidden"
              onChange={handleFileSelected}
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-zinc-800 active:bg-zinc-950 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
            >
              {uploading ? (
                <Loader2 className="h-4 w-4 animate-spin" strokeWidth={2} />
              ) : (
                <Upload className="h-4 w-4" strokeWidth={2} />
              )}
              {uploading ? `Uploading... ${uploadProgress}%` : 'Upload PDF'}
            </button>
          </div>
        </div>

        {error && (
          <p className="mt-3 flex items-center gap-1.5 text-sm text-red-600">
            <AlertCircle className="h-4 w-4 flex-none" strokeWidth={2} />
            {error}
          </p>
        )}

        {loading ? (
          <div className="mt-16 flex flex-col items-center gap-2 text-zinc-400">
            <Loader2 className="h-5 w-5 animate-spin" strokeWidth={2} />
            <p className="text-sm">Loading your PDFs...</p>
          </div>
        ) : pdfs.length === 0 ? (
          <div className="mt-12 flex flex-col items-center gap-3 rounded-2xl border border-dashed border-zinc-300 bg-white/50 p-12 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-zinc-100">
              <Inbox className="h-5 w-5 text-zinc-400" strokeWidth={2} />
            </div>
            <p className="max-w-sm text-sm text-zinc-500">
              You haven't uploaded any PDFs yet. Upload one to get an AI summary and start chatting with it.
            </p>
          </div>
        ) : (
          <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {pdfs.map((pdf) => (
              <div
                key={pdf.id}
                className="group flex flex-col rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <Link to={`/pdfs/${pdf.id}`} className="flex-1">
                  <div className="flex items-start gap-2.5">
                    <div className="mt-0.5 flex h-8 w-8 flex-none items-center justify-center rounded-lg bg-zinc-100 transition group-hover:bg-zinc-900">
                      <FileText className="h-4 w-4 text-zinc-500 transition group-hover:text-white" strokeWidth={2} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <h3 className="truncate font-medium text-zinc-900">{pdf.filename}</h3>
                      <p className="mt-0.5 text-xs text-zinc-400">Uploaded {formatDate(pdf.uploaded_at)}</p>
                    </div>
                  </div>
                  <div className="mt-3">
                    {pdf.summary_status === 'completed' && pdf.summary && (
                      <p className="line-clamp-4 text-sm text-zinc-600">{pdf.summary}</p>
                    )}
                    {pdf.summary_status === 'pending' && (
                      <p className="flex items-center gap-1.5 text-sm text-zinc-400">
                        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-zinc-400" />
                        Summarizing...
                      </p>
                    )}
                    {pdf.summary_status === 'failed' && (
                      <p className="flex items-center gap-1.5 text-sm text-red-500">
                        <AlertCircle className="h-3.5 w-3.5 flex-none" strokeWidth={2} />
                        Summary unavailable
                      </p>
                    )}
                    {pdf.summary_status === 'no_text' && (
                      <p className="flex items-center gap-1.5 text-sm text-amber-600">
                        <FileWarning className="h-3.5 w-3.5 flex-none" strokeWidth={2} />
                        No extractable text (scanned/image PDF)
                      </p>
                    )}
                  </div>
                </Link>
                <div className="mt-3 flex items-center justify-between border-t border-zinc-100 pt-3">
                  <Link
                    to={`/pdfs/${pdf.id}`}
                    className="flex items-center gap-1 text-sm font-medium text-zinc-900 hover:underline"
                  >
                    Open
                    <ArrowRight className="h-3.5 w-3.5" strokeWidth={2} />
                  </Link>
                  <button
                    onClick={() => handleDelete(pdf.id)}
                    className="flex items-center gap-1 rounded-md p-1.5 text-zinc-400 transition hover:bg-red-50 hover:text-red-600"
                    title="Delete"
                  >
                    <Trash2 className="h-3.5 w-3.5" strokeWidth={2} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  )
}

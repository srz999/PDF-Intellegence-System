import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { AlertTriangle, Loader2 } from 'lucide-react'
import type { PDFItem } from '../types'
import * as pdfsApi from '../api/pdfs'
import PdfWorkspace from '../components/PdfWorkspace'

export default function PdfOwnerPage() {
  const { id } = useParams<{ id: string }>()
  const [pdf, setPdf] = useState<PDFItem | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    pdfsApi
      .getPdf(id)
      .then(setPdf)
      .catch(() => setError('This PDF was not found, or you do not have access to it.'))
  }, [id])

  if (error) {
    return (
      <div className="flex h-screen flex-col items-center justify-center gap-2 bg-zinc-50 text-sm text-red-600">
        <AlertTriangle className="h-5 w-5" strokeWidth={2} />
        {error}
      </div>
    )
  }

  if (!pdf) {
    return (
      <div className="flex h-screen flex-col items-center justify-center gap-2 bg-zinc-50 text-sm text-zinc-400">
        <Loader2 className="h-5 w-5 animate-spin" strokeWidth={2} />
        Loading...
      </div>
    )
  }

  return <PdfWorkspace pdf={pdf} isGuest={false} onPdfUpdate={setPdf} showBackLink />
}

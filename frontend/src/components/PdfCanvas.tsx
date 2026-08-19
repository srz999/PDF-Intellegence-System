import { useMemo, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import { Loader2, AlertTriangle } from 'lucide-react'
import workerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import 'react-pdf/dist/Page/TextLayer.css'

pdfjs.GlobalWorkerOptions.workerSrc = workerSrc

interface Props {
  fileUrl: string
  authHeaders: Record<string, string>
}

export default function PdfCanvas({ fileUrl, authHeaders }: Props) {
  const [numPages, setNumPages] = useState<number>(0)
  const [width, setWidth] = useState<number>(700)
  const [error, setError] = useState<string | null>(null)

  // react-pdf reloads the document whenever the `file`/`options` object
  // identity changes, so these must stay referentially stable across
  // re-renders as long as their actual contents haven't changed.
  const headersKey = JSON.stringify(authHeaders)
  const file = useMemo(() => ({ url: fileUrl }), [fileUrl])
  const options = useMemo(() => ({ httpHeaders: authHeaders }), [headersKey]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="flex h-full flex-col items-center overflow-y-auto bg-zinc-200 p-4">
      <div
        ref={(el) => {
          if (el) setWidth(Math.min(el.clientWidth, 850))
        }}
        className="w-full max-w-[850px]"
      >
        {error && (
          <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            <AlertTriangle className="mt-0.5 h-4 w-4 flex-none" strokeWidth={2} />
            <span>Couldn't load this PDF: {error}</span>
          </div>
        )}
        <Document
          file={file}
          options={options}
          onLoadSuccess={({ numPages }) => setNumPages(numPages)}
          onLoadError={(err) => setError(err.message)}
          loading={
            <div className="flex items-center justify-center gap-2 p-8 text-sm text-zinc-500">
              <Loader2 className="h-4 w-4 animate-spin" strokeWidth={2} />
              Loading PDF...
            </div>
          }
          className="flex flex-col items-center gap-4"
        >
          {Array.from({ length: numPages }, (_, i) => (
            <Page
              key={i}
              pageNumber={i + 1}
              width={width}
              className="mb-4 shadow-lg"
              renderAnnotationLayer
              renderTextLayer
            />
          ))}
        </Document>
      </div>
    </div>
  )
}

import { apiClient, API_BASE_URL } from './client'
import type { PDFItem } from '../types'

export async function listPdfs(search?: string): Promise<{ items: PDFItem[]; total: number }> {
  const { data } = await apiClient.get('/api/pdfs', { params: search ? { search } : {} })
  return data
}

export async function uploadPdf(file: File, onProgress?: (pct: number) => void): Promise<PDFItem> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await apiClient.post<PDFItem>('/api/pdfs/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (evt) => {
      if (onProgress && evt.total) onProgress(Math.round((evt.loaded / evt.total) * 100))
    },
  })
  return data
}

export async function getPdf(pdfId: string, shareToken?: string | null): Promise<PDFItem> {
  const { data } = await apiClient.get<PDFItem>(`/api/pdfs/${pdfId}`, {
    headers: shareToken ? { 'X-Share-Token': shareToken } : {},
  })
  return data
}

export async function getSummaryStatus(pdfId: string, shareToken?: string | null): Promise<PDFItem> {
  const { data } = await apiClient.get<PDFItem>(`/api/pdfs/${pdfId}/summary-status`, {
    headers: shareToken ? { 'X-Share-Token': shareToken } : {},
  })
  return data
}

export async function resolveSharedPdf(token: string): Promise<PDFItem> {
  const { data } = await apiClient.get<PDFItem>(`/api/shared/${token}`)
  return data
}

export async function createShareLink(pdfId: string): Promise<{ share_token: string; share_url: string }> {
  const { data } = await apiClient.post(`/api/pdfs/${pdfId}/share`)
  return data
}

export async function revokeShareLink(pdfId: string): Promise<void> {
  await apiClient.delete(`/api/pdfs/${pdfId}/share`)
}

export async function deletePdf(pdfId: string): Promise<void> {
  await apiClient.delete(`/api/pdfs/${pdfId}`)
}

export function pdfFileUrl(pdfId: string): string {
  return `${API_BASE_URL}/api/pdfs/${pdfId}/file`
}

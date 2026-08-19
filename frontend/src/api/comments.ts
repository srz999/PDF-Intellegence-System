import { apiClient } from './client'
import type { CommentItem } from '../types'

export async function listComments(pdfId: string, shareToken?: string | null): Promise<CommentItem[]> {
  const { data } = await apiClient.get<CommentItem[]>(`/api/pdfs/${pdfId}/comments`, {
    headers: shareToken ? { 'X-Share-Token': shareToken } : {},
  })
  return data
}

export async function createComment(
  pdfId: string,
  content: string,
  opts: { shareToken?: string | null; guestName?: string } = {}
): Promise<CommentItem> {
  const { data } = await apiClient.post<CommentItem>(
    `/api/pdfs/${pdfId}/comments`,
    { content, guest_name: opts.guestName },
    { headers: opts.shareToken ? { 'X-Share-Token': opts.shareToken } : {} }
  )
  return data
}

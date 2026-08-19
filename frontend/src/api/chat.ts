import { apiClient } from './client'
import type { ChatMessageItem } from '../types'

export async function getChatHistory(
  pdfId: string,
  opts: { shareToken?: string | null; guestId?: string }
): Promise<ChatMessageItem[]> {
  const { data } = await apiClient.get<ChatMessageItem[]>(`/api/pdfs/${pdfId}/chat`, {
    headers: opts.shareToken ? { 'X-Share-Token': opts.shareToken } : {},
    params: opts.guestId ? { guest_id: opts.guestId } : {},
  })
  return data
}

export async function sendChatMessage(
  pdfId: string,
  message: string,
  opts: { shareToken?: string | null; guestId?: string }
): Promise<{ reply: string; history: ChatMessageItem[] }> {
  const { data } = await apiClient.post(
    `/api/pdfs/${pdfId}/chat`,
    { message, guest_id: opts.guestId },
    { headers: opts.shareToken ? { 'X-Share-Token': opts.shareToken } : {} }
  )
  return data
}

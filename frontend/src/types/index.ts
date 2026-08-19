export interface User {
  id: string
  name: string
  email: string
}

export interface PDFItem {
  id: string
  filename: string
  uploaded_at: string
  summary: string | null
  summary_status: 'pending' | 'completed' | 'failed' | 'no_text'
  share_token: string | null
  share_url: string | null
  is_owner: boolean
}

export interface CommentItem {
  id: string
  author_name: string
  is_guest: boolean
  content: string
  created_at: string
}

export interface ChatMessageItem {
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

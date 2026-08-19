import { useState } from 'react'
import { Link } from 'react-router-dom'
import { KeyRound, CheckCircle2, ArrowLeft } from 'lucide-react'
import { forgotPassword } from '../api/auth'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await forgotPassword(email)
      // Same message whether or not the email has an account — the backend
      // is intentionally vague here so this page can't be used to check
      // who has signed up.
      setMessage(res.message)
    } catch {
      // Even on an unexpected error, don't reveal anything account-specific.
      setMessage('If an account with that email exists, we\'ve sent a link to reset the password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 shadow-sm">
            <KeyRound className="h-5 w-5 text-white" strokeWidth={2} />
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-900">Reset your password</h1>
          <p className="text-center text-sm text-zinc-500">
            Enter your account email and we'll send you a link to reset your password.
          </p>
        </div>

        <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          {message ? (
            <div className="flex items-start gap-2.5 rounded-lg bg-emerald-50 px-3 py-3 text-sm text-emerald-800 ring-1 ring-inset ring-emerald-200">
              <CheckCircle2 className="mt-0.5 h-4 w-4 flex-none" strokeWidth={2} />
              <span>{message}</span>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-sm font-medium text-zinc-700">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm text-zinc-900 outline-none transition focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-lg bg-zinc-900 px-3 py-2.5 text-sm font-medium text-white transition hover:bg-zinc-800 active:bg-zinc-950 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {loading ? 'Sending...' : 'Send reset link'}
              </button>
            </form>
          )}
        </div>

        <p className="mt-5 text-center text-sm text-zinc-500">
          <Link to="/login" className="inline-flex items-center gap-1 font-medium text-zinc-900 hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" strokeWidth={2} />
            Back to login
          </Link>
        </p>
      </div>
    </div>
  )
}

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

// On every fresh page load (a new tab, a reopened/restored tab, a manual
// refresh, a typed/bookmarked URL) — as opposed to navigating around inside
// the already-running app — send owner-side deep links (a specific PDF's
// workspace/chat) back to the dashboard instead of resuming exactly where
// the user left off. This only runs once, here, before the app ever
// mounts, so it never fires during normal in-app navigation. Public share
// links (/shared/:token) are intentionally left untouched — those must
// always be able to be opened directly, with or without an account.
if (window.location.pathname.startsWith('/pdfs/')) {
  window.history.replaceState(null, '', '/')
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

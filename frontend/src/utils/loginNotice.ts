// A tiny sessionStorage-backed "show one message on the next login page
// visit" mechanism. Used for things that happen just before redirecting to
// /login — a session expiring, a password reset completing — where the
// login page itself has no way to know why it's being shown.
const KEY = 'pdfintel_login_notice'

export function setLoginNotice(message: string) {
  sessionStorage.setItem(KEY, message)
}

export function consumeLoginNotice(): string | null {
  const message = sessionStorage.getItem(KEY)
  if (message) sessionStorage.removeItem(KEY)
  return message
}

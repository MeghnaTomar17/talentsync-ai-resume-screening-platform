/** Only allow redirects inside the app (no open redirects). */
export function safeNext(next: string | null) {
  return next && next.startsWith('/app') && !next.startsWith('//') ? next : '/app';
}

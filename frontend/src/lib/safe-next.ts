/** Only same-site paths, so a crafted link can't bounce someone elsewhere after login. */
export function safeNext(value: string | null | undefined, fallback = "/app") {
  if (!value || !value.startsWith("/") || /^\/[\\/]/.test(value) || /[\u0000-\u001f\\]/.test(value)) return fallback
  return value
}

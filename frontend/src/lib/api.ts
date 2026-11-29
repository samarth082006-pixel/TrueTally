import { supabase } from "./supabase/client"

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "") + "/api/v1"

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message)
  }
}

async function token(): Promise<string> {
  const { data } = await supabase().auth.getSession()
  if (!data.session) {
    window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`)
    throw new ApiError(401, "unauthorized", "Log in to continue.")
  }
  return data.session.access_token
}

function toError(status: number, text: string): ApiError {
  try {
    const { error } = JSON.parse(text)
    return new ApiError(status, error.code, error.message)
  } catch {
    return new ApiError(status, "server_error", "The server didn't respond as expected. Try again.")
  }
}

const OFFLINE = "Can't reach TrueTally. Check your connection and try again."

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const access = await token()
  let res: Response
  try {
    res = await fetch(BASE + path, {
      method: init.method ?? "GET",
      headers: {
        Authorization: `Bearer ${access}`,
        ...(init.body !== undefined && { "Content-Type": "application/json" }),
      },
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    })
  } catch {
    throw new ApiError(0, "offline", OFFLINE)
  }
  const text = await res.text()
  if (!res.ok) throw toError(res.status, text)
  return (text ? JSON.parse(text) : undefined) as T
}

/** XHR because fetch has no upload progress. */
export async function uploadDocument<T>(
  file: File,
  fields: Record<string, string>,
  onProgress: (fraction: number) => void,
): Promise<T> {
  const access = await token()
  return new Promise((resolve, reject) => {
    const form = new FormData()
    form.append("file", file)
    Object.entries(fields).forEach(([k, v]) => form.append(k, v))
    const xhr = new XMLHttpRequest()
    xhr.open("POST", `${BASE}/documents/upload`)
    xhr.setRequestHeader("Authorization", `Bearer ${access}`)
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total)
    xhr.onload = () =>
      xhr.status < 300 ? resolve(JSON.parse(xhr.responseText)) : reject(toError(xhr.status, xhr.responseText))
    xhr.onerror = () => reject(new ApiError(0, "offline", OFFLINE))
    xhr.send(form)
  })
}

export async function openDocument(id: string, download = false) {
  // Open the tab inside the click so pop-up blockers allow it.
  const tab = download ? null : window.open("", "_blank")
  try {
    const { url } = await api<{ url: string }>(`/documents/${id}/url${download ? "?download=true" : ""}`)
    if (tab) {
      tab.opener = null
      tab.location.href = url
    } else {
      window.location.assign(url)
    }
  } catch (e) {
    tab?.close()
    throw e
  }
}

export const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Try again.")

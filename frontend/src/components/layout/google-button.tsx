"use client"

import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { supabase } from "@/lib/supabase/client"
import { SUPABASE_ANON_KEY, SUPABASE_URL } from "@/lib/supabase/env"

function Mark() {
  return (
    <svg viewBox="0 0 18 18" aria-hidden className="size-[18px]">
      <path fill="#4285F4" d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.92a8.78 8.78 0 0 0 2.68-6.62Z" />
      <path fill="#34A853" d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.8.54-1.84.86-3.04.86-2.34 0-4.33-1.58-5.04-3.71H.96v2.33A9 9 0 0 0 9 18Z" />
      <path fill="#FBBC05" d="M3.96 10.71a5.41 5.41 0 0 1 0-3.42V4.96H.96a9 9 0 0 0 0 8.08l3-2.33Z" />
      <path fill="#EA4335" d="M9 3.58c1.32 0 2.5.45 3.44 1.35l2.58-2.59A9 9 0 0 0 .96 4.96l3 2.33C4.67 5.16 6.66 3.58 9 3.58Z" />
    </svg>
  )
}

/** Shown only when the project has Google turned on, so it is never a dead button. */
export function GoogleButton({ next, onError }: { next: string; onError: (message: string) => void }) {
  const [enabled, setEnabled] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const stop = new AbortController()
    fetch(`${SUPABASE_URL}/auth/v1/settings`, { headers: { apikey: SUPABASE_ANON_KEY }, signal: stop.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => setEnabled(s?.external?.google === true))
      .catch(() => {})
    return () => stop.abort()
  }, [])

  if (!enabled) return null
  return (
    <>
      <div className="my-6 flex items-center gap-3 text-xs text-muted-foreground">
        <span className="h-px flex-1 bg-border" />or<span className="h-px flex-1 bg-border" />
      </div>
      <Button
        type="button"
        variant="outline"
        size="lg"
        className="w-full"
        disabled={busy}
        onClick={async () => {
          setBusy(true)
          onError("")
          const back = new URLSearchParams({ provider: "google", next })
          const { error } = await supabase().auth.signInWithOAuth({
            provider: "google",
            options: { redirectTo: `${location.origin}/auth/callback?${back}`, queryParams: { prompt: "select_account" } },
          })
          if (error) {
            onError("Google sign-in couldn't start. Try again, or use your email.")
            setBusy(false)
          }
        }}
      >
        <Mark /> {busy ? "Opening Google…" : "Continue with Google"}
      </Button>
    </>
  )
}

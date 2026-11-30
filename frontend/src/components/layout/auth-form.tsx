"use client"

import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useState, type FormEvent } from "react"

import { GoogleButton } from "@/components/layout/google-button"
import { Button } from "@/components/ui/button"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { safeNext } from "@/lib/safe-next"
import { supabase } from "@/lib/supabase/client"

type Mode = "login" | "register" | "forgot" | "reset"

const COPY: Record<Mode, { title: string; lead: string; action: string; busy: string }> = {
  login: { title: "Log in", lead: "Welcome back to your purchase vault.", action: "Log in", busy: "Logging in…" },
  register: { title: "Create your vault", lead: "Free to use. No card, no bank connection.", action: "Create account", busy: "Creating account…" },
  forgot: { title: "Reset your password", lead: "We'll email you a link to choose a new one.", action: "Send reset link", busy: "Sending…" },
  reset: { title: "Choose a new password", lead: "Use at least 8 characters.", action: "Save password", busy: "Saving…" },
}

const LANDING_ERRORS: Record<string, string> = {
  link: "That link has expired or was already used. Request a new one.",
  google: "Google sign-in didn't finish. Try again, or use your email.",
}

function explain(code: string | undefined, fallback: string) {
  switch (code) {
    case "invalid_credentials": return "That email and password don't match."
    case "email_not_confirmed": return "Confirm your email first. Check your inbox for the link."
    case "user_already_exists":
    case "email_exists": return "There's already an account with this email. Log in instead."
    case "weak_password": return "Choose a stronger password, with at least 8 characters."
    case "same_password": return "Choose a password you haven't used here before."
    case "over_email_send_rate_limit":
    case "over_request_rate_limit": return "Too many attempts. Wait a minute and try again."
    case "session_not_found":
    case "session_expired": return "This reset link has expired. Request a new one."
    default: return fallback || "Something went wrong. Try again."
  }
}

function Form({ mode }: { mode: Mode }) {
  const router = useRouter()
  const params = useSearchParams()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(LANDING_ERRORS[params.get("error") ?? ""] ?? "")
  const [sent, setSent] = useState("")
  const c = COPY[mode]

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    const email = f.email?.trim()
    setBusy(true)
    setError("")
    const auth = supabase().auth
    try {
      if (mode === "login") {
        const { error } = await auth.signInWithPassword({ email, password: f.password })
        if (error) throw error
        window.location.assign(safeNext(params.get("next")))
        return
      }
      if (mode === "register") {
        const { data, error } = await auth.signUp({
          email, password: f.password, options: { emailRedirectTo: `${location.origin}/auth/callback?next=/app` },
        })
        if (error) throw error
        if (data.session) {
          window.location.assign("/app")
          return
        }
        setSent(`Check ${email} for a link to confirm your account.`)
      }
      if (mode === "forgot") {
        const { error } = await auth.resetPasswordForEmail(email, { redirectTo: `${location.origin}/auth/callback?next=/reset-password` })
        if (error) throw error
        setSent(`If ${email} has an account, a reset link is on its way.`)
      }
      if (mode === "reset") {
        const { error } = await auth.updateUser({ password: f.password })
        if (error) throw error
        router.push("/app")
        return
      }
    } catch (err) {
      const e = err as { code?: string; message?: string; status?: number }
      setError(e.message === "Failed to fetch" ? "Can't reach the sign-in service. Check your connection." : explain(e.code, e.message ?? ""))
    }
    setBusy(false)
  }

  return (
    <>
      <h1 className="text-[28px] font-semibold tracking-[-0.02em]">{c.title}</h1>
      <p className="mt-1.5 text-sm text-muted-foreground">{c.lead}</p>
      {sent ? (
        <p role="status" className="mt-8 rounded-xl border border-primary/30 bg-primary/8 p-4 text-sm">{sent}</p>
      ) : (
        <form onSubmit={submit} className="mt-8 space-y-5">
          {mode !== "reset" && (
            <Field label="Email">{(p) => <Input {...p} name="email" type="email" required autoComplete="email" autoFocus className="h-11" />}</Field>
          )}
          {mode !== "forgot" && (
            <Field label={mode === "reset" ? "New password" : "Password"} hint={mode === "register" ? "At least 8 characters" : undefined}>
              {(p) => (
                <Input {...p} name="password" type="password" required minLength={mode === "login" ? undefined : 8} maxLength={72}
                  autoComplete={mode === "login" ? "current-password" : "new-password"} className="h-11" />
              )}
            </Field>
          )}
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>{busy ? c.busy : c.action}</Button>
        </form>
      )}
      {(mode === "login" || mode === "register") && !sent && <GoogleButton next={safeNext(params.get("next"))} onError={setError} />}
      <div className="mt-6 flex flex-wrap justify-between gap-3 text-sm text-muted-foreground">
        {mode === "login" && (
          <>
            <Link href="/register" className="hover:text-foreground">Create an account</Link>
            <Link href="/forgot-password" className="hover:text-foreground">Forgot password?</Link>
          </>
        )}
        {mode === "register" && <Link href="/login" className="hover:text-foreground">Already have an account? Log in</Link>}
        {(mode === "forgot" || mode === "reset") && <Link href="/login" className="hover:text-foreground">Back to log in</Link>}
      </div>
    </>
  )
}

export function AuthForm({ mode }: { mode: Mode }) {
  return <Suspense><Form mode={mode} /></Suspense>
}

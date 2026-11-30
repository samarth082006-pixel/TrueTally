import { NextResponse, type NextRequest } from "next/server"
import type { EmailOtpType } from "@supabase/supabase-js"

import { safeNext } from "@/lib/safe-next"
import { supabaseServer } from "@/lib/supabase/server"

const TYPES = ["signup", "recovery", "email", "invite", "magiclink", "email_change"]

/** Landing point for Google sign-in and email links: PKCE `code`, or `token_hash` if the email template uses it. */
export async function GET(request: NextRequest) {
  const q = request.nextUrl.searchParams
  const next = safeNext(q.get("next"))
  const client = await supabaseServer()
  const code = q.get("code")
  const hash = q.get("token_hash")
  const type = q.get("type")
  let ok = false
  if (code) ok = !(await client.auth.exchangeCodeForSession(code)).error
  else if (hash && type && TYPES.includes(type)) ok = !(await client.auth.verifyOtp({ token_hash: hash, type: type as EmailOtpType })).error
  const failed = q.get("provider") === "google" ? `/login?${new URLSearchParams({ error: "google", next })}` : "/login?error=link"
  return NextResponse.redirect(new URL(ok ? next : failed, request.url))
}

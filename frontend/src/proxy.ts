import { createServerClient } from "@supabase/ssr"
import { NextResponse, type NextRequest } from "next/server"

import { SUPABASE_ANON_KEY, SUPABASE_URL, supabaseConfigured } from "@/lib/supabase/env"

const GUEST_ONLY = ["/login", "/register", "/forgot-password"]

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl
  const inApp = pathname === "/app" || pathname.startsWith("/app/")
  let response = NextResponse.next({ request })
  let signedIn = false

  if (supabaseConfigured) {
    const client = createServerClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      cookies: {
        getAll: () => request.cookies.getAll(),
        setAll(list) {
          list.forEach(({ name, value }) => request.cookies.set(name, value))
          response = NextResponse.next({ request })
          list.forEach(({ name, value, options }) => response.cookies.set(name, value, options))
        },
      },
    })
    const { data } = await client.auth.getClaims()
    signedIn = Boolean(data?.claims)
  }

  const redirect = (to: string) => {
    const r = NextResponse.redirect(new URL(to, request.url))
    response.cookies.getAll().forEach((c) => r.cookies.set(c))
    return r
  }
  if (inApp && !signedIn) return redirect(`/login?next=${encodeURIComponent(pathname + search)}`)
  if (signedIn && GUEST_ONLY.includes(pathname)) return redirect("/app")
  return response
}

export const config = {
  matcher: ["/app/:path*", "/login", "/register", "/forgot-password", "/reset-password"],
}

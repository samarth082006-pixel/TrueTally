import Link from "next/link"

import { Logo } from "@/components/layout/logo"
import { supabaseConfigured } from "@/lib/supabase/env"

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="flex min-h-dvh flex-col px-5 py-6 sm:px-8">
      <Link href="/" className="w-fit"><Logo /></Link>
      <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-12">
        {supabaseConfigured ? children : (
          <p role="alert" className="rounded-xl border border-warning/30 bg-warning/6 p-4 text-sm">
            Sign-in isn&apos;t configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY, then rebuild.
          </p>
        )}
      </div>
    </main>
  )
}

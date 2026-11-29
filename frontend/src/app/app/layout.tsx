import type { Metadata } from "next"
import { redirect } from "next/navigation"

import { AppShell } from "@/components/layout/app-shell"
import { supabaseServer } from "@/lib/supabase/server"

export const metadata: Metadata = { title: "Overview", robots: { index: false } }

export default async function Layout({ children }: { children: React.ReactNode }) {
  const client = await supabaseServer()
  const { data } = await client.auth.getClaims()
  if (!data?.claims) redirect("/login")
  return <AppShell email={(data.claims.email as string) ?? null}>{children}</AppShell>
}

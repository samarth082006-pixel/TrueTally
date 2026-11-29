import Link from "next/link"

import { Logo } from "@/components/layout/logo"
import { Button } from "@/components/ui/button"

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center px-6 text-center">
      <Logo />
      <h1 className="mt-8 text-2xl font-semibold tracking-tight">This page doesn&apos;t exist</h1>
      <Button asChild variant="outline" className="mt-6"><Link href="/app">Go to overview</Link></Button>
    </main>
  )
}

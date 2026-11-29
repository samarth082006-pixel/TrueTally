import type { Metadata } from "next"

import { Logo } from "@/components/layout/logo"

export const metadata: Metadata = { title: "Offline" }

export default function Offline() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center px-6 text-center">
      <Logo />
      <h1 className="mt-8 text-2xl font-semibold tracking-tight">You&apos;re offline</h1>
      <p className="mt-2 max-w-sm text-sm text-muted-foreground">
        Your records aren&apos;t stored on this device, so TrueTally needs a connection to show them. Reconnect and reload the page.
      </p>
    </main>
  )
}

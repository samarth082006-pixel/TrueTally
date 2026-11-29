"use client"

import { ErrorState } from "@/components/ui/states"

export default function AppError({ reset }: { reset: () => void }) {
  return <ErrorState message="This page stopped working. Your saved records aren't affected." retry={reset} />
}

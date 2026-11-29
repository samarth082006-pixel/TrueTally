"use client"

import { useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { refreshAll } from "@/hooks/use-api"
import { api, message } from "@/lib/api"

export function DemoButton({ remove = false, ...props }: { remove?: boolean } & React.ComponentProps<typeof Button>) {
  const [busy, setBusy] = useState(false)
  return (
    <Button
      variant="outline"
      {...props}
      disabled={busy}
      onClick={async () => {
        setBusy(true)
        try {
          await api("/demo", { method: remove ? "DELETE" : "POST" })
          await refreshAll()
          toast.success(remove ? "Demo records removed" : "Demo records added")
        } catch (e) {
          toast.error(message(e))
        }
        setBusy(false)
      }}
    >
      {busy ? "Working…" : remove ? "Remove demo records" : "Load demo records"}
    </Button>
  )
}

"use client"

import { Check, RotateCcw, X } from "lucide-react"
import Link from "next/link"
import { useState } from "react"
import { toast } from "sonner"

import { DemoTag, PriorityTag, Tag } from "@/components/ui/badges"
import { Button } from "@/components/ui/button"
import { refreshAll } from "@/hooks/use-api"
import { api, message } from "@/lib/api"
import { REMINDER_LABELS } from "@/lib/constants"
import { day, daysLeft } from "@/lib/format"
import type { Reminder } from "@/types"

export async function setReminder(r: Reminder, status: Reminder["status"]) {
  try {
    await api(`/reminders/${r.id}`, { method: "PATCH", body: { status } })
    await refreshAll()
    toast.success({ completed: "Marked as done", dismissed: "Dismissed", pending: "Moved back to open" }[status], {
      action: status === "pending" ? undefined : { label: "Undo", onClick: () => void setReminder(r, "pending") },
    })
  } catch (e) {
    toast.error(message(e))
  }
}

export function ReminderItem({ r, compact = false }: { r: Reminder; compact?: boolean }) {
  const [busy, setBusy] = useState(false)
  const name = r.purchases?.product_name ?? r.subscriptions?.service_name ?? (r.source === "system" ? r.title.replace(/^[^:]+: /, "") : r.title)
  const href = r.purchase_id ? `/app/purchases/${r.purchase_id}` : r.subscription_id ? "/app/subscriptions" : null
  const act = async (status: Reminder["status"]) => {
    setBusy(true)
    await setReminder(r, status)
    setBusy(false)
  }
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3.5">
      <div className="min-w-0 flex-1 basis-52">
        <p className="truncate text-[15px] font-medium">
          {href ? (
            <Link href={href} className="hover:underline">
              {name}
            </Link>
          ) : (
            name
          )}
        </p>
        <p className="mt-0.5 text-[13px] text-muted-foreground">
          {r.source === "user" && r.purchases ? r.title : REMINDER_LABELS[r.reminder_type]}, <span className="num">{day(r.due_date)}</span>
        </p>
        {r.description && !compact && <p className="mt-1 text-[13px] text-muted-foreground">{r.description}</p>}
      </div>
      <div className="flex items-center gap-2">
        {(r.purchases?.is_demo || r.subscriptions?.is_demo) && !compact && <DemoTag />}
        {r.status === "pending" ? (
          <>
            <span className="num text-[13px] text-muted-foreground">{daysLeft(r.days_left)}</span>
            <PriorityTag priority={r.priority} overdue={r.overdue} />
          </>
        ) : (
          <Tag tone={r.status === "completed" ? "good" : "mute"}>{r.status === "completed" ? "Done" : "Dismissed"}</Tag>
        )}
      </div>
      {!compact && (
        <div className="flex items-center gap-1">
          {r.status === "pending" ? (
            <>
              <Button variant="outline" size="sm" disabled={busy} onClick={() => act("completed")}>
                <Check /> Done
              </Button>
              <Button variant="ghost" size="icon-sm" disabled={busy} aria-label={`Dismiss: ${r.title}`} onClick={() => act("dismissed")}>
                <X />
              </Button>
            </>
          ) : (
            <Button variant="ghost" size="sm" disabled={busy} onClick={() => act("pending")}>
              <RotateCcw /> Reopen
            </Button>
          )}
        </div>
      )}
    </li>
  )
}

"use client"

import { ChevronLeft, ChevronRight } from "lucide-react"
import { useState } from "react"

import { ReminderItem } from "@/components/reminders/reminder-item"
import { Button } from "@/components/ui/button"
import { day } from "@/lib/format"
import { cn } from "@/lib/utils"
import type { Reminder } from "@/types"

const DOT = { critical: "bg-destructive", upcoming: "bg-warning", normal: "bg-white/40" }
const iso = (y: number, m: number, d: number) => `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`

export function MonthCalendar({ reminders, today }: { reminders: Reminder[]; today: string }) {
  const [ty, tm] = today.split("-").map(Number)
  const [view, setView] = useState({ y: ty, m: tm - 1 })
  const [picked, setPicked] = useState<string | null>(null)
  const first = (new Date(Date.UTC(view.y, view.m, 1)).getUTCDay() + 6) % 7
  const count = new Date(Date.UTC(view.y, view.m + 1, 0)).getUTCDate()
  const step = (n: number) => {
    const d = new Date(Date.UTC(view.y, view.m + n, 1))
    setView({ y: d.getUTCFullYear(), m: d.getUTCMonth() })
    setPicked(null)
  }
  const on = (date: string) => reminders.filter((r) => r.due_date === date)
  const title = new Date(Date.UTC(view.y, view.m, 1)).toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" })
  return (
    <div>
      <div className="flex items-center justify-between px-5 py-3">
        <h2 className="text-[15px] font-medium" aria-live="polite">{title}</h2>
        <div className="flex gap-1">
          <Button variant="ghost" size="icon-sm" aria-label="Previous month" onClick={() => step(-1)}><ChevronLeft /></Button>
          <Button variant="ghost" size="icon-sm" aria-label="Next month" onClick={() => step(1)}><ChevronRight /></Button>
        </div>
      </div>
      <div className="grid grid-cols-7 border-y border-border text-center text-xs text-muted-foreground">
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <span key={d} className="py-2">{d}</span>)}
      </div>
      <div className="grid grid-cols-7">
        {Array.from({ length: first }, (_, i) => <span key={`b${i}`} className="min-h-16 border-r border-b border-border sm:min-h-24" />)}
        {Array.from({ length: count }, (_, i) => {
          const date = iso(view.y, view.m, i + 1)
          const list = on(date)
          return (
            <button
              key={date}
              type="button"
              disabled={!list.length}
              aria-pressed={picked === date}
              aria-label={`${day(date, "long")}, ${list.length} ${list.length === 1 ? "deadline" : "deadlines"}`}
              onClick={() => setPicked(picked === date ? null : date)}
              className={cn(
                "flex min-h-16 min-w-0 flex-col items-start gap-1 border-r border-b border-border p-1.5 text-left sm:min-h-24",
                list.length > 0 && "hover:bg-white/4",
                picked === date && "bg-white/6",
              )}
            >
              <span className={cn("num grid size-6 place-items-center rounded-full text-xs text-muted-foreground", date === today && "bg-primary font-medium text-primary-foreground")}>
                {i + 1}
              </span>
              {list.slice(0, 2).map((r) => (
                <span key={r.id} className="flex w-full min-w-0 items-center gap-1.5">
                  <span className={cn("size-1.5 shrink-0 rounded-full", r.status === "pending" ? (r.overdue ? "bg-destructive" : DOT[r.priority]) : "bg-primary/50")} />
                  <span className="hidden truncate text-[11px] sm:block">{r.purchases?.product_name ?? r.subscriptions?.service_name ?? r.title}</span>
                </span>
              ))}
              {list.length > 2 && <span className="text-[11px] text-muted-foreground">+{list.length - 2}</span>}
            </button>
          )
        })}
      </div>
      {picked && (
        <ul className="divide-y divide-border">
          {on(picked).map((r) => <ReminderItem key={r.id} r={r} />)}
        </ul>
      )}
    </div>
  )
}

import { cn } from "@/lib/utils"
import { daysLeft } from "@/lib/format"
import type { Priority, Purchase, Verification } from "@/types"

const TONES = {
  good: "bg-primary/12 text-primary",
  warn: "bg-warning/12 text-warning",
  bad: "bg-destructive/12 text-destructive",
  mute: "bg-white/6 text-muted-foreground",
} as const

export function Tag({ tone = "mute", children, className }: { tone?: keyof typeof TONES; children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap", TONES[tone], className)}>
      {children}
    </span>
  )
}

export function WarrantyTag({ p }: { p: Pick<Purchase, "warranty_status" | "warranty_days_left"> }) {
  switch (p.warranty_status) {
    case "active":
      return <Tag tone="good">Under warranty</Tag>
    case "expiring":
      return <Tag tone="warn">Warranty ends {daysLeft(p.warranty_days_left!).toLowerCase()}</Tag>
    case "expired":
      return <Tag tone="bad">Warranty ended</Tag>
    case "unknown":
      return <Tag>Warranty date missing</Tag>
    default:
      return <Tag>No warranty recorded</Tag>
  }
}

export function PriorityTag({ priority, overdue }: { priority: Priority; overdue?: boolean }) {
  if (overdue) return <Tag tone="bad">Overdue</Tag>
  return {
    critical: <Tag tone="bad">Critical</Tag>,
    upcoming: <Tag tone="warn">Upcoming</Tag>,
    normal: <Tag>Normal</Tag>,
  }[priority]
}

export function DemoTag() {
  return <Tag className="border border-dashed border-white/20 bg-transparent">Demo record</Tag>
}

export function VerifiedTag({ v }: { v: Verification }) {
  if (v === "source_verified") return <Tag tone="good">Matches your document</Tag>
  if (v === "user_confirmed") return <Tag>Confirmed by you</Tag>
  return <Tag tone="warn">Not confirmed</Tag>
}

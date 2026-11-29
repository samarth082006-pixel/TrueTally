import { Paper } from "@/components/ui/states"
import { cn } from "@/lib/utils"
import type { ExtractedField } from "@/types"

export function level(f: ExtractedField) {
  if (f.value === null) return "missing" as const
  return f.confidence >= 0.8 ? ("high" as const) : f.confidence >= 0.6 ? ("medium" as const) : ("low" as const)
}

const COPY = {
  high: { text: "High confidence", color: "bg-primary", label: "text-primary" },
  medium: { text: "Check this", color: "bg-warning", label: "text-warning" },
  low: { text: "Low confidence", color: "bg-destructive", label: "text-destructive" },
  missing: { text: "Not found", color: "bg-white/25", label: "text-muted-foreground" },
}

export function Evidence({ field, edited }: { field?: ExtractedField; edited?: boolean }) {
  if (!field) return null
  if (edited) return <p className="text-xs text-muted-foreground">Edited by you</p>
  const l = level(field)
  const c = COPY[l]
  return (
    <div className="space-y-1.5">
      <p className="flex flex-wrap items-center gap-x-2 text-xs">
        <span className={cn("size-1.5 rounded-full", c.color)} aria-hidden="true" />
        <span className={c.label}>{c.text}</span>
        {l !== "missing" && <span className="num text-muted-foreground">{Math.round(field.confidence * 100)}%</span>}
        {field.note && <span className="text-muted-foreground">{field.note}</span>}
      </p>
      {field.evidence && <Paper>{field.evidence}</Paper>}
    </div>
  )
}

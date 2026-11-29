import { Package } from "lucide-react"

import { CATEGORY_ICONS } from "@/lib/constants"
import { cn } from "@/lib/utils"

export function CategoryIcon({ category, className }: { category: string; className?: string }) {
  const Icon = CATEGORY_ICONS[category] ?? Package
  return (
    <span className={cn("grid size-10 shrink-0 place-items-center rounded-lg bg-white/5 text-muted-foreground", className)}>
      <Icon className="size-[18px]" strokeWidth={1.7} aria-hidden="true" />
    </span>
  )
}

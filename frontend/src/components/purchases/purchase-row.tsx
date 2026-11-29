import Link from "next/link"
import type { ReactNode } from "react"

import { CategoryIcon } from "@/components/purchases/category-icon"
import { DemoTag, Tag, WarrantyTag } from "@/components/ui/badges"
import { day, daysLeft, money } from "@/lib/format"
import type { Purchase } from "@/types"

export function PurchaseRow({ p, children }: { p: Purchase; children?: ReactNode }) {
  return (
    <Link
      href={`/app/purchases/${p.id}`}
      className="flex items-start gap-4 px-5 py-4 transition-colors outline-none hover:bg-white/3 focus-visible:bg-white/5"
    >
      <CategoryIcon category={p.category} />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-4">
          <p className="truncate text-[15px] font-medium">{p.product_name}</p>
          <p className="num shrink-0 text-sm font-medium">{money(p.purchase_price, p.currency)}</p>
        </div>
        <p className="mt-0.5 truncate text-[13px] text-muted-foreground">
          {p.merchant ?? "Merchant not recorded"}, {p.purchase_date ? day(p.purchase_date) : "date not recorded"}
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {p.status === "returned" && <Tag tone="warn">Returned</Tag>}
          {p.status === "archived" && <Tag>Archived</Tag>}
          <WarrantyTag p={p} />
          {p.status === "active" && p.return_days_left !== null && p.return_days_left >= 0 && (
            <Tag tone={p.return_days_left <= 7 ? "bad" : "warn"}>Return by {day(p.return_policy!.return_deadline)} ({daysLeft(p.return_days_left).toLowerCase()})</Tag>
          )}
          {p.is_demo && <DemoTag />}
        </div>
        {children}
      </div>
    </Link>
  )
}

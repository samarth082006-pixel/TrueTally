"use client"

import { ArrowUp, CreditCard, FileUp, MessageSquareText, PencilLine, Plus, Receipt, Vault } from "lucide-react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"

import { DemoButton } from "@/components/dashboard/demo-button"
import { PurchaseRow } from "@/components/purchases/purchase-row"
import { ReminderItem } from "@/components/reminders/reminder-item"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState, ErrorState, PageHeader, Panel, RowsSkeleton } from "@/components/ui/states"
import { useApi } from "@/hooks/use-api"
import { REMINDER_LABELS } from "@/lib/constants"
import { day, daysLeft, money, moneyList, plural } from "@/lib/format"
import type { DashboardSummary } from "@/types"

function Stat({ label, value, note, href }: { label: string; value: string; note?: string; href: string }) {
  return (
    <Link href={href} className="block px-5 py-4 transition-colors hover:bg-white/3">
      <p className="text-[13px] text-muted-foreground">{label}</p>
      <p className="num mt-1 text-xl font-semibold tracking-tight break-words">{value}</p>
      {note && <p className="mt-0.5 text-xs text-muted-foreground">{note}</p>}
    </Link>
  )
}

function Ask() {
  const router = useRouter()
  const [q, setQ] = useState("")
  return (
    <Panel title="Ask about your purchases">
      <form
        className="p-5"
        onSubmit={(e) => {
          e.preventDefault()
          if (q.trim().length > 1) router.push(`/app/search?q=${encodeURIComponent(q.trim())}`)
        }}
      >
        <div className="relative">
          <Input
            aria-label="Question"
            className="h-11 pr-12"
            placeholder="Which warranties expire next month?"
            maxLength={500}
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <Button type="submit" size="icon-sm" className="absolute top-1.5 right-1.5 size-8" aria-label="Ask" disabled={q.trim().length < 2}>
            <ArrowUp />
          </Button>
        </div>
      </form>
    </Panel>
  )
}

const ACTIONS = [
  { href: "/app/add", label: "Upload a receipt", icon: FileUp },
  { href: "/app/add?manual=1", label: "Enter by hand", icon: PencilLine },
  { href: "/app/subscriptions?new=1", label: "Add subscription", icon: CreditCard },
  { href: "/app/claim", label: "Draft a claim", icon: MessageSquareText },
]

export default function Overview() {
  const { data, error, mutate } = useApi<DashboardSummary>("/dashboard/summary")
  if (error && !data) return <ErrorState message={error.message} retry={() => mutate()} />
  if (!data)
    return (
      <>
        <Skeleton className="mb-7 h-8 w-48" />
        <Skeleton className="mb-5 h-40 w-full rounded-2xl" />
        <Panel><RowsSkeleton /></Panel>
      </>
    )

  const empty = data.purchase_count === 0 && data.renewals.length === 0
  return (
    <>
      <PageHeader
        title={data.display_name ? `Hello, ${data.display_name}` : "Overview"}
        actions={
          <Button asChild className="hidden sm:inline-flex">
            <Link href="/app/add"><Plus /> Add purchase</Link>
          </Button>
        }
      >
        {data.overdue > 0 ? `${plural(data.overdue, "deadline")} overdue. ` : ""}
        {data.upcoming_deadlines > 0 ? `${plural(data.upcoming_deadlines, "deadline")} in the next 30 days.` : "Nothing due in the next 30 days."}
      </PageHeader>

      {data.has_demo && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-white/20 px-5 py-3 text-sm text-muted-foreground">
          Totals include fictional demo records. <DemoButton remove size="sm" />
        </div>
      )}

      {empty ? (
        <Panel>
          <EmptyState
            icon={Receipt}
            title="Start your purchase memory"
            action={<><Button asChild><Link href="/app/add"><Plus /> Add purchase</Link></Button><DemoButton /></>}
          >
            Upload a receipt and TrueTally reads the product, price, warranty and return terms for you to confirm.
          </EmptyState>
        </Panel>
      ) : (
        <div className="space-y-5">
          <Panel>
            <div className="grid lg:grid-cols-[1.1fr_1.6fr]">
              <div className="border-b border-border p-5 lg:border-r lg:border-b-0">
                <h2 className="text-[13px] text-muted-foreground">Money at risk</h2>
                <p className="num mt-1.5 text-4xl font-semibold tracking-[-0.03em] break-words text-warning">{moneyList(data.money_at_risk)}</p>
                {data.at_risk.length ? (
                  <ul className="mt-4 space-y-1.5">
                    {data.at_risk.slice(0, 3).map((x) => (
                      <li key={x.id} className="flex justify-between gap-3 text-[13px]">
                        <Link href={`/app/purchases/${x.id}`} className="truncate hover:underline">{x.product_name}</Link>
                        <span className="shrink-0 text-muted-foreground">{REMINDER_LABELS[x.reminder_type]} {daysLeft(x.days_left).toLowerCase()}</span>
                      </li>
                    ))}
                  </ul>
                ) : null}
                <p className="mt-4 text-xs text-muted-foreground">
                  What you paid for items with a return, replacement or warranty deadline in the next 30 days. It is not a promised refund.
                </p>
              </div>
              <div className="grid grid-cols-2 divide-x divide-y divide-border sm:grid-cols-3 [&>*]:-mt-px [&>*]:-ml-px">
                <Stat label="Total purchase value" value={moneyList(data.purchase_value)} note={data.unpriced_count ? `${data.unpriced_count} without a price` : undefined} href="/app/purchases" />
                <Stat label="Purchases" value={String(data.purchase_count)} href="/app/purchases" />
                <Stat label="Active warranties" value={String(data.active_warranties)} href="/app/search?q=Which%20warranties%20are%20still%20active%3F" />
                <Stat label="Upcoming deadlines" value={String(data.upcoming_deadlines)} note="Next 30 days" href="/app/radar" />
                <Stat label="Upcoming renewals" value={String(data.renewals_due)} note="Next 30 days" href="/app/subscriptions" />
                <Stat label="Recurring, estimated" value={data.recurring.length ? data.recurring.map((r) => money(r.monthly, r.currency)).join(" + ") : "None"} note={data.recurring.length ? "A month" : undefined} href="/app/subscriptions" />
              </div>
            </div>
          </Panel>

          <div className="grid items-start gap-5 lg:grid-cols-[1.6fr_1fr]">
            <div className="min-w-0 space-y-5">
              <Panel title="Upcoming reminders" action={<Button asChild variant="ghost" size="sm"><Link href="/app/radar">Open radar</Link></Button>}>
                {data.reminders.length ? (
                  <ul className="divide-y divide-border">{data.reminders.map((r) => <ReminderItem key={r.id} r={r} compact />)}</ul>
                ) : (
                  <p className="px-5 py-8 text-sm text-muted-foreground">No open reminders. They appear once you confirm a warranty or return date.</p>
                )}
              </Panel>
              <Panel title="Recent purchases" action={<Button asChild variant="ghost" size="sm"><Link href="/app/purchases">See all</Link></Button>}>
                {data.recent_purchases.length ? (
                  <div className="divide-y divide-border">{data.recent_purchases.map((p) => <PurchaseRow key={p.id} p={p} />)}</div>
                ) : (
                  <EmptyState icon={Vault} title="No purchases yet" action={<Button asChild><Link href="/app/add">Add purchase</Link></Button>}>Upload a receipt to add your first one.</EmptyState>
                )}
              </Panel>
            </div>
            <div className="min-w-0 space-y-5">
              <Ask />
              <Panel title="Quick actions">
                <div className="grid grid-cols-2 gap-px overflow-hidden rounded-b-2xl bg-border">
                  {ACTIONS.map(({ href, label, icon: Icon }) => (
                    <Link key={href} href={href} className="flex flex-col gap-3 bg-card p-4 text-sm transition-colors hover:bg-accent">
                      <Icon className="size-[18px] text-primary" aria-hidden="true" /> {label}
                    </Link>
                  ))}
                </div>
              </Panel>
              <Panel title="Subscription renewals">
                {data.renewals.length ? (
                  <ul className="divide-y divide-border">
                    {data.renewals.map((s) => (
                      <li key={s.id} className="flex items-baseline justify-between gap-3 px-5 py-3 text-sm">
                        <span className="min-w-0 truncate">{s.service_name}<span className="block text-[13px] text-muted-foreground">{day(s.next_renewal)}</span></span>
                        <span className="num shrink-0">{money(s.amount, s.currency)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="px-5 py-6 text-sm text-muted-foreground">No active subscriptions.</p>
                )}
              </Panel>
            </div>
          </div>
        </div>
      )}
    </>
  )
}

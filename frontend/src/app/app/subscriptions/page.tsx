"use client"

import { CreditCard, Pencil, Plus, Trash2 } from "lucide-react"
import { useSearchParams } from "next/navigation"
import { Suspense, useState, type FormEvent } from "react"
import { toast } from "sonner"

import { DemoTag, Tag } from "@/components/ui/badges"
import { Button } from "@/components/ui/button"
import { Confirm } from "@/components/ui/confirm"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, NativeSelect } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { EmptyState, ErrorState, PageHeader, Panel, RowsSkeleton } from "@/components/ui/states"
import { refreshAll, useApi } from "@/hooks/use-api"
import { api, message } from "@/lib/api"
import { CURRENCIES } from "@/lib/constants"
import { day, daysLeft, money } from "@/lib/format"
import type { Profile, Recurring, Subscription } from "@/types"

const CYCLE = { weekly: "a week", monthly: "a month", quarterly: "a quarter", yearly: "a year" }

function SubscriptionForm({ sub, currency, onDone }: { sub?: Subscription; currency: string; onDone: () => void }) {
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    const body = { service_name: f.name.trim(), amount: f.amount, currency: f.currency, billing_cycle: f.cycle, next_renewal: f.next, auto_renewal: f.auto === "on", status: f.status }
    setBusy(true)
    try {
      await api(sub ? `/subscriptions/${sub.id}` : "/subscriptions", { method: sub ? "PATCH" : "POST", body })
      await refreshAll()
      toast.success(sub ? "Changes saved" : "Subscription added")
      onDone()
    } catch (err) {
      toast.error(message(err))
      setBusy(false)
    }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="Service">{(p) => <Input {...p} name="name" required maxLength={160} defaultValue={sub?.service_name} />}</Field>
      <div className="grid grid-cols-2 gap-4">
        <Field label="Amount">{(p) => <Input {...p} name="amount" type="number" inputMode="decimal" step="0.01" min="0" max="99999999999" required defaultValue={sub?.amount} />}</Field>
        <Field label="Currency">
          {(p) => <NativeSelect {...p} name="currency" defaultValue={sub?.currency ?? currency}>{[...new Set([sub?.currency ?? currency, ...CURRENCIES])].map((c) => <option key={c}>{c}</option>)}</NativeSelect>}
        </Field>
        <Field label="Billed">
          {(p) => (
            <NativeSelect {...p} name="cycle" defaultValue={sub?.billing_cycle ?? "monthly"}>
              <option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="quarterly">Quarterly</option><option value="yearly">Yearly</option>
            </NativeSelect>
          )}
        </Field>
        <Field label="Next renewal">{(p) => <Input {...p} name="next" type="date" min="1950-01-01" max="2150-12-31" required defaultValue={sub?.next_renewal} />}</Field>
      </div>
      <Field label="Status">
        {(p) => <NativeSelect {...p} name="status" defaultValue={sub?.status ?? "active"}><option value="active">Active</option><option value="cancelled">Cancelled</option></NativeSelect>}
      </Field>
      <label className="flex items-center gap-3 text-sm"><input type="checkbox" name="auto" defaultChecked={sub?.auto_renewal ?? true} className="size-4 accent-[#69D7A4]" /> Renews automatically</label>
      <Button type="submit" className="w-full" disabled={busy}>{busy ? "Saving…" : sub ? "Save changes" : "Add subscription"}</Button>
    </form>
  )
}

function Subscriptions() {
  const { data, error, mutate } = useApi<{ items: Subscription[]; recurring: Recurring[] }>("/subscriptions")
  const { data: profile } = useApi<Profile>("/profile")
  const [form, setForm] = useState<{ open: boolean; sub?: Subscription }>({ open: useSearchParams().get("new") === "1" })
  if (error && !data) return <ErrorState message={error.message} retry={() => mutate()} />
  return (
    <>
      <PageHeader title="Subscriptions" actions={<Button onClick={() => setForm({ open: true })}><Plus /> Add subscription</Button>}>
        You add these yourself. TrueTally doesn&apos;t connect to your bank, and marking one cancelled here doesn&apos;t cancel it with the provider.
      </PageHeader>
      <Dialog open={form.open} onOpenChange={(open) => setForm((f) => ({ ...f, open }))}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader><DialogTitle>{form.sub ? "Edit subscription" : "Add subscription"}</DialogTitle></DialogHeader>
          <SubscriptionForm key={form.sub?.id ?? "new"} sub={form.sub} currency={profile?.currency ?? "INR"} onDone={() => setForm({ open: false })} />
        </DialogContent>
      </Dialog>
      {!!data?.recurring.length && (
        <dl className="mb-5 flex flex-wrap gap-x-12 gap-y-4">
          {data.recurring.map((r) => (
            <div key={r.currency}>
              <dt className="text-[13px] text-muted-foreground">Estimated recurring spend</dt>
              <dd className="num mt-1 text-2xl font-semibold tracking-tight">{money(r.monthly, r.currency)} <span className="text-sm font-normal text-muted-foreground">a month, {money(r.yearly, r.currency)} a year</span></dd>
            </div>
          ))}
        </dl>
      )}
      <Panel>
        {!data ? <RowsSkeleton /> : !data.items.length ? (
          <EmptyState icon={CreditCard} title="No subscriptions yet" action={<Button onClick={() => setForm({ open: true })}><Plus /> Add subscription</Button>}>Add one to see its renewal on your radar.</EmptyState>
        ) : (
          <ul className="divide-y divide-border">
            {data.items.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4">
                <div className="min-w-0 flex-1 basis-48">
                  <p className="truncate text-[15px] font-medium">{s.service_name}</p>
                  <p className="mt-0.5 text-[13px] text-muted-foreground">
                    {s.status === "active" ? `${s.auto_renewal ? "Renews" : "Ends unless renewed"} ${day(s.next_renewal)} (${daysLeft(s.days_left).toLowerCase()})` : "Cancelled"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {s.is_demo && <DemoTag />}
                  {s.status === "active" && s.days_left <= 7 && <Tag tone={s.days_left < 0 ? "bad" : "warn"}>{s.days_left < 0 ? "Overdue" : "Renewing soon"}</Tag>}
                  {s.status === "active" && !s.auto_renewal && <Tag>Manual renewal</Tag>}
                </div>
                <p className="num text-sm">{money(s.amount, s.currency)} <span className="text-muted-foreground">{CYCLE[s.billing_cycle]}</span></p>
                <div className="flex gap-1">
                  <Button variant="ghost" size="icon-sm" aria-label={`Edit ${s.service_name}`} onClick={() => setForm({ open: true, sub: s })}><Pencil /></Button>
                  <Confirm title={`Delete ${s.service_name}?`} action="Delete subscription" trigger={<Button variant="ghost" size="icon-sm" aria-label={`Delete ${s.service_name}`}><Trash2 /></Button>}
                    onConfirm={() => api(`/subscriptions/${s.id}`, { method: "DELETE" }).then(refreshAll).then(() => toast.success("Subscription deleted")).catch((e) => toast.error(message(e)))}>
                    This removes it and its reminder from TrueTally. It doesn&apos;t cancel the service.
                  </Confirm>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </>
  )
}

export default function Page() {
  return <Suspense><Subscriptions /></Suspense>
}

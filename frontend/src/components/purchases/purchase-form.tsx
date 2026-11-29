"use client"

import { useState, type FormEvent, type ReactNode } from "react"
import { toast } from "sonner"

import { Evidence } from "@/components/upload/evidence"
import { Button } from "@/components/ui/button"
import { Field, NativeSelect } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Panel } from "@/components/ui/states"
import { Textarea } from "@/components/ui/textarea"
import { refreshAll } from "@/hooks/use-api"
import { api, message } from "@/lib/api"
import { CATEGORIES, CURRENCIES, REMINDER_LABELS } from "@/lib/constants"
import { day } from "@/lib/format"
import type { Draft, ExtractedField, Purchase, PurchaseDetail, ReminderType } from "@/types"

export interface FormValues {
  product_name: string
  category: string
  merchant: string
  purchase_price: string
  currency: string
  purchase_date: string
  invoice_number: string
  notes: string
  maintenance: string
  w_provider: string
  w_start: string
  w_months: string
  w_end: string
  w_coverage: string
  r_days: string
  r_deadline: string
  x_days: string
  x_deadline: string
  r_text: string
}

export const emptyForm = (currency = "INR"): FormValues => ({
  product_name: "", category: "Other", merchant: "", purchase_price: "", currency, purchase_date: "", invoice_number: "",
  notes: "", maintenance: "", w_provider: "", w_start: "", w_months: "", w_end: "", w_coverage: "",
  r_days: "", r_deadline: "", x_days: "", x_deadline: "", r_text: "",
})

export function fromPurchase(p: Purchase): FormValues {
  const w = p.warranty
  const r = p.return_policy
  const s = (v: string | number | null | undefined) => (v === null || v === undefined ? "" : String(v))
  return {
    ...emptyForm(),
    product_name: p.product_name, category: p.category, merchant: s(p.merchant), purchase_price: s(p.purchase_price),
    currency: p.currency, purchase_date: s(p.purchase_date), invoice_number: s(p.invoice_number), notes: s(p.metadata.notes),
    maintenance: s(p.metadata.maintenance_interval_months), w_provider: s(w?.provider), w_start: s(w?.start_date),
    w_months: s(w?.duration_months), w_end: s(w?.end_date), w_coverage: s(w?.coverage_details),
    r_deadline: s(r?.return_deadline), x_deadline: s(r?.replacement_deadline), r_text: s(r?.policy_text),
  }
}

export function fromDraft(d: Draft, currency: string): FormValues {
  const f = (k: string) => (d.fields[k]?.value === null || d.fields[k] === undefined ? "" : String(d.fields[k].value))
  const p = (k: string) => (d.policy[k]?.value === null || d.policy[k] === undefined ? "" : String(d.policy[k].value))
  const terms = ["return_window_days", "replacement_window_days", "return_deadline", "replacement_deadline", "conditions"]
    .map((k) => d.policy[k]?.evidence)
    .filter((x): x is string => Boolean(x))
  return {
    ...emptyForm(f("currency") || currency),
    product_name: f("product_name"), category: f("category") || "Other", merchant: f("merchant"), purchase_price: f("total_amount"),
    purchase_date: f("purchase_date"), invoice_number: f("invoice_number"), maintenance: p("maintenance_interval_months"),
    w_provider: p("warranty_provider"), w_start: d.computed.warranty_start ?? "", w_months: p("warranty_months"),
    w_end: d.computed.warranty_end ?? "", w_coverage: [p("coverage"), p("exclusions") && `Not covered: ${p("exclusions")}`].filter(Boolean).join("\n"),
    r_days: p("return_window_days"), r_deadline: d.computed.return_deadline ?? "", x_days: p("replacement_window_days"),
    x_deadline: d.computed.replacement_deadline ?? "", r_text: [...new Set(terms)].filter((t, _, all) => !all.some((o) => o !== t && o.includes(t))).join("\n"),
  }
}

const orNull = (s: string) => s.trim() || null
const num = (s: string) => (s.trim() ? Number(s) : null)

function toBody(v: FormValues) {
  return {
    product_name: v.product_name.trim(),
    category: v.category,
    merchant: orNull(v.merchant),
    purchase_price: orNull(v.purchase_price.replace(/,/g, "")),
    currency: v.currency,
    purchase_date: orNull(v.purchase_date),
    invoice_number: orNull(v.invoice_number),
    notes: orNull(v.notes),
    maintenance_interval_months: num(v.maintenance),
    warranty: {
      provider: orNull(v.w_provider), start_date: orNull(v.w_start), end_date: orNull(v.w_end),
      duration_months: num(v.w_months), coverage_details: orNull(v.w_coverage),
    },
    return_policy: {
      return_deadline: orNull(v.r_deadline), replacement_deadline: orNull(v.x_deadline),
      return_window_days: num(v.r_days), replacement_window_days: num(v.x_days), policy_text: orNull(v.r_text),
    },
  }
}

export function PurchaseForm({
  initial,
  draft,
  documentId,
  purchaseId,
  submitLabel,
  footer,
  onSaved,
}: {
  initial: FormValues
  draft?: Draft
  documentId?: string
  purchaseId?: string
  submitLabel: string
  footer?: ReactNode
  onSaved: (p: PurchaseDetail) => void
}) {
  const [v, setV] = useState(initial)
  const [skip, setSkip] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [errors, setErrors] = useState<Partial<Record<keyof FormValues, string>>>({})

  function set(key: keyof FormValues, value: string) {
    setErrors((e) => ({ ...e, [key]: undefined }))
    setV((old) => {
      const next = { ...old, [key]: value }
      // Dates that followed from the old inputs are cleared so the server works them out again.
      const followsStart = old.w_months && (old.w_start === old.purchase_date || !old.w_start)
      if (key === "purchase_date" && followsStart) {
        next.w_start = value
        next.w_end = ""
      }
      if ((key === "w_start" || key === "w_months") && next.w_months) next.w_end = ""
      if ((key === "purchase_date" && old.r_days) || (key === "r_days" && value)) next.r_deadline = ""
      if ((key === "purchase_date" && old.x_days) || (key === "x_days" && value)) next.x_deadline = ""
      return next
    })
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    const bad: typeof errors = {}
    if (!v.product_name.trim()) bad.product_name = "Enter what you bought"
    const price = v.purchase_price.replace(/,/g, "")
    if (price && !/^\d{1,11}(\.\d{1,2})?$/.test(price)) bad.purchase_price = "Use a number like 2499 or 2499.50"
    if (v.w_start && v.w_end && v.w_end < v.w_start) bad.w_end = "The warranty can't end before it starts"
    for (const k of ["r_deadline", "x_deadline"] as const)
      if (v[k] && v.purchase_date && v[k] < v.purchase_date) bad[k] = "This is before the purchase date"
    setErrors(bad)
    if (Object.values(bad).some(Boolean)) {
      toast.error("Check the highlighted fields.")
      return
    }
    setSaving(true)
    try {
      const body = { ...toBody(v), ...(documentId && { document_id: documentId }), ...(!purchaseId && { skip_reminders: skip }) }
      const saved = await api<PurchaseDetail>(purchaseId ? `/purchases/${purchaseId}` : "/purchases", {
        method: purchaseId ? "PATCH" : "POST",
        body,
      })
      onSaved(saved)
      void refreshAll()
    } catch (err) {
      toast.error(message(err))
      setSaving(false)
    }
  }

  const ev = (key: keyof FormValues, f?: ExtractedField) => draft && <Evidence field={f} edited={v[key] !== initial[key]} />
  const computed = (key: "warranty_end" | "return_deadline" | "replacement_deadline") => draft?.computed.notes[key]
  const auto = (why: string) => `Worked out from ${why} when you save`

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      <Panel title="Purchase">
        <div className="grid gap-5 p-5 sm:grid-cols-2">
          <Field label="Product" className="sm:col-span-2" error={errors.product_name} hint={ev("product_name", draft?.fields.product_name)}>
            {(p) => <Input {...p} value={v.product_name} maxLength={300} onChange={(e) => set("product_name", e.target.value)} />}
          </Field>
          <Field label="Merchant" hint={ev("merchant", draft?.fields.merchant)}>
            {(p) => <Input {...p} value={v.merchant} maxLength={200} onChange={(e) => set("merchant", e.target.value)} />}
          </Field>
          <Field label="Category" hint={ev("category", draft?.fields.category)}>
            {(p) => (
              <NativeSelect {...p} value={v.category} onChange={(e) => set("category", e.target.value)}>
                {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </NativeSelect>
            )}
          </Field>
          <Field label="Total paid" error={errors.purchase_price} hint={ev("purchase_price", draft?.fields.total_amount)}>
            {(p) => <Input {...p} inputMode="decimal" className="num" value={v.purchase_price} onChange={(e) => set("purchase_price", e.target.value)} />}
          </Field>
          <Field label="Currency" hint={ev("currency", draft?.fields.currency)}>
            {(p) => (
              <NativeSelect {...p} value={v.currency} onChange={(e) => set("currency", e.target.value)}>
                {[...new Set([v.currency, ...CURRENCIES])].map((c) => <option key={c}>{c}</option>)}
              </NativeSelect>
            )}
          </Field>
          <Field label="Purchase date" hint={ev("purchase_date", draft?.fields.purchase_date)}>
            {(p) => <Input {...p} type="date" value={v.purchase_date} onChange={(e) => set("purchase_date", e.target.value)} />}
          </Field>
          <Field label="Invoice number" hint={ev("invoice_number", draft?.fields.invoice_number)}>
            {(p) => <Input {...p} value={v.invoice_number} maxLength={120} onChange={(e) => set("invoice_number", e.target.value)} />}
          </Field>
        </div>
      </Panel>

      <Panel title="Warranty">
        <div className="grid gap-5 p-5 sm:grid-cols-2">
          <Field label="Length in months" hint={ev("w_months", draft?.policy.warranty_months)}>
            {(p) => <Input {...p} type="number" min={1} max={1200} value={v.w_months} onChange={(e) => set("w_months", e.target.value)} />}
          </Field>
          <Field label="Warranty from" hint={ev("w_provider", draft?.policy.warranty_provider)}>
            {(p) => <Input {...p} placeholder="Manufacturer or seller" maxLength={200} value={v.w_provider} onChange={(e) => set("w_provider", e.target.value)} />}
          </Field>
          <Field label="Starts">
            {(p) => <Input {...p} type="date" value={v.w_start} onChange={(e) => set("w_start", e.target.value)} />}
          </Field>
          <Field
            label="Ends"
            error={errors.w_end}
            hint={!v.w_end && v.w_months && (v.w_start || v.purchase_date) ? auto("the start date and length") : v.w_end === initial.w_end ? computed("warranty_end") : undefined}
          >
            {(p) => <Input {...p} type="date" value={v.w_end} onChange={(e) => set("w_end", e.target.value)} />}
          </Field>
          <Field label="What it covers" className="sm:col-span-2" hint={ev("w_coverage", draft?.policy.coverage)}>
            {(p) => <Textarea {...p} rows={2} maxLength={5000} value={v.w_coverage} onChange={(e) => set("w_coverage", e.target.value)} />}
          </Field>
        </div>
      </Panel>

      <Panel title="Returns and replacement">
        <div className="grid gap-5 p-5 sm:grid-cols-2">
          <Field label="Return window in days" hint={ev("r_days", draft?.policy.return_window_days)}>
            {(p) => <Input {...p} type="number" min={1} max={730} value={v.r_days} onChange={(e) => set("r_days", e.target.value)} />}
          </Field>
          <Field
            label="Return by"
            error={errors.r_deadline}
            hint={!v.r_deadline && v.r_days && v.purchase_date ? auto("the purchase date and window") : v.r_deadline === initial.r_deadline ? computed("return_deadline") : undefined}
          >
            {(p) => <Input {...p} type="date" value={v.r_deadline} onChange={(e) => set("r_deadline", e.target.value)} />}
          </Field>
          <Field label="Replacement window in days" hint={ev("x_days", draft?.policy.replacement_window_days)}>
            {(p) => <Input {...p} type="number" min={1} max={730} value={v.x_days} onChange={(e) => set("x_days", e.target.value)} />}
          </Field>
          <Field
            label="Replace by"
            error={errors.x_deadline}
            hint={!v.x_deadline && v.x_days && v.purchase_date ? auto("the purchase date and window") : v.x_deadline === initial.x_deadline ? computed("replacement_deadline") : undefined}
          >
            {(p) => <Input {...p} type="date" value={v.x_deadline} onChange={(e) => set("x_deadline", e.target.value)} />}
          </Field>
          <Field label="Policy wording" className="sm:col-span-2">
            {(p) => <Textarea {...p} rows={2} maxLength={5000} value={v.r_text} onChange={(e) => set("r_text", e.target.value)} />}
          </Field>
        </div>
      </Panel>

      <Panel title="Upkeep and notes">
        <div className="grid gap-5 p-5 sm:grid-cols-2">
          <Field label="Service every (months)" hint={ev("maintenance", draft?.policy.maintenance_interval_months)}>
            {(p) => <Input {...p} type="number" min={1} max={120} value={v.maintenance} onChange={(e) => set("maintenance", e.target.value)} />}
          </Field>
          <Field label="Notes" className="sm:col-span-2">
            {(p) => <Textarea {...p} rows={2} maxLength={2000} value={v.notes} onChange={(e) => set("notes", e.target.value)} />}
          </Field>
        </div>
      </Panel>

      {draft && draft.suggestions.length > 0 && (
        <Panel title="Reminders to create">
          <ul className="divide-y divide-border">
            {draft.suggestions.map((s) => (
              <li key={s.reminder_type}>
                <label className="flex cursor-pointer items-start gap-3 px-5 py-3.5">
                  <input
                    type="checkbox"
                    className="mt-0.5 size-4 accent-[#69D7A4]"
                    checked={!skip.includes(s.reminder_type)}
                    onChange={(e) => setSkip((l) => (e.target.checked ? l.filter((x) => x !== s.reminder_type) : [...l, s.reminder_type]))}
                  />
                  <span className="min-w-0 flex-1 text-sm">
                    {REMINDER_LABELS[s.reminder_type as ReminderType]}
                    <span className="block text-[13px] text-muted-foreground">{s.reason}</span>
                  </span>
                  <span className="num text-[13px] text-muted-foreground">{day(s.due_date)}</span>
                </label>
              </li>
            ))}
          </ul>
          <p className="border-t border-border px-5 py-3 text-xs text-muted-foreground">Dates follow the details you confirm above.</p>
        </Panel>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        {footer}
        <Button type="submit" size="lg" disabled={saving}>
          {saving ? "Saving…" : submitLabel}
        </Button>
      </div>
    </form>
  )
}

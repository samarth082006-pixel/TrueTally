"use client"

import { Archive, ArrowLeft, FileUp, MessageSquareText, Pencil, RotateCcw, Trash2, Undo2 } from "lucide-react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { useRef, useState, type ReactNode } from "react"
import { toast } from "sonner"

import { CategoryIcon } from "@/components/purchases/category-icon"
import { DocumentViewer } from "@/components/purchases/document-viewer"
import { fromPurchase, PurchaseForm } from "@/components/purchases/purchase-form"
import { ReminderForm } from "@/components/reminders/reminder-form"
import { ReminderItem } from "@/components/reminders/reminder-item"
import { DemoTag, Tag, VerifiedTag, WarrantyTag } from "@/components/ui/badges"
import { Button } from "@/components/ui/button"
import { Confirm } from "@/components/ui/confirm"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState, PageHeader, Panel, Paper } from "@/components/ui/states"
import { refreshAll, useApi } from "@/hooks/use-api"
import { api, message, uploadDocument } from "@/lib/api"
import { ACCEPT } from "@/lib/constants"
import { dateTime, day, daysLeft, money } from "@/lib/format"
import type { Profile, PurchaseDetail } from "@/types"

function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="divide-y divide-border">
      {rows.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[9rem_1fr] gap-3 px-5 py-3 text-sm">
          <dt className="text-muted-foreground">{k}</dt>
          <dd className="num min-w-0 break-words">{v ?? <span className="text-muted-foreground">Not recorded</span>}</dd>
        </div>
      ))}
    </dl>
  )
}

export default function PurchasePage() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()
  const [editing, setEditing] = useState(false)
  const [docIndex, setDocIndex] = useState(0)
  const [uploading, setUploading] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const { data: p, error, mutate } = useApi<PurchaseDetail>(`/purchases/${id}`)
  const { data: profile } = useApi<Profile>("/profile")

  if (error && !p)
    return (
      <div className="space-y-4">
        <ErrorState message={error.status === 404 || error.status === 422 ? "This purchase doesn't exist or isn't yours." : error.message} retry={error.status === 404 ? undefined : () => mutate()} />
        <Button asChild variant="outline"><Link href="/app/purchases"><ArrowLeft /> My purchases</Link></Button>
      </div>
    )
  if (!p) return <Skeleton className="h-[480px] w-full rounded-2xl" />

  async function setStatus(status: PurchaseDetail["status"], done: string) {
    try {
      await api(`/purchases/${id}`, { method: "PATCH", body: { status } })
      await refreshAll()
      toast.success(done)
    } catch (e) {
      toast.error(message(e))
    }
  }
  async function remove() {
    try {
      await api(`/purchases/${id}`, { method: "DELETE" })
      toast.success("Purchase deleted")
      router.push("/app/purchases")
      void refreshAll()
    } catch (e) {
      toast.error(message(e))
    }
  }
  async function attach(file?: File) {
    if (!file) return
    setUploading(true)
    try {
      await uploadDocument(file, { purchase_id: id }, () => {})
      await refreshAll()
      toast.success("Document added")
    } catch (e) {
      toast.error(message(e))
    }
    setUploading(false)
  }

  if (editing)
    return (
      <>
        <PageHeader title={`Edit ${p.product_name}`} />
        <PurchaseForm
          initial={fromPurchase(p)}
          purchaseId={p.id}
          submitLabel="Save changes"
          footer={<Button type="button" variant="ghost" size="lg" onClick={() => setEditing(false)}>Cancel</Button>}
          onSaved={() => {
            toast.success("Changes saved")
            setEditing(false)
          }}
        />
      </>
    )

  const w = p.warranty
  const r = p.return_policy
  const doc = p.documents[Math.min(docIndex, p.documents.length - 1)]
  return (
    <>
      <Link href="/app/purchases" className="mb-4 inline-flex items-center gap-1.5 text-[13px] text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-3.5" /> My purchases
      </Link>
      <div className="mb-7 flex flex-wrap items-start justify-between gap-5">
        <div className="flex min-w-0 gap-4">
          <CategoryIcon category={p.category} className="size-14 rounded-xl [&_svg]:size-6" />
          <div className="min-w-0">
            <h1 className="text-[26px] leading-tight font-semibold tracking-[-0.02em] text-balance">{p.product_name}</h1>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {p.status !== "active" && <Tag tone="warn">{p.status === "returned" ? "Returned" : "Archived"}</Tag>}
              <WarrantyTag p={p} />
              {p.is_demo && <DemoTag />}
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button asChild><Link href={`/app/claim?purchase=${p.id}`}><MessageSquareText /> Draft a claim</Link></Button>
          <Button variant="outline" onClick={() => setEditing(true)}><Pencil /> Edit</Button>
          {p.status === "active" ? (
            <>
              <Button variant="outline" onClick={() => setStatus("returned", "Marked as returned")}><Undo2 /> Mark returned</Button>
              <Button variant="outline" onClick={() => setStatus("archived", "Archived")}><Archive /> Archive</Button>
            </>
          ) : (
            <Button variant="outline" onClick={() => setStatus("active", "Moved back to active")}><RotateCcw /> Move to active</Button>
          )}
          <Confirm title={`Delete ${p.product_name}?`} action="Delete purchase" onConfirm={remove}
            trigger={<Button variant="ghost" size="icon" aria-label="Delete purchase"><Trash2 /></Button>}>
            This also deletes its documents, warranty, reminders and history. It can&apos;t be undone.
          </Confirm>
        </div>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-5">
          <Panel title="Overview">
            <Facts rows={[
              ["Paid", p.purchase_price !== null ? money(p.purchase_price, p.currency) : null],
              ["Purchased", p.purchase_date && day(p.purchase_date, "long")],
              ["Merchant", p.merchant], ["Category", p.category], ["Invoice number", p.invoice_number],
              ["Added", p.extraction_status === "user_confirmed" ? "From a document, confirmed by you" : "By hand"],
              ...(p.metadata.notes ? [["Notes", p.metadata.notes] as [string, ReactNode]] : []),
            ]} />
          </Panel>
          <Panel title="Warranty" action={w && <VerifiedTag v={w.verification_status} />}>
            {w ? (
              <>
                <Facts rows={[
                  ["Ends", w.end_date && <>{day(w.end_date, "long")} <span className="text-muted-foreground">({daysLeft(p.warranty_days_left!).toLowerCase()})</span></>],
                  ["Starts", w.start_date && day(w.start_date, "long")],
                  ["Length", w.duration_months && `${w.duration_months} months`], ["From", w.provider],
                ]} />
                {w.coverage_details && <div className="border-t border-border p-5"><Paper className="whitespace-pre-line">{w.coverage_details}</Paper></div>}
              </>
            ) : (
              <p className="px-5 py-6 text-sm text-muted-foreground">No warranty recorded. Edit this purchase to add one you can confirm.</p>
            )}
          </Panel>
          <Panel title="Returns and replacement" action={r && <VerifiedTag v={r.verification_status} />}>
            {r ? (
              <>
                <Facts rows={[
                  ["Return by", r.return_deadline && <>{day(r.return_deadline, "long")} <span className="text-muted-foreground">({daysLeft(p.return_days_left!).toLowerCase()})</span></>],
                  ["Replace by", r.replacement_deadline && <>{day(r.replacement_deadline, "long")} <span className="text-muted-foreground">({daysLeft(p.replacement_days_left!).toLowerCase()})</span></>],
                  ["Source", r.policy_source],
                ]} />
                {r.policy_text && <div className="border-t border-border p-5"><Paper className="whitespace-pre-line">{r.policy_text}</Paper></div>}
              </>
            ) : (
              <p className="px-5 py-6 text-sm text-muted-foreground">No return terms recorded.</p>
            )}
          </Panel>
          <Panel title="Reminders" action={<ReminderForm purchaseId={p.id} />}>
            {p.reminders.length ? (
              <ul className="divide-y divide-border">{p.reminders.map((x) => <ReminderItem key={x.id} r={x} />)}</ul>
            ) : (
              <p className="px-5 py-6 text-sm text-muted-foreground">No reminders. Add a warranty or return date, or set your own.</p>
            )}
          </Panel>
        </div>
        <div className="min-w-0 space-y-5">
          <Panel
            title="Original document"
            action={<Button variant="ghost" size="sm" disabled={uploading} onClick={() => input.current?.click()}><FileUp /> {uploading ? "Adding…" : "Add document"}</Button>}
          >
            <input ref={input} type="file" accept={ACCEPT} className="sr-only" tabIndex={-1} aria-label="Add a document"
              onChange={(e) => { void attach(e.target.files?.[0]); e.target.value = "" }} />
            <div className="p-5">
              {doc ? (
                <>
                  {p.documents.length > 1 && (
                    <div className="mb-4 flex flex-wrap gap-2">
                      {p.documents.map((d, i) => (
                        <Button key={d.id} size="sm" variant={d.id === doc.id ? "secondary" : "ghost"} aria-pressed={d.id === doc.id} onClick={() => setDocIndex(i)}>
                          Document {i + 1}
                        </Button>
                      ))}
                    </div>
                  )}
                  <DocumentViewer key={doc.id} id={doc.id} name={doc.file_name} />
                </>
              ) : (
                <p className="text-sm text-muted-foreground">No document stored. Add the invoice so it&apos;s ready if you need to claim.</p>
              )}
            </div>
          </Panel>
          <Panel title="Ask or get help">
            <div className="flex flex-col gap-2 p-5">
              {[`Is my ${p.product_name} still under warranty?`, `Can I still return my ${p.product_name}?`].map((q) => (
                <Button key={q} asChild variant="outline" className="h-auto justify-start py-2.5 text-left whitespace-normal">
                  <Link href={`/app/search?q=${encodeURIComponent(q)}`}>{q}</Link>
                </Button>
              ))}
            </div>
          </Panel>
          <Panel title="History">
            <ol className="space-y-4 p-5">
              {p.events.map((e) => (
                <li key={e.id} className="border-l-2 border-border pl-4 text-sm">
                  {e.description}
                  <span className="block text-xs text-muted-foreground">{dateTime(e.event_date, profile?.timezone)}</span>
                </li>
              ))}
            </ol>
          </Panel>
        </div>
      </div>
    </>
  )
}

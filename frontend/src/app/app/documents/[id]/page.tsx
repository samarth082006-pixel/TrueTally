"use client"

import { AlertTriangle, Check, LoaderCircle } from "lucide-react"
import Link from "next/link"
import { useParams, useRouter, useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"
import { toast } from "sonner"

import { DocumentViewer } from "@/components/purchases/document-viewer"
import { emptyForm, fromDraft, PurchaseForm } from "@/components/purchases/purchase-form"
import { Button } from "@/components/ui/button"
import { Confirm } from "@/components/ui/confirm"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState, PageHeader, Panel } from "@/components/ui/states"
import { refreshAll, useApi } from "@/hooks/use-api"
import { api, message } from "@/lib/api"
import { cn } from "@/lib/utils"
import type { DocStatus, DocumentRecord, PurchaseDetail, Profile } from "@/types"

const STEPS: { key: DocStatus; label: string }[] = [
  { key: "reading", label: "Reading the text" },
  { key: "extracting", label: "Finding purchase details" },
  { key: "checking_policies", label: "Checking warranty and return terms" },
  { key: "planning", label: "Working out deadlines" },
]
const BUSY = STEPS.map((s) => s.key)

function Processing({ status }: { status: DocStatus }) {
  const at = BUSY.indexOf(status)
  return (
    <Panel>
      <ol className="space-y-4 p-6" aria-live="polite">
        {STEPS.map((s, i) => (
          <li key={s.key} className={cn("flex items-center gap-3 text-sm", i > at && "text-muted-foreground")}>
            {i < at ? <Check className="size-4 text-primary" /> : i === at ? <LoaderCircle className="size-4 animate-spin text-primary" /> : <span className="size-4 rounded-full border border-white/20" />}
            {s.label}
          </li>
        ))}
      </ol>
      <p className="border-t border-border px-6 py-4 text-[13px] text-muted-foreground">
        The first document after a quiet spell can take up to a minute. You can leave this page and come back.
      </p>
    </Panel>
  )
}

function Review() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()
  const [byHand, setByHand] = useState(false)
  // Between asking for analysis and the server reporting it has begun. Gives up after 15 seconds.
  const [starting, setStarting] = useState(useSearchParams().get("started") === "1")
  useEffect(() => {
    if (!starting) return
    const t = setTimeout(() => setStarting(false), 15_000)
    return () => clearTimeout(t)
  }, [starting])
  const { data: profile } = useApi<Profile>("/profile")
  const { data: doc, error, mutate } = useApi<DocumentRecord>(`/documents/${id}`, {
    refreshInterval: (d) => (d && (starting || BUSY.includes(d.processing_status)) ? 1200 : 0),
  })
  const status = doc?.processing_status
  const purchaseId = doc?.purchase_id

  useEffect(() => {
    if (purchaseId) router.replace(`/app/purchases/${purchaseId}`)
  }, [purchaseId, router])

  async function analyze() {
    setStarting(true)
    try {
      await api(`/documents/${id}/analyze`, { method: "POST" })
    } catch (e) {
      toast.error(message(e))
    }
    setStarting(false)
    await mutate()
  }
  async function discard() {
    try {
      await api(`/documents/${id}`, { method: "DELETE" })
      router.push("/app/add")
      void refreshAll()
    } catch (e) {
      toast.error(message(e))
    }
  }
  function saved(p: PurchaseDetail) {
    const n = p.reminders.length
    toast.success(n ? `Purchase saved with ${n} ${n === 1 ? "reminder" : "reminders"}` : "Purchase saved")
    router.push(`/app/purchases/${p.id}`)
  }

  if (error && !doc) return <ErrorState message={error.message} retry={() => mutate()} />
  if (!doc || !profile || purchaseId) return <Skeleton className="h-96 w-full rounded-2xl" />

  const draft = doc.draft
  const discardButton = (
    <Confirm title="Discard this document?" action="Discard document" trigger={<Button type="button" variant="ghost" size="lg">Discard</Button>} onConfirm={discard}>
      The uploaded file and anything read from it will be deleted.
    </Confirm>
  )
  const showForm = (status === "ready" && draft) || byHand

  return (
    <>
      <PageHeader title={showForm ? "Review before saving" : status === "failed" ? "This document couldn't be read" : "Reading your document"}>
        {showForm && draft
          ? "Nothing is saved until you confirm. The slips show the words each value came from."
          : showForm
            ? "Enter the details from your document. The file stays attached."
            : status === "failed"
              ? "The file is stored safely. Try reading it again, or enter the details yourself."
              : "This usually takes a few seconds."}
      </PageHeader>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1fr)]">
        <div className="min-w-0 lg:sticky lg:top-6">
          <DocumentViewer id={doc.id} name={doc.file_name} />
          {doc.extracted_text && (
            <details className="mt-4 rounded-xl border border-border px-4 py-3 text-sm">
              <summary className="cursor-pointer text-muted-foreground">Text read from this document ({doc.ocr_engine})</summary>
              <pre className="mt-3 max-h-72 overflow-auto text-xs leading-relaxed whitespace-pre-wrap text-muted-foreground">{doc.extracted_text}</pre>
            </details>
          )}
        </div>
        <div className="min-w-0 space-y-5">
          {showForm ? (
            <>
              {draft && !byHand && (
                <>
                  {draft.engines.extraction === "rules" && (
                    <p className="rounded-xl border border-border px-4 py-3 text-[13px] text-muted-foreground">
                      The AI model wasn&apos;t available, so these details were read with pattern matching. Check them closely.
                    </p>
                  )}
                  {[...draft.warnings, ...draft.ambiguities].length > 0 && (
                    <ul className="space-y-2 rounded-xl border border-warning/30 bg-warning/6 px-4 py-3">
                      {[...draft.warnings, ...draft.ambiguities].map((w) => (
                        <li key={w} className="flex gap-2.5 text-sm"><AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" /> {w}</li>
                      ))}
                    </ul>
                  )}
                  {draft.duplicate && (
                    <p className="text-sm text-muted-foreground">
                      Already saved? <Link className="text-primary hover:underline" href={`/app/purchases/${draft.duplicate.id}`}>Open {draft.duplicate.product_name}</Link>
                    </p>
                  )}
                </>
              )}
              <PurchaseForm
                key={byHand ? "hand" : "draft"}
                initial={draft && !byHand ? fromDraft(draft, profile.currency) : emptyForm(profile.currency)}
                draft={byHand ? undefined : (draft ?? undefined)}
                documentId={doc.id}
                submitLabel="Confirm and save"
                footer={discardButton}
                onSaved={saved}
              />
            </>
          ) : (status === "failed" || status === "uploaded") && !starting ? (
            <Panel>
              <div className="space-y-5 p-6">
                <p role="alert" className="text-sm">{doc.error_message ?? "This document hasn't been read yet."}</p>
                <div className="flex flex-wrap gap-2">
                  <Button onClick={analyze}>{status === "failed" ? "Read it again" : "Read document"}</Button>
                  <Button variant="outline" onClick={() => setByHand(true)}>Enter details by hand</Button>
                  {discardButton}
                </div>
              </div>
            </Panel>
          ) : (
            <Processing status={doc.processing_status} />
          )}
        </div>
      </div>
    </>
  )
}

export default function Page() {
  return <Suspense><Review /></Suspense>
}

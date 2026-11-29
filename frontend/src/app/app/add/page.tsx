"use client"

import { Camera, FileText, FileUp, PencilLine, Trash2 } from "lucide-react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useRef, useState } from "react"
import { toast } from "sonner"

import { emptyForm, PurchaseForm } from "@/components/purchases/purchase-form"
import { Tag } from "@/components/ui/badges"
import { Button } from "@/components/ui/button"
import { Confirm } from "@/components/ui/confirm"
import { Progress } from "@/components/ui/progress"
import { PageHeader, Panel } from "@/components/ui/states"
import { refreshAll, useApi } from "@/hooks/use-api"
import { api, message, uploadDocument } from "@/lib/api"
import { ACCEPT, MAX_MB } from "@/lib/constants"
import { dateTime } from "@/lib/format"
import { cn } from "@/lib/utils"
import type { DocumentRecord, Profile } from "@/types"

const SAMPLES = [
  { href: "/samples/lumen-headphones-receipt.png", name: "lumen-headphones-receipt.png", label: "Printed receipt (image)" },
  { href: "/samples/aster-laptop-invoice.pdf", name: "aster-laptop-invoice.pdf", label: "Invoice (PDF)" },
]

function Add() {
  const router = useRouter()
  const manual = useSearchParams().get("manual") === "1"
  const { data: profile } = useApi<Profile>("/profile")
  const { data: drafts } = useApi<{ items: DocumentRecord[] }>("/documents")
  const [progress, setProgress] = useState<number | null>(null)
  const [over, setOver] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const cameraInput = useRef<HTMLInputElement>(null)

  async function send(file: File | undefined) {
    if (!file || progress !== null) return
    if (!/\.(jpe?g|png|pdf)$/i.test(file.name) && !["image/jpeg", "image/png", "application/pdf"].includes(file.type)) {
      toast.error("Upload a JPG, PNG or PDF file.")
      return
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      toast.error(`Files can be up to ${MAX_MB} MB.`)
      return
    }
    setProgress(0)
    try {
      const doc = await uploadDocument<DocumentRecord>(file, {}, setProgress)
      // Not awaited: some hosts answer only when reading finishes. The next page polls.
      api(`/documents/${doc.id}/analyze`, { method: "POST" }).catch((e) => toast.error(message(e)))
      router.push(`/app/documents/${doc.id}?started=1`)
    } catch (e) {
      toast.error(message(e))
      setProgress(null)
      void refreshAll()
    }
  }

  async function sample(s: (typeof SAMPLES)[number]) {
    const blob = await fetch(s.href).then((r) => (r.ok ? r.blob() : null)).catch(() => null)
    if (!blob) return toast.error("The sample couldn't be loaded. Try again.")
    await send(new File([blob], s.name, { type: blob.type }))
  }

  if (manual)
    return (
      <>
        <PageHeader title="Add a purchase by hand" actions={<Button asChild variant="outline"><Link href="/app/add"><FileUp /> Upload instead</Link></Button>}>
          Only the product name is required. Leave anything you don&apos;t know blank.
        </PageHeader>
        {profile && (
          <PurchaseForm
            initial={emptyForm(profile.currency)}
            submitLabel="Save purchase"
            onSaved={(p) => {
              toast.success("Purchase saved")
              router.push(`/app/purchases/${p.id}`)
            }}
          />
        )}
      </>
    )

  const busy = progress !== null
  return (
    <>
      <PageHeader title="Add a purchase" actions={<Button asChild variant="outline"><Link href="/app/add?manual=1"><PencilLine /> Enter by hand</Link></Button>}>
        Upload a receipt, invoice or order confirmation. You check everything before it is saved.
      </PageHeader>
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          void send(e.dataTransfer.files[0])
        }}
        className={cn(
          "flex min-h-72 flex-col items-center justify-center rounded-2xl border border-dashed border-white/20 px-6 py-12 text-center transition-colors",
          over && "border-primary bg-primary/6",
        )}
      >
        {busy ? (
          <div className="w-full max-w-xs" role="status">
            <p className="mb-3 text-sm">{progress < 1 ? `Uploading ${Math.round(progress * 100)}%` : "Storing your document securely"}</p>
            <Progress value={progress * 100} aria-label="Upload progress" />
          </div>
        ) : (
          <>
            <FileUp className="size-8 text-primary" strokeWidth={1.5} aria-hidden="true" />
            <p className="mt-4 text-base font-medium">Drop a document here</p>
            <p className="mt-1 text-sm text-muted-foreground">JPG, PNG or PDF, up to {MAX_MB} MB</p>
            <div className="mt-6 flex flex-wrap justify-center gap-2">
              <Button size="lg" onClick={() => fileInput.current?.click()}><FileText /> Choose file</Button>
              <Button size="lg" variant="outline" onClick={() => cameraInput.current?.click()}><Camera /> Take photo</Button>
            </div>
            <p className="mt-3 text-xs text-muted-foreground">On a computer, Take photo opens the file picker.</p>
          </>
        )}
        <input ref={fileInput} type="file" accept={ACCEPT} className="sr-only" tabIndex={-1} aria-label="Choose a document"
          onChange={(e) => { void send(e.target.files?.[0]); e.target.value = "" }} />
        <input ref={cameraInput} type="file" accept="image/jpeg,image/png" capture="environment" className="sr-only" tabIndex={-1} aria-label="Take a photo"
          onChange={(e) => { void send(e.target.files?.[0]); e.target.value = "" }} />
      </div>

      <p className="mt-5 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        No receipt to hand? Try a fictional sample:
        {SAMPLES.map((s) => <Button key={s.name} variant="outline" size="sm" disabled={busy} onClick={() => sample(s)}>{s.label}</Button>)}
      </p>

      {!!drafts?.items.length && (
        <Panel title="Waiting for your review" className="mt-8">
          <ul className="divide-y divide-border">
            {drafts.items.map((d) => (
              <li key={d.id} className="flex items-center gap-3 px-5 py-3">
                <Link href={`/app/documents/${d.id}`} className="min-w-0 flex-1 hover:underline">
                  <span className="block truncate text-sm">{d.file_name}</span>
                  <span className="text-xs text-muted-foreground">{dateTime(d.created_at)}</span>
                </Link>
                <Tag tone={d.processing_status === "ready" ? "good" : d.processing_status === "failed" ? "bad" : "mute"}>
                  {d.processing_status === "ready" ? "Ready to review" : d.processing_status === "failed" ? "Needs attention" : d.processing_status === "uploaded" ? "Not read yet" : "Reading"}
                </Tag>
                <Confirm
                  title="Discard this document?"
                  action="Discard document"
                  trigger={<Button variant="ghost" size="icon-sm" aria-label={`Discard ${d.file_name}`}><Trash2 /></Button>}
                  onConfirm={() => api(`/documents/${d.id}`, { method: "DELETE" }).then(refreshAll).catch((e) => toast.error(message(e)))}
                >
                  The uploaded file will be deleted. Saved purchases aren&apos;t affected.
                </Confirm>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </>
  )
}

export default function Page() {
  return <Suspense><Add /></Suspense>
}

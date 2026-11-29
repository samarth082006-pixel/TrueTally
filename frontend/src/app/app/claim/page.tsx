"use client"

import { Check, CircleHelp, Copy, Download, LoaderCircle } from "lucide-react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Suspense, useState, type FormEvent } from "react"
import { toast } from "sonner"

import { Tag } from "@/components/ui/badges"
import { Button } from "@/components/ui/button"
import { Field, NativeSelect } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { ErrorState, PageHeader, Panel, Paper } from "@/components/ui/states"
import { Textarea } from "@/components/ui/textarea"
import { useApi } from "@/hooks/use-api"
import { api, message, openDocument } from "@/lib/api"
import type { ClaimResult, Purchase } from "@/types"

const STATUS = {
  confirmed: { tone: "good", text: "Dates confirmed" },
  "needs verification": { tone: "warn", text: "Needs verification" },
  expired: { tone: "bad", text: "Period has ended" },
} as const

function Claim() {
  const preset = useSearchParams().get("purchase") ?? ""
  const { data, error, mutate } = useApi<{ items: Purchase[] }>("/purchases?status=all&page_size=100")
  const [purchase, setPurchase] = useState(preset)
  const [kind, setKind] = useState("warranty")
  const [issue, setIssue] = useState("")
  const [busy, setBusy] = useState(false)
  const [claim, setClaim] = useState<ClaimResult | null>(null)
  const [subject, setSubject] = useState("")
  const [body, setBody] = useState("")

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      const r = await api<ClaimResult>("/ai/claim-draft", { method: "POST", body: { purchase_id: purchase, kind, issue: issue.trim() } })
      setClaim(r)
      setSubject(r.subject)
      setBody(r.body)
    } catch (err) {
      toast.error(message(err))
    }
    setBusy(false)
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`)
      toast.success("Message copied")
    } catch {
      toast.error("Your browser blocked copying. Select the text and copy it.")
    }
  }

  if (error && !data) return <ErrorState message={error.message} retry={() => mutate()} />
  return (
    <>
      <PageHeader title="Claim assistant">Prepares a message for you to check and send. TrueTally never contacts a seller.</PageHeader>
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <Panel>
          <form onSubmit={submit} className="space-y-5 p-5">
            <Field label="Purchase">
              {(p) => (
                <NativeSelect {...p} required value={purchase} onChange={(e) => { setPurchase(e.target.value); setClaim(null) }}>
                  <option value="" disabled>Choose a purchase</option>
                  {preset && !data?.items.some((x) => x.id === preset) && <option value={preset}>Selected purchase</option>}
                  {data?.items.map((x) => <option key={x.id} value={x.id}>{x.product_name}</option>)}
                </NativeSelect>
              )}
            </Field>
            <Field label="What you need">
              {(p) => (
                <NativeSelect {...p} value={kind} onChange={(e) => { setKind(e.target.value); setClaim(null) }}>
                  <option value="warranty">Warranty repair or replacement</option>
                  <option value="return">Return</option>
                  <option value="replacement">Replacement</option>
                  <option value="support">General support</option>
                </NativeSelect>
              )}
            </Field>
            <Field label="What went wrong" hint="Say when it started and what you have tried.">
              {(p) => <Textarea {...p} required minLength={5} maxLength={2000} rows={5} value={issue} onChange={(e) => setIssue(e.target.value)} />}
            </Field>
            <Button type="submit" className="w-full" disabled={busy || !purchase || issue.trim().length < 5}>
              {busy ? <><LoaderCircle className="animate-spin" /> Writing draft</> : claim ? "Write a new draft" : "Write draft"}
            </Button>
            {data && !data.items.length && <p className="text-sm text-muted-foreground">You have no purchases yet. <Link className="text-primary hover:underline" href="/app/add">Add one</Link></p>}
          </form>
        </Panel>
        {claim ? (
          <div className="min-w-0 space-y-5">
            <Panel title="Draft message" action={<Button size="sm" onClick={copy}><Copy /> Copy</Button>}>
              <div className="space-y-4 p-5">
                <Field label="Subject">{(p) => <Input {...p} value={subject} onChange={(e) => setSubject(e.target.value)} />}</Field>
                <Field label="Message" hint={claim.engine === "model" ? "Written by AI from the confirmed facts below." : "Built from a template using the confirmed facts below."}>
                  {(p) => <Textarea {...p} rows={16} value={body} onChange={(e) => setBody(e.target.value)} />}
                </Field>
              </div>
            </Panel>
            <Panel title="What this is based on" action={<Tag tone={STATUS[claim.facts.status].tone}>{STATUS[claim.facts.status].text}</Tag>}>
              <div className="grid gap-6 p-5 sm:grid-cols-2">
                <div>
                  <h3 className="mb-3 text-[13px] text-muted-foreground">Confirmed</h3>
                  <ul className="space-y-2.5 text-sm">
                    {claim.facts.confirmed.map((f) => (
                      <li key={f.label} className="flex gap-2.5">
                        <Check className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                        <span className="min-w-0 break-words">{f.label}: {f.value}{f.source && <span className="block text-xs text-muted-foreground">{f.source}</span>}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 className="mb-3 text-[13px] text-muted-foreground">Still to verify</h3>
                  <ul className="space-y-2.5 text-sm">
                    {claim.facts.needs_verification.map((f) => (
                      <li key={f} className="flex gap-2.5"><CircleHelp className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" /> {f}</li>
                    ))}
                  </ul>
                </div>
              </div>
              {claim.facts.evidence.map((e) => (
                <div key={e.label} className="border-t border-border p-5">
                  <p className="mb-2 text-[13px] text-muted-foreground">{e.label}</p>
                  <Paper className="whitespace-pre-line">{e.text}</Paper>
                </div>
              ))}
              {claim.documents.length > 0 && (
                <div className="flex flex-wrap gap-2 border-t border-border p-5">
                  {claim.documents.map((d) => (
                    <Button key={d.id} variant="outline" size="sm" onClick={() => openDocument(d.id, true).catch((e) => toast.error(message(e)))}><Download /> {d.file_name}</Button>
                  ))}
                </div>
              )}
            </Panel>
          </div>
        ) : (
          <p className="rounded-2xl border border-dashed border-white/15 px-6 py-16 text-center text-sm text-muted-foreground">
            Your draft appears here, with what&apos;s confirmed and what still needs checking.
          </p>
        )}
      </div>
    </>
  )
}

export default function Page() {
  return <Suspense><Claim /></Suspense>
}

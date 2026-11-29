"use client"

import { ArrowUp, LoaderCircle, Sparkles } from "lucide-react"
import { useSearchParams } from "next/navigation"
import { Suspense, useCallback, useEffect, useRef, useState } from "react"

import { PurchaseRow } from "@/components/purchases/purchase-row"
import { ReminderItem } from "@/components/reminders/reminder-item"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ErrorState, PageHeader, Panel } from "@/components/ui/states"
import { api, message } from "@/lib/api"
import { day, money, plural } from "@/lib/format"
import type { SearchResult } from "@/types"

const EXAMPLES = [
  "Which of my warranties expire next month?",
  "Find my laptop invoice",
  "How much did I spend on electronics?",
  "Which products are still within their return period?",
  "Which headphones did I buy this year?",
  "What renews in the next 30 days?",
]

interface Turn { id: number; question: string; result?: SearchResult; error?: string }

function Answer({ r }: { r: SearchResult }) {
  return (
    <div className="space-y-4">
      <p className="max-w-[70ch] text-[15px] leading-relaxed">{r.answer}</p>
      {r.purchases.length > 0 && (
        <Panel>
          <div className="divide-y divide-border">
            {r.purchases.map((p) => (
              <PurchaseRow key={p.id} p={p}><p className="mt-2 text-[13px] text-muted-foreground">On record: {p.evidence}.</p></PurchaseRow>
            ))}
          </div>
        </Panel>
      )}
      {r.subscriptions.length > 0 && (
        <Panel>
          <ul className="divide-y divide-border">
            {r.subscriptions.map((s) => (
              <li key={s.id} className="flex justify-between gap-4 px-5 py-3.5 text-sm">
                <span>{s.service_name}<span className="block text-[13px] text-muted-foreground">Renews {day(s.next_renewal)}</span></span>
                <span className="num">{money(s.amount, s.currency)}</span>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      {r.reminders.length > 0 && <Panel><ul className="divide-y divide-border">{r.reminders.map((x) => <ReminderItem key={x.id} r={x} compact />)}</ul></Panel>}
      <p className="text-xs text-muted-foreground">
        {r.total_matches > 0 ? `${plural(r.total_matches, "matching record")} from your vault. ` : ""}
        {r.engine === "model" ? "Question read by AI, answer written from your records." : "Question read by pattern matching, answer written from your records."}
      </p>
    </div>
  )
}

function Search() {
  const initial = useSearchParams().get("q")
  const [turns, setTurns] = useState<Turn[]>([])
  const [q, setQ] = useState("")
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const asked = useRef<string | null>(null)

  const ask = useCallback(async (question: string) => {
    const id = Date.now()
    setTurns((t) => [...t, { id, question }])
    setQ("")
    setBusy(true)
    let patch: Partial<Turn>
    try {
      patch = { result: await api<SearchResult>("/ai/search", { method: "POST", body: { question } }) }
    } catch (e) {
      patch = { error: message(e) }
    }
    setTurns((t) => t.map((x) => (x.id === id ? { ...x, ...patch } : x)))
    setBusy(false)
  }, [])

  useEffect(() => {
    if (initial && initial.trim().length > 1 && asked.current !== initial) {
      asked.current = initial
       
      void ask(initial.trim().slice(0, 500))
    }
  }, [initial, ask])
  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" })
  }, [turns])

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Purchase Time Machine">Ask about anything you&apos;ve saved. Answers come only from your own records.</PageHeader>
      <div aria-live="polite" className="space-y-9">
        {turns.map((t) => (
          <article key={t.id} className="space-y-4">
            <h2 className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-secondary px-4 py-2.5 text-[15px]">{t.question}</h2>
            {t.result ? <Answer r={t.result} /> : t.error ? (
              <ErrorState message={t.error} retry={() => { setTurns((x) => x.filter((y) => y.id !== t.id)); void ask(t.question) }} />
            ) : (
              <p className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin text-primary" /> Looking through your records</p>
            )}
          </article>
        ))}
      </div>
      {!turns.length && (
        <div className="grid gap-2 sm:grid-cols-2">
          {EXAMPLES.map((e) => (
            <button key={e} type="button" onClick={() => ask(e)} className="flex items-start gap-3 rounded-xl border border-border px-4 py-3.5 text-left text-sm transition-colors hover:bg-card">
              <Sparkles className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" /> {e}
            </button>
          ))}
        </div>
      )}
      <form
        className="sticky bottom-20 z-10 mt-8 lg:bottom-6"
        onSubmit={(e) => {
          e.preventDefault()
          if (q.trim().length > 1 && !busy) void ask(q.trim())
        }}
      >
        <div className="relative rounded-xl bg-popover shadow-[0_0_0_12px_var(--background)]">
          <Input aria-label="Ask about your purchases" placeholder="Ask about your purchases" className="h-13 pr-14 pl-4 text-base md:text-[15px]" maxLength={500} value={q} onChange={(e) => setQ(e.target.value)} />
          <Button type="submit" size="icon" className="absolute top-1.5 right-1.5" aria-label="Ask" disabled={busy || q.trim().length < 2}><ArrowUp /></Button>
        </div>
      </form>
      <div ref={end} className="scroll-mb-40" />
    </div>
  )
}

export default function Page() {
  return <Suspense><Search /></Suspense>
}

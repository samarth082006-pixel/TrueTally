"use client"

import { Plus, Search, Vault } from "lucide-react"
import Link from "next/link"
import { useEffect, useState } from "react"

import { PurchaseRow } from "@/components/purchases/purchase-row"
import { Button } from "@/components/ui/button"
import { NativeSelect } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { EmptyState, ErrorState, PageHeader, Panel, RowsSkeleton } from "@/components/ui/states"
import { useApi } from "@/hooks/use-api"
import { plural } from "@/lib/format"
import type { Purchase } from "@/types"

interface Page { items: Purchase[]; total: number; page: number; page_size: number }

export default function Purchases() {
  const [text, setText] = useState("")
  const [f, setF] = useState({ q: "", category: "", merchant: "", status: "active", sort: "date_desc", page: 1 })
  useEffect(() => {
    const t = setTimeout(() => setF((s) => (s.q === text.trim() ? s : { ...s, q: text.trim(), page: 1 })), 300)
    return () => clearTimeout(t)
  }, [text])

  const params = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "").map(([k, v]) => [k, String(v)]))
  const { data, error, mutate, isLoading } = useApi<Page>(`/purchases?${params}`, { keepPreviousData: true })
  const { data: facets } = useApi<{ categories: string[]; merchants: string[] }>("/purchases/facets")
  const set = (patch: Partial<typeof f>) => setF((s) => ({ ...s, page: 1, ...patch }))
  const filtered = Boolean(f.q || f.category || f.merchant || f.status !== "active")
  const pages = data ? Math.ceil(data.total / data.page_size) : 1

  return (
    <>
      <PageHeader title="My purchases" actions={<Button asChild><Link href="/app/add"><Plus /> Add purchase</Link></Button>}>
        {data ? plural(data.total, "purchase") : " "}
      </PageHeader>
      <div className="mb-4 grid grid-cols-2 gap-2 lg:grid-cols-[1fr_repeat(4,auto)]">
        <div className="relative col-span-2 lg:col-span-1">
          <Search className="pointer-events-none absolute top-3 left-3 size-4 text-muted-foreground" aria-hidden="true" />
          <Input type="search" aria-label="Search purchases" placeholder="Search product, merchant or invoice" className="pl-9" maxLength={120} value={text} onChange={(e) => setText(e.target.value)} />
        </div>
        <NativeSelect aria-label="Category" value={f.category} onChange={(e) => set({ category: e.target.value })}>
          <option value="">All categories</option>
          {facets?.categories.map((c) => <option key={c}>{c}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Merchant" className="lg:max-w-44" value={f.merchant} onChange={(e) => set({ merchant: e.target.value })}>
          <option value="">All merchants</option>
          {facets?.merchants.map((c) => <option key={c}>{c}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Status" value={f.status} onChange={(e) => set({ status: e.target.value })}>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
          <option value="returned">Returned</option>
          <option value="all">All</option>
        </NativeSelect>
        <NativeSelect aria-label="Sort" value={f.sort} onChange={(e) => set({ sort: e.target.value })}>
          <option value="date_desc">Newest first</option>
          <option value="date_asc">Oldest first</option>
          <option value="price_desc">Highest price</option>
          <option value="price_asc">Lowest price</option>
        </NativeSelect>
      </div>
      {error && !data ? (
        <ErrorState message={error.message} retry={() => mutate()} />
      ) : (
        <Panel>
          {!data || isLoading ? (
            <RowsSkeleton rows={6} />
          ) : data.items.length ? (
            <div className="divide-y divide-border">{data.items.map((p) => <PurchaseRow key={p.id} p={p} />)}</div>
          ) : filtered ? (
            <EmptyState icon={Search} title="No matches" action={<Button variant="outline" onClick={() => { setText(""); set({ q: "", category: "", merchant: "", status: "active" }) }}>Clear filters</Button>}>
              No purchases fit this search and these filters.
            </EmptyState>
          ) : (
            <EmptyState icon={Vault} title="Your vault is empty" action={<Button asChild><Link href="/app/add"><Plus /> Add purchase</Link></Button>}>
              Upload a receipt or enter a purchase by hand.
            </EmptyState>
          )}
        </Panel>
      )}
      {pages > 1 && (
        <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
          <Button variant="outline" size="sm" disabled={f.page <= 1} onClick={() => setF({ ...f, page: f.page - 1 })}>Previous</Button>
          <span className="num">Page {f.page} of {pages}</span>
          <Button variant="outline" size="sm" disabled={f.page >= pages} onClick={() => setF({ ...f, page: f.page + 1 })}>Next</Button>
        </div>
      )}
    </>
  )
}

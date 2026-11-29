"use client"

import { Download, ExternalLink } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/ui/states"
import { Skeleton } from "@/components/ui/skeleton"
import { useApi } from "@/hooks/use-api"
import { message, openDocument } from "@/lib/api"

export function DocumentViewer({ id, name }: { id: string; name: string }) {
  // Links expire after five minutes, so don't reuse a stale one.
  const { data, error, mutate } = useApi<{ url: string; mime_type: string }>(`/documents/${id}/url`, {
    revalidateOnFocus: false,
    refreshInterval: 240_000,
  })
  const open = (download: boolean) => openDocument(id, download).catch((e) => toast.error(message(e)))
  return (
    <div>
      <div className="mb-3 flex items-center justify-between gap-3">
        <p className="truncate text-[13px] text-muted-foreground" title={name}>
          {name}
        </p>
        <div className="flex shrink-0 gap-1">
          <Button variant="ghost" size="icon-sm" aria-label={`Open ${name} in a new tab`} onClick={() => open(false)}>
            <ExternalLink />
          </Button>
          <Button variant="ghost" size="icon-sm" aria-label={`Download ${name}`} onClick={() => open(true)}>
            <Download />
          </Button>
        </div>
      </div>
      {error ? (
        <ErrorState message={error.message} retry={() => mutate()} />
      ) : !data ? (
        <Skeleton className="h-96 w-full rounded-lg" />
      ) : data.mime_type === "application/pdf" ? (
        <object data={data.url} type="application/pdf" aria-label={name} className="h-[68vh] w-full rounded-lg bg-white">
          <p className="p-6 text-sm text-neutral-700">This browser can&apos;t show PDFs here. Use the open button above.</p>
        </object>
      ) : (
        // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL
        <img src={data.url} alt={`Uploaded document ${name}`} className="max-h-[75vh] w-full rounded-lg bg-white object-contain" />
      )}
    </div>
  )
}

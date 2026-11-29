"use client"

import { useEffect, useRef, useState } from "react"

import { Skeleton } from "@/components/ui/skeleton"

/** Draws the PDF itself: phone browsers can't embed one, and desktop viewers vary. */
export function PdfPages({ url, name }: { url: string; name: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading")

  useEffect(() => {
    let stopped = false
    let close = () => {}
    async function draw() {
      const pdfjs = await import("pdfjs-dist")
      pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString()
      const task = pdfjs.getDocument({ url })
      close = () => void task.destroy()
      const pdf = await task.promise
      const pages: HTMLCanvasElement[] = []
      for (let n = 1; n <= pdf.numPages && !stopped; n++) {
        const page = await pdf.getPage(n)
        const width = (box.current?.clientWidth || 600) * Math.min(window.devicePixelRatio || 1, 2)
        const viewport = page.getViewport({ scale: width / page.getViewport({ scale: 1 }).width })
        const canvas = document.createElement("canvas")
        canvas.width = viewport.width
        canvas.height = viewport.height
        canvas.className = "mb-2 w-full rounded-lg bg-white last:mb-0"
        canvas.setAttribute("role", "img")
        canvas.setAttribute("aria-label", `${name}, page ${n} of ${pdf.numPages}`)
        await page.render({ canvas, viewport }).promise
        pages.push(canvas)
      }
      if (stopped) return
      box.current?.replaceChildren(...pages)
      setState("ready")
    }
    draw().catch(() => !stopped && setState("failed"))
    return () => {
      stopped = true
      close()
    }
  }, [url, name])

  return (
    <div className="max-h-[75vh] overflow-auto rounded-lg">
      {state === "loading" && <Skeleton className="h-96 w-full rounded-lg" />}
      {state === "failed" && <p className="rounded-lg border border-border p-6 text-sm text-muted-foreground">The preview couldn&apos;t be drawn. Use the open button above.</p>}
      <div ref={box} />
    </div>
  )
}

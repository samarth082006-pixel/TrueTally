"use client"

import { motion, useReducedMotion } from "framer-motion"
import { useState } from "react"

import { cn } from "@/lib/utils"

/** The product in one gesture: touch a fact, see the words it came from. */
const LINES = [
  { id: "merchant", text: "SOUNDHAUS AUDIO", className: "text-center font-semibold text-[15px]" },
  { id: null, text: "12 Canal Street, Brightwater", className: "text-center" },
  { id: "invoice", text: "Invoice No: SH-7731", className: "mt-4" },
  { id: "date", text: "Invoice Date: 22 Nov 2026" },
  { id: "product", text: "Lumen Wireless Headphones", right: "2,117.80", className: "mt-4 border-t border-dashed border-black/25 pt-3" },
  { id: null, text: "GST 18%", right: "381.20" },
  { id: "total", text: "Grand Total", right: "Rs. 2,499.00", className: "font-semibold border-t border-dashed border-black/25 pt-2 mt-2" },
  { id: "return", text: "Return within 10 days of purchase in original packaging.", className: "mt-4" },
  { id: "warranty", text: "12 months manufacturer warranty." },
]
const FACTS = [
  { id: "product", label: "Product", value: "Lumen Wireless Headphones" },
  { id: "total", label: "Paid", value: "₹2,499" },
  { id: "date", label: "Purchased", value: "22 Nov 2026" },
  { id: "return", label: "Return by", value: "2 Dec 2026", tone: "text-warning" },
  { id: "warranty", label: "Warranty until", value: "22 Nov 2027", tone: "text-primary" },
]

export function ReceiptDemo() {
  const [on, setOn] = useState("return")
  const still = useReducedMotion()
  return (
    <div className="grid items-center gap-6 sm:grid-cols-[minmax(0,1fr)_minmax(0,0.95fr)] sm:gap-0">
      <motion.div
        initial={still ? false : { y: -24, rotate: -4, opacity: 0 }}
        animate={{ y: 0, rotate: -1.5, opacity: 1 }}
        transition={{ duration: 0.7, ease: [0.2, 0.8, 0.2, 1] }}
        className="torn relative bg-[#E9EEEA] px-5 pt-6 pb-9 text-[12.5px] leading-[1.75] text-[#1D2622] sm:px-6"
      >
        {LINES.map((l) => (
          <div key={l.text} className={l.className}>
            <span
              className={cn(
                "flex justify-between gap-3 rounded-[2px] px-1 transition-colors duration-200",
                l.className?.includes("text-center") && "justify-center",
                l.id && l.id === on && "bg-[#69D7A4]",
              )}
            >
              <span>{l.text}</span>
              {l.right && <span className="num">{l.right}</span>}
            </span>
          </div>
        ))}
      </motion.div>
      <div className="relative z-10 rounded-2xl border border-border bg-card shadow-2xl shadow-black/40 sm:-ml-6">
        <p className="border-b border-border px-5 py-3 text-[13px] text-muted-foreground">What TrueTally remembers</p>
        <ul>
          {FACTS.map((f) => (
            <li key={f.id}>
              <button
                type="button"
                aria-pressed={on === f.id}
                onMouseEnter={() => setOn(f.id)}
                onFocus={() => setOn(f.id)}
                onClick={() => setOn(f.id)}
                className={cn(
                  "flex w-full items-baseline justify-between gap-4 border-b border-border px-5 py-3 text-left text-sm transition-colors last:border-0",
                  on === f.id && "bg-white/5",
                )}
              >
                <span className="shrink-0 text-muted-foreground">{f.label}</span>
                <span className={cn("num text-right font-medium", f.tone)}>{f.value}</span>
              </button>
            </li>
          ))}
        </ul>
        <p className="border-t border-border px-5 py-3 text-xs text-muted-foreground">Fictional receipt. Pick a fact to see its evidence.</p>
      </div>
    </div>
  )
}

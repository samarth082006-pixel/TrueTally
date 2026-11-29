import { cn } from "@/lib/utils"

/** A receipt whose torn edge doubles as a tally. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-7", className)} aria-hidden="true">
      <path
        d="M6 4.5A2.5 2.5 0 0 1 8.5 2h15A2.5 2.5 0 0 1 26 4.5V29l-3.33-2.5L19.33 29 16 26.5 12.67 29l-3.34-2.5L6 29Z"
        fill="#69D7A4"
      />
      <path d="m11 13.2 3.6 3.6L21.2 10" fill="none" stroke="#101215" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 text-[17px] font-semibold tracking-tight text-foreground", className)}>
      <LogoMark />
      TrueTally
    </span>
  )
}

import { BellRing, CreditCard, FileLock2, MessageSquareText, ScanLine, Sparkles, UserCheck, Vault } from "lucide-react"
import Link from "next/link"

import { ReceiptDemo } from "@/components/landing/receipt-demo"
import { Logo } from "@/components/layout/logo"
import { Tag } from "@/components/ui/badges"
import { Button } from "@/components/ui/button"

const STEPS = [
  { title: "Upload the receipt", body: "A photo, a PDF invoice or an order confirmation. Use your phone camera or drop in a file." },
  { title: "Check what it found", body: "Every value sits next to the words it came from. Anything the document doesn't say stays blank." },
  { title: "Let it keep watch", body: "Once you confirm, return and warranty deadlines go on your radar, counted from the dates you approved." },
]

const FEATURES = [
  { icon: Vault, title: "Purchase vault", body: "Products, prices, invoices and warranties in one searchable place, with the original document attached." },
  { icon: BellRing, title: "Return radar", body: "Return, replacement, warranty, service and renewal dates on a timeline and a calendar." },
  { icon: MessageSquareText, title: "Claim assistant", body: "Drafts a support message from confirmed facts and tells you what still needs checking. You send it." },
  { icon: CreditCard, title: "Subscriptions", body: "Add what you pay for and see what renews next. No bank connection." },
]

const PRIVACY = [
  { icon: FileLock2, title: "Private by default", body: "Files sit in a private bucket. Database rules tie every row to the account that owns it." },
  { icon: UserCheck, title: "You confirm, always", body: "AI output is a draft. It becomes a record only when you save it." },
  { icon: ScanLine, title: "Dates by code, not by AI", body: "Deadlines are calculated from confirmed facts. A model never sets a due date." },
]

export default function Landing() {
  return (
    <>
      <header className="mx-auto flex max-w-[1180px] items-center justify-between px-5 py-5 sm:px-8">
        <Logo />
        <nav aria-label="Main" className="flex items-center gap-1 sm:gap-2">
          <Button asChild variant="ghost" className="hidden sm:inline-flex"><a href="#how">How it works</a></Button>
          <Button asChild variant="ghost"><Link href="/login">Log in</Link></Button>
          <Button asChild className="hidden sm:inline-flex"><Link href="/register">Create account</Link></Button>
        </nav>
      </header>

      <main>
        <section className="mx-auto grid max-w-[1180px] items-center gap-14 px-5 pt-10 pb-24 sm:px-8 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:pt-16 lg:pb-32">
          <div>
            <h1 className="text-[clamp(2.6rem,6vw,4.4rem)] leading-[0.98] font-semibold tracking-[-0.045em] text-balance">
              Your purchases deserve a memory.
            </h1>
            <p className="mt-6 max-w-[42ch] text-lg leading-relaxed text-muted-foreground">
              One intelligent place for every receipt, warranty, return deadline, and subscription.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Button asChild size="lg"><Link href="/register">Build your purchase vault</Link></Button>
              <Button asChild size="lg" variant="outline"><a href="#how">See how it works</a></Button>
            </div>
          </div>
          <ReceiptDemo />
        </section>

        <section id="how" className="scroll-mt-6 border-y border-border bg-sidebar">
          <div className="mx-auto max-w-[1180px] px-5 py-20 sm:px-8">
            <h2 className="max-w-[20ch] text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-4xl">From a crumpled receipt to a deadline you won&apos;t miss</h2>
            <ol className="mt-12 grid gap-10 md:grid-cols-3 md:gap-8">
              {STEPS.map((s, i) => (
                <li key={s.title} className="border-t border-white/20 pt-5">
                  <span className="num text-sm text-primary">{i + 1}</span>
                  <h3 className="mt-2 text-lg font-medium">{s.title}</h3>
                  <p className="mt-2 max-w-[38ch] text-[15px] leading-relaxed text-muted-foreground">{s.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="mx-auto grid max-w-[1180px] items-center gap-12 px-5 py-24 sm:px-8 lg:grid-cols-2">
          <div>
            <h2 className="text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-4xl">Ask your purchases a question</h2>
            <p className="mt-4 max-w-[46ch] text-[17px] leading-relaxed text-muted-foreground">
              Purchase Time Machine reads your question, looks through your own records and links to what it finds. If there&apos;s no match, it says so.
            </p>
          </div>
          <figure className="rounded-2xl border border-border bg-card p-5 sm:p-6">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-secondary px-4 py-2.5 text-[15px]">Which of my warranties expire next month?</p>
            <p className="mt-5 text-[15px] leading-relaxed">1 warranty ending between 1 Dec 2026 and 31 Dec 2026: Aster Book 14 Laptop (ends 15 Dec 2026).</p>
            <div className="mt-4 flex items-baseline justify-between gap-4 rounded-xl border border-border px-4 py-3.5">
              <span className="min-w-0"><span className="block truncate text-sm font-medium">Aster Book 14 Laptop</span><span className="text-[13px] text-muted-foreground">Northgate Electronics</span></span>
              <Tag tone="warn">Warranty ends soon</Tag>
            </div>
            <figcaption className="mt-4 flex items-center gap-2 text-xs text-muted-foreground"><Sparkles className="size-3.5 text-primary" aria-hidden="true" /> Example using the fictional demo records</figcaption>
          </figure>
        </section>

        <section className="mx-auto max-w-[1180px] px-5 pb-24 sm:px-8">
          <h2 className="max-w-[24ch] text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-4xl">Everything that happens after you pay</h2>
          <dl className="mt-10 grid gap-x-12 sm:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, body }) => (
              <div key={title} className="flex gap-5 border-t border-border py-7">
                <Icon className="mt-0.5 size-6 shrink-0 text-primary" strokeWidth={1.6} aria-hidden="true" />
                <div><dt className="text-lg font-medium">{title}</dt><dd className="mt-1.5 text-[15px] leading-relaxed text-muted-foreground">{body}</dd></div>
              </div>
            ))}
          </dl>
        </section>

        <section className="bg-[#E9EEEA] text-[#1D2622]">
          <div className="mx-auto max-w-[1180px] px-5 py-20 sm:px-8">
            <h2 className="max-w-[22ch] text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-4xl">Receipts say a lot about you. We treat them that way.</h2>
            <dl className="mt-10 grid gap-9 md:grid-cols-3">
              {PRIVACY.map(({ icon: Icon, title, body }) => (
                <div key={title}>
                  <Icon className="size-6" strokeWidth={1.6} aria-hidden="true" />
                  <dt className="mt-3 text-lg font-medium">{title}</dt>
                  <dd className="mt-1.5 text-[15px] leading-relaxed text-[#46544D]">{body}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="mx-auto max-w-[1180px] px-5 py-28 sm:px-8">
          <h2 className="max-w-[18ch] text-4xl font-semibold tracking-[-0.035em] text-balance sm:text-5xl">Protect the next thing you buy.</h2>
          <p className="mt-4 max-w-[48ch] text-[17px] text-muted-foreground">Start with one receipt, or load the demo records and look around.</p>
          <Button asChild size="lg" className="mt-8"><Link href="/register">Build your purchase vault</Link></Button>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-[1180px] flex-wrap items-center justify-between gap-5 px-5 py-8 text-sm text-muted-foreground sm:px-8">
          <Logo />
          <p>We don&apos;t just track what you spend. We help you protect what you buy.</p>
          <nav aria-label="Footer" className="flex gap-5">
            <Link href="/login" className="hover:text-foreground">Log in</Link>
            <Link href="/register" className="hover:text-foreground">Create account</Link>
          </nav>
        </div>
      </footer>
    </>
  )
}

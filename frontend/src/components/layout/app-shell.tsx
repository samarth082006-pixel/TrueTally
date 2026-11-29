"use client"

import { CreditCard, LayoutDashboard, LogOut, Plus, Radar, Settings, Sparkles, Vault } from "lucide-react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useEffect, type ReactNode } from "react"
import { useSWRConfig } from "swr"

import { Logo } from "@/components/layout/logo"
import { Button } from "@/components/ui/button"
import { supabase } from "@/lib/supabase/client"
import { cn } from "@/lib/utils"

const NAV = [
  { href: "/app", label: "Overview", short: "Overview", icon: LayoutDashboard },
  { href: "/app/purchases", label: "My Purchases", short: "Purchases", icon: Vault },
  { href: "/app/radar", label: "Return Radar", short: "Radar", icon: Radar },
  { href: "/app/search", label: "AI Purchase Search", short: "Search", icon: Sparkles },
  { href: "/app/subscriptions", label: "Subscriptions", short: "Subs", icon: CreditCard },
  { href: "/app/settings", label: "Settings", short: "Settings", icon: Settings },
]

export function AppShell({ children, email }: { children: ReactNode; email: string | null }) {
  const path = usePathname()
  const router = useRouter()
  const { mutate } = useSWRConfig()
  const active = (href: string) => (href === "/app" ? path === "/app" : path.startsWith(href))

  useEffect(() => {
    const { data } = supabase().auth.onAuthStateChange((event) => {
      if (event === "SIGNED_OUT") {
        // Drop cached records so the next person on this device can't see them.
        mutate(() => true, undefined, { revalidate: false })
        router.replace("/login")
      }
    })
    return () => data.subscription.unsubscribe()
  }, [mutate, router])

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[248px_1fr]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground"
      >
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-border bg-sidebar px-3 py-5 lg:flex">
        <Link href="/app" className="px-2.5">
          <Logo />
        </Link>
        <Button asChild className="mt-6 w-full justify-start">
          <Link href="/app/add">
            <Plus /> Add purchase
          </Link>
        </Button>
        <nav aria-label="Main" className="mt-5 flex flex-col gap-0.5">
          {NAV.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={active(href) ? "page" : undefined}
              className={cn(
                "flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm text-muted-foreground transition-colors hover:bg-white/4 hover:text-foreground",
                active(href) && "bg-white/6 font-medium text-foreground [&_svg]:text-primary",
              )}
            >
              <Icon className="size-[18px]" /> {label}
            </Link>
          ))}
        </nav>
        <div className="mt-auto border-t border-border pt-3">
          <p className="truncate px-2.5 text-xs text-muted-foreground" title={email ?? undefined}>
            {email}
          </p>
          <button
            type="button"
            onClick={() => supabase().auth.signOut()}
            className="mt-1 flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-sm text-muted-foreground transition-colors hover:bg-white/4 hover:text-foreground"
          >
            <LogOut className="size-[18px]" /> Log out
          </button>
        </div>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-background/95 px-4 backdrop-blur-sm lg:hidden">
          <Link href="/app">
            <Logo />
          </Link>
          <Button asChild size="sm">
            <Link href="/app/add">
              <Plus /> Add purchase
            </Link>
          </Button>
        </header>
        <main id="main" className="mx-auto w-full max-w-[1180px] px-4 pt-6 pb-28 sm:px-6 lg:px-10 lg:pt-9 lg:pb-16">
          {children}
        </main>
      </div>

      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-6 border-t border-border bg-sidebar pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        {NAV.map(({ href, label, short, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-label={label}
            aria-current={active(href) ? "page" : undefined}
            className={cn(
              "flex min-h-14 flex-col items-center justify-center gap-1 text-[10.5px] text-muted-foreground",
              active(href) && "font-medium text-primary",
            )}
          >
            <Icon className="size-5" /> {short}
          </Link>
        ))}
      </nav>
    </div>
  )
}

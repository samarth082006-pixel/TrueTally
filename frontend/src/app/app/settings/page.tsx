"use client"

import { LogOut } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"

import { DemoButton } from "@/components/dashboard/demo-button"
import { InstallCard } from "@/components/layout/install-card"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Field, NativeSelect } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState, PageHeader, Panel } from "@/components/ui/states"
import { refreshAll, useApi } from "@/hooks/use-api"
import { api, message } from "@/lib/api"
import { CURRENCIES } from "@/lib/constants"
import { supabase } from "@/lib/supabase/client"
import type { DashboardSummary, Profile } from "@/types"

function ProfileForm({ profile }: { profile: Profile }) {
  const [busy, setBusy] = useState(false)
  const zones = [...new Set([profile.timezone, "Asia/Kolkata", "UTC", ...Intl.supportedValuesOf("timeZone")])].sort()
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    setBusy(true)
    try {
      await api("/profile", { method: "PATCH", body: { display_name: f.name.trim() || null, timezone: f.timezone, currency: f.currency } })
      await refreshAll()
      toast.success("Settings saved")
    } catch (err) {
      toast.error(message(err))
    }
    setBusy(false)
  }
  return (
    <form onSubmit={submit} className="grid gap-5 p-5 sm:grid-cols-2">
      <Field label="Name">{(p) => <Input {...p} name="name" maxLength={120} autoComplete="name" defaultValue={profile.display_name ?? ""} />}</Field>
      <Field label="Email">{(p) => <Input {...p} value={profile.email ?? ""} disabled readOnly />}</Field>
      <Field label="Timezone" hint="Deadlines end at midnight here.">
        {(p) => <NativeSelect {...p} name="timezone" defaultValue={profile.timezone}>{zones.map((z) => <option key={z} value={z}>{z.replaceAll("_", " ")}</option>)}</NativeSelect>}
      </Field>
      <Field label="Default currency">
        {(p) => <NativeSelect {...p} name="currency" defaultValue={profile.currency}>{[...new Set([profile.currency, ...CURRENCIES])].map((c) => <option key={c}>{c}</option>)}</NativeSelect>}
      </Field>
      <div className="sm:col-span-2"><Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save settings"}</Button></div>
    </form>
  )
}

function DeleteAccount({ email }: { email: string | null }) {
  const expected = email ?? "DELETE"
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  return (
    <Dialog onOpenChange={() => setText("")}>
      <DialogTrigger asChild><Button variant="destructive">Delete account</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete your account?</DialogTitle>
          <DialogDescription>You are logged in as <strong className="break-all text-foreground">{email ?? "an account without an email"}</strong>. This permanently deletes that account and every purchase, document, reminder and subscription in it. There is no undo.</DialogDescription>
        </DialogHeader>
        <Field label={email ? "Type this account's email to confirm" : "Type DELETE to confirm"}>{(p) => <Input {...p} autoComplete="off" autoCapitalize="none" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />}</Field>
        <Button
          variant="destructive"
          disabled={text.trim().toLowerCase() !== expected.toLowerCase() || busy}
          onClick={async () => {
            setBusy(true)
            try {
              await api("/account", { method: "DELETE", body: { confirm: text.trim() } })
              await supabase().auth.signOut({ scope: "local" })
            } catch (e) {
              toast.error(message(e))
              setBusy(false)
            }
          }}
        >
          {busy ? "Deleting…" : "Delete account"}
        </Button>
      </DialogContent>
    </Dialog>
  )
}

export default function Settings() {
  const { data: profile, error, mutate } = useApi<Profile>("/profile")
  const { data: dash } = useApi<DashboardSummary>("/dashboard/summary")
  const { data: ai } = useApi<{ model_configured: boolean; model: string | null; ocr_engines: string[] }>("/ai/status")
  const ocr = ai?.ocr_engines.map((e) => ({ paddle: "PaddleOCR", rapid: "RapidOCR" })[e] ?? e).join(", then ")
  return (
    <div className="max-w-3xl">
      <PageHeader title="Settings" />
      <div className="space-y-5">
        <Panel title="Profile">
          {error && !profile ? <div className="p-5"><ErrorState message={error.message} retry={() => mutate()} /></div> : profile ? <ProfileForm key={`${profile.timezone}${profile.currency}`} profile={profile} /> : <div className="p-5"><Skeleton className="h-40" /></div>}
        </Panel>
        <InstallCard />
        <Panel title="Document reading">
          <p className="px-5 py-4 text-sm text-muted-foreground">
            {!ai ? "Checking" : `Text recognition: ${ocr || "not available"}. ${ai.model_configured ? `AI model: ${ai.model}. If it can't be reached, details are read with pattern matching and marked that way.` : "No AI model is connected, so details are read with pattern matching."}`}
          </p>
        </Panel>
        <Panel title="Demo records">
          <div className="flex flex-wrap items-center justify-between gap-4 p-5">
            <p className="max-w-[48ch] text-sm text-muted-foreground">Three fictional purchases and two subscriptions, labelled as demo everywhere they appear.</p>
            {dash && <DemoButton remove={dash.has_demo} />}
          </div>
        </Panel>
        <Panel title="Session">
          <div className="p-5"><Button variant="outline" onClick={() => supabase().auth.signOut()}><LogOut /> Log out</Button></div>
        </Panel>
        <Panel title="Delete account">
          <div className="flex flex-wrap items-center justify-between gap-4 p-5">
            <p className="max-w-[48ch] text-sm text-muted-foreground">Removes your account and everything in it, including stored files.</p>
            {profile && <DeleteAccount email={profile.email} />}
          </div>
        </Panel>
      </div>
    </div>
  )
}

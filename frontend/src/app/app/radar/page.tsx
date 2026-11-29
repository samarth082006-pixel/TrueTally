"use client"

import { BellRing } from "lucide-react"
import Link from "next/link"
import { useState } from "react"

import { MonthCalendar } from "@/components/reminders/month-calendar"
import { ReminderForm } from "@/components/reminders/reminder-form"
import { ReminderItem } from "@/components/reminders/reminder-item"
import { Button } from "@/components/ui/button"
import { NativeSelect } from "@/components/ui/field"
import { EmptyState, ErrorState, PageHeader, Panel, RowsSkeleton } from "@/components/ui/states"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useApi } from "@/hooks/use-api"
import { REMINDER_LABELS } from "@/lib/constants"
import { plural } from "@/lib/format"
import type { Reminder, ReminderType } from "@/types"

export default function Radar() {
  const { data, error, mutate } = useApi<{ items: Reminder[]; today: string }>("/reminders")
  const [type, setType] = useState<"" | ReminderType>("")
  if (error && !data) return <ErrorState message={error.message} retry={() => mutate()} />

  const all = (data?.items ?? []).filter((r) => !type || r.reminder_type === type)
  const open = all.filter((r) => r.status === "pending")
  const groups = [
    { title: "Overdue", list: open.filter((r) => r.overdue) },
    { title: "Critical: within 7 days", list: open.filter((r) => !r.overdue && r.priority === "critical") },
    { title: "Upcoming: within 30 days", list: open.filter((r) => !r.overdue && r.priority === "upcoming") },
    { title: "Normal: later", list: open.filter((r) => !r.overdue && r.priority === "normal") },
  ].filter((g) => g.list.length)
  const handled = all.filter((r) => r.status !== "pending").reverse()

  return (
    <>
      <PageHeader title="Return radar" actions={<ReminderForm primary />}>
        Every date here comes from details you confirmed. {open.length > 0 && `${plural(open.length, "open deadline")}.`}
      </PageHeader>
      {!data ? (
        <Panel><RowsSkeleton /></Panel>
      ) : !data.items.length ? (
        <Panel>
          <EmptyState icon={BellRing} title="No deadlines yet" action={<Button asChild><Link href="/app/add">Add purchase</Link></Button>}>
            Confirm a warranty or return date on a purchase, or add a subscription, and it shows up here.
          </EmptyState>
        </Panel>
      ) : (
        <Tabs defaultValue="timeline">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <TabsList>
              <TabsTrigger value="timeline">Timeline</TabsTrigger>
              <TabsTrigger value="calendar">Calendar</TabsTrigger>
              <TabsTrigger value="done">Completed</TabsTrigger>
            </TabsList>
            <NativeSelect aria-label="Type" className="w-52" value={type} onChange={(e) => setType(e.target.value as typeof type)}>
              <option value="">All types</option>
              {Object.entries(REMINDER_LABELS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </NativeSelect>
          </div>
          <TabsContent value="timeline" className="space-y-5">
            {groups.map((g) => (
              <Panel key={g.title} title={g.title} action={<span className="num text-sm text-muted-foreground">{g.list.length}</span>}>
                <ul className="divide-y divide-border">{g.list.map((r) => <ReminderItem key={r.id} r={r} />)}</ul>
              </Panel>
            ))}
            {!groups.length && <Panel><EmptyState icon={BellRing} title="Nothing open">No open deadlines{type ? " of this type" : ""}.</EmptyState></Panel>}
          </TabsContent>
          <TabsContent value="calendar"><Panel className="overflow-hidden"><MonthCalendar reminders={all} today={data.today} /></Panel></TabsContent>
          <TabsContent value="done">
            <Panel>
              {handled.length ? (
                <ul className="divide-y divide-border">{handled.map((r) => <ReminderItem key={r.id} r={r} />)}</ul>
              ) : (
                <EmptyState icon={BellRing} title="Nothing completed yet">Deadlines you finish or dismiss are kept here.</EmptyState>
              )}
            </Panel>
          </TabsContent>
        </Tabs>
      )}
    </>
  )
}

"use client"

import { Plus } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Field, NativeSelect } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { refreshAll } from "@/hooks/use-api"
import { api, message } from "@/lib/api"

export function ReminderForm({ purchaseId, primary = false }: { purchaseId?: string; primary?: boolean }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    setBusy(true)
    try {
      await api("/reminders", {
        method: "POST",
        body: { title: f.title, description: f.description || null, reminder_type: f.type, due_date: f.due, ...(purchaseId && { purchase_id: purchaseId }) },
      })
      await refreshAll()
      toast.success("Reminder added")
      setOpen(false)
    } catch (err) {
      toast.error(message(err))
    }
    setBusy(false)
  }
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant={primary ? "default" : "ghost"} size={primary ? "default" : "sm"}><Plus /> Add reminder</Button>
      </DialogTrigger>
      <DialogContent aria-describedby={undefined}>
        <DialogHeader><DialogTitle>Add reminder</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <Field label="What to remember">{(p) => <Input {...p} name="title" required maxLength={300} />}</Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Date">{(p) => <Input {...p} name="due" type="date" required min="1950-01-01" max="2150-12-31" />}</Field>
            <Field label="Type">
              {(p) => (
                <NativeSelect {...p} name="type" defaultValue={purchaseId ? "maintenance" : "custom"}>
                  <option value="maintenance">Maintenance</option>
                  <option value="custom">Other</option>
                </NativeSelect>
              )}
            </Field>
          </div>
          <Field label="Details (optional)">{(p) => <Textarea {...p} name="description" rows={2} maxLength={2000} />}</Field>
          <Button type="submit" className="w-full" disabled={busy}>{busy ? "Adding…" : "Add reminder"}</Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}

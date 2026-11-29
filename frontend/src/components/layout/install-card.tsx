"use client"

import { Download } from "lucide-react"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { Panel } from "@/components/ui/states"

interface InstallEvent extends Event { prompt: () => Promise<void> }

export function InstallCard() {
  const [event, setEvent] = useState<InstallEvent | null>(null)
  useEffect(() => {
    const ready = (e: Event) => {
      e.preventDefault()
      setEvent(e as InstallEvent)
    }
    const done = () => setEvent(null)
    window.addEventListener("beforeinstallprompt", ready)
    window.addEventListener("appinstalled", done)
    return () => {
      window.removeEventListener("beforeinstallprompt", ready)
      window.removeEventListener("appinstalled", done)
    }
  }, [])
  return (
    <Panel title="Install TrueTally">
      <div className="space-y-4 p-5 text-sm text-muted-foreground">
        {event && <Button onClick={async () => { await event.prompt(); setEvent(null) }}><Download /> Install app</Button>}
        <ul className="list-disc space-y-1.5 pl-5">
          <li>Android: open the browser menu and choose Install app or Add to Home screen.</li>
          <li>iPhone and iPad: in Safari, tap Share, then Add to Home Screen.</li>
          <li>Computer: use the install icon in the Chrome or Edge address bar.</li>
        </ul>
        <p>TrueTally is a web app. It needs a connection to show your records.</p>
      </div>
    </Panel>
  )
}

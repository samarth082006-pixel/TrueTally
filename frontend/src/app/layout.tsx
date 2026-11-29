import { GeistSans } from "geist/font/sans"
import type { Metadata, Viewport } from "next"

import { SwRegister } from "@/components/layout/sw-register"
import { Toaster } from "@/components/ui/sonner"
import { TooltipProvider } from "@/components/ui/tooltip"

import "./globals.css"

export const metadata: Metadata = {
  title: { default: "TrueTally: your purchases deserve a memory", template: "%s | TrueTally" },
  description: "One intelligent place for every receipt, warranty, return deadline, and subscription.",
  applicationName: "TrueTally",
  appleWebApp: { capable: true, title: "TrueTally", statusBarStyle: "black-translucent" },
  icons: { icon: "/icons/icon-192.png", apple: "/icons/apple-touch-icon.png" },
}

export const viewport: Viewport = { themeColor: "#101215", width: "device-width", initialScale: 1, viewportFit: "cover" }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${GeistSans.variable} dark`}>
      <body>
        <TooltipProvider>{children}</TooltipProvider>
        <Toaster position="top-center" />
        <SwRegister />
      </body>
    </html>
  )
}

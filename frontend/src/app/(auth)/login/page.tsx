import type { Metadata } from "next"

import { AuthForm } from "@/components/layout/auth-form"

export const metadata: Metadata = { title: "Log in" }

export default function Page() {
  return <AuthForm mode="login" />
}

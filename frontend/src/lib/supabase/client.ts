import { createBrowserClient } from "@supabase/ssr"

import { SUPABASE_ANON_KEY, SUPABASE_URL } from "./env"

export function supabase() {
  // createBrowserClient returns one shared instance per page.
  return createBrowserClient(SUPABASE_URL, SUPABASE_ANON_KEY)
}

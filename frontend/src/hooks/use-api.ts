"use client"

import useSWR, { mutate, type SWRConfiguration } from "swr"

import { api, ApiError } from "@/lib/api"

export function useApi<T>(path: string | null, options?: SWRConfiguration<T, ApiError>) {
  return useSWR<T, ApiError>(path, (p: string) => api<T>(p), {
    revalidateOnFocus: true,
    shouldRetryOnError: (e) => e.status === 0 || e.status >= 500,
    errorRetryCount: 2,
    ...options,
  })
}

/** Any write can move the dashboard, vault, radar and subscriptions, so refresh what's on screen. */
export function refreshAll() {
  return mutate(() => true)
}

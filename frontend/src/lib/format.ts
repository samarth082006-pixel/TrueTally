export function money(amount: number | null | undefined, currency = "INR") {
  if (amount === null || amount === undefined) return "Not recorded"
  try {
    return new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency,
      minimumFractionDigits: Number.isInteger(amount) ? 0 : 2,
      maximumFractionDigits: 2,
    }).format(amount)
  } catch {
    return `${currency} ${amount}`
  }
}

export function moneyList(list: { currency: string; amount: number }[], empty = "INR") {
  return list.length ? list.map((m) => money(m.amount, m.currency)).join(" + ") : money(0, empty)
}

/** Dates from the API are calendar days; format them without shifting timezones. */
export function day(iso: string | null | undefined, style: "short" | "long" = "short") {
  if (!iso) return "Not recorded"
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number)
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", {
    day: "numeric",
    month: style === "long" ? "long" : "short",
    year: "numeric",
    timeZone: "UTC",
  })
}

export function daysLeft(n: number) {
  if (n === 0) return "Today"
  if (n === 1) return "Tomorrow"
  if (n === -1) return "Yesterday"
  if (n < 0) return `${-n} days ago`
  if (n <= 60) return `In ${n} days`
  if (n < 365) return `In ${Math.round(n / 30)} months`
  const years = Math.round(n / 365)
  return `In ${years} ${years === 1 ? "year" : "years"}`
}

export function dateTime(iso: string, timeZone?: string) {
  return new Date(iso).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  })
}

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

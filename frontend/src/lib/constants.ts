import {
  Armchair,
  Baby,
  BookOpen,
  Car,
  Dumbbell,
  HeartPulse,
  Package,
  Refrigerator,
  Shirt,
  ShoppingBasket,
  Smartphone,
  type LucideIcon,
} from "lucide-react"

import type { ReminderType } from "@/types"

export const CATEGORY_ICONS: Record<string, LucideIcon> = {
  Electronics: Smartphone,
  Appliances: Refrigerator,
  "Home & Furniture": Armchair,
  Fashion: Shirt,
  "Beauty & Health": HeartPulse,
  "Sports & Outdoors": Dumbbell,
  "Books & Stationery": BookOpen,
  Groceries: ShoppingBasket,
  "Toys & Baby": Baby,
  Automotive: Car,
  Other: Package,
}
export const CATEGORIES = Object.keys(CATEGORY_ICONS)
export const CURRENCIES = ["INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD", "JPY"]

export const REMINDER_LABELS: Record<ReminderType, string> = {
  return_deadline: "Return deadline",
  replacement_deadline: "Replacement deadline",
  warranty_expiry: "Warranty expires",
  subscription_renewal: "Subscription renews",
  maintenance: "Maintenance",
  custom: "Reminder",
}

export const ACCEPT = "image/jpeg,image/png,application/pdf,.jpg,.jpeg,.png,.pdf"
/** Must not exceed the API host limit. Vercel functions accept 4.5 MB bodies. */
export const MAX_MB = Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB) || 10

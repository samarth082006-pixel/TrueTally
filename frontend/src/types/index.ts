export type Priority = "critical" | "upcoming" | "normal"
export type WarrantyStatus = "none" | "unknown" | "expired" | "expiring" | "active"
export type Verification = "unverified" | "user_confirmed" | "source_verified"

export interface DocumentRef {
  id: string
  file_name: string
  mime_type: string
  document_type: string
  created_at: string
}

export interface Warranty {
  provider: string | null
  start_date: string | null
  end_date: string | null
  duration_months: number | null
  coverage_details: string | null
  verification_status: Verification
}

export interface ReturnPolicy {
  return_deadline: string | null
  replacement_deadline: string | null
  policy_text: string | null
  policy_source: string | null
  verification_status: Verification
}

export interface Purchase {
  id: string
  product_name: string
  category: string
  merchant: string | null
  purchase_price: number | null
  currency: string
  purchase_date: string | null
  invoice_number: string | null
  status: "active" | "archived" | "returned"
  extraction_status: "manual" | "user_confirmed"
  is_demo: boolean
  metadata: { maintenance_interval_months?: number; notes?: string; skip_reminders?: string[] }
  created_at: string
  warranty: Warranty | null
  return_policy: ReturnPolicy | null
  warranty_status: WarrantyStatus
  warranty_days_left: number | null
  return_days_left: number | null
  replacement_days_left: number | null
  documents: DocumentRef[]
}

export interface PurchaseEvent {
  id: string
  event_type: string
  description: string | null
  event_date: string
}

export interface PurchaseDetail extends Purchase {
  reminders: Reminder[]
  events: PurchaseEvent[]
}

export type ReminderType =
  | "return_deadline"
  | "replacement_deadline"
  | "warranty_expiry"
  | "subscription_renewal"
  | "maintenance"
  | "custom"

export interface Reminder {
  id: string
  purchase_id: string | null
  subscription_id: string | null
  title: string
  description: string | null
  reminder_type: ReminderType
  due_date: string
  due_at: string
  status: "pending" | "completed" | "dismissed"
  source: "system" | "user"
  days_left: number
  priority: Priority
  overdue: boolean
  purchases?: Pick<Purchase, "id" | "product_name" | "category" | "merchant" | "purchase_price" | "currency" | "status" | "is_demo"> | null
  subscriptions?: { id: string; service_name: string; amount: number; currency: string; is_demo: boolean } | null
}

export interface Subscription {
  id: string
  service_name: string
  amount: number
  currency: string
  billing_cycle: "weekly" | "monthly" | "quarterly" | "yearly"
  next_renewal: string
  auto_renewal: boolean
  status: "active" | "cancelled"
  is_demo: boolean
  days_left: number
}

export interface Money {
  currency: string
  amount: number
}

export interface Recurring {
  currency: string
  monthly: number
  yearly: number
}

export interface DashboardSummary {
  purchase_value: Money[]
  purchase_count: number
  unpriced_count: number
  active_warranties: number
  upcoming_deadlines: number
  overdue: number
  renewals: Subscription[]
  renewals_due: number
  recurring: Recurring[]
  money_at_risk: Money[]
  at_risk: { id: string; product_name: string; reminder_type: ReminderType; days_left: number }[]
  recent_purchases: Purchase[]
  reminders: Reminder[]
  has_demo: boolean
  today: string
  display_name: string | null
}

export interface ExtractedField {
  value: string | number | null
  confidence: number
  evidence: string | null
  note: string | null
}

export interface Draft {
  fields: Record<string, ExtractedField>
  policy: Record<string, ExtractedField>
  ambiguities: string[]
  computed: {
    warranty_start: string | null
    warranty_end: string | null
    return_deadline: string | null
    replacement_deadline: string | null
    exact: Record<string, boolean>
    notes: Record<string, string>
  }
  suggestions: { reminder_type: ReminderType; priority: Priority; reason: string; due_date: string }[]
  warnings: string[]
  missing: string[]
  duplicate?: { id: string; product_name: string }
  engines: { ocr: string; extraction: "model" | "rules"; policy: string; actions: string }
}

export type DocStatus =
  | "uploaded"
  | "reading"
  | "extracting"
  | "checking_policies"
  | "planning"
  | "ready"
  | "failed"
  | "confirmed"

export interface DocumentRecord {
  id: string
  purchase_id: string | null
  file_name: string
  mime_type: string
  processing_status: DocStatus
  ocr_engine: string | null
  error_message: string | null
  extracted_text: string | null
  draft: Draft | null
  created_at: string
}

export interface SearchResult {
  intent: string
  criteria: string
  answer: string
  purchases: (Purchase & { evidence: string })[]
  subscriptions: Subscription[]
  reminders: Reminder[]
  total_matches: number
  engine: "model" | "rules"
}

export interface ClaimResult {
  subject: string
  body: string
  engine: "model" | "rules"
  documents: DocumentRef[]
  facts: {
    status: "confirmed" | "needs verification" | "expired"
    confirmed: { label: string; value: string; source?: string }[]
    needs_verification: string[]
    evidence: { label: string; text: string }[]
  }
}

export interface Profile {
  email: string | null
  display_name: string | null
  timezone: string
  currency: string
}

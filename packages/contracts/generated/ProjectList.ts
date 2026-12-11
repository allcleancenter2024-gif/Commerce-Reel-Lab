/* Generated from JSON Schema. Do not edit manually. */

export type HasMore = boolean;
export type BudgetLimitMinor = number;
export type CreatedAt = string;
export type Currency = "KRW" | "USD" | "EUR" | "JPY";
export type Id = string;
export type Locale = "ko-KR" | "en-US";
export type Owner = string;
export type Revision = number;
export type Status =
  | "draft"
  | "facts_verified"
  | "storyboard_approved"
  | "generating"
  | "rendered"
  | "qa_passed"
  | "export_approved"
  | "exported";
export type TargetDurationMs = number;
export type Items = ProjectRead[];
export type Limit = number;
export type Offset = number;

export interface ProjectList {
  has_more: HasMore;
  items: Items;
  limit: Limit;
  offset: Offset;
  [k: string]: unknown;
}
export interface ProjectRead {
  budget_limit_minor: BudgetLimitMinor;
  created_at: CreatedAt;
  currency: Currency;
  id: Id;
  locale: Locale;
  owner: Owner;
  revision: Revision;
  status: Status;
  target_duration_ms: TargetDurationMs;
}

/* Generated from JSON Schema. Do not edit manually. */

export type BudgetLimitMinor = number;
export type Currency = "KRW" | "USD" | "EUR" | "JPY";
export type Locale = "ko-KR" | "en-US";
export type TargetDurationMs = 15000 | 30000;

export interface ProjectCreate {
  budget_limit_minor: BudgetLimitMinor;
  currency: Currency;
  locale?: Locale;
  target_duration_ms: TargetDurationMs;
}

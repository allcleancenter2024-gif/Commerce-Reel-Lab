/* Generated from JSON Schema. Do not edit manually. */

export type ActualMinor = number;
export type AvailableMinor = number;
export type BudgetLimitMinor = number;
export type CostSource = "mock";
export type Currency = string;
export type ReservedMinor = number;
export type UncertainReservedMinor = number;

export interface CostSummary {
  actual_minor: ActualMinor;
  available_minor: AvailableMinor;
  budget_limit_minor: BudgetLimitMinor;
  cost_source: CostSource;
  currency: Currency;
  reserved_minor: ReservedMinor;
  uncertain_reserved_minor: UncertainReservedMinor;
  [k: string]: unknown;
}

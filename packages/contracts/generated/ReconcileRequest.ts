/* Generated from JSON Schema. Do not edit manually. */

export type ActualCost = number;
export type EvidenceRef = string;
export type Reason = string;
export type Status = "failed" | "cancelled";

export interface ReconcileRequest {
  actual_cost: ActualCost;
  evidence_ref: EvidenceRef;
  reason: Reason;
  status: Status;
}

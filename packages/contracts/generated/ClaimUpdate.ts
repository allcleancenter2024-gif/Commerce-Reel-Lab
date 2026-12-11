/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type Reason = string;
export type Status = "approved" | "revoked";

export interface ClaimUpdate {
  expected_revision: ExpectedRevision;
  reason: Reason;
  status: Status;
}

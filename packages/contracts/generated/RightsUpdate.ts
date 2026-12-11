/* Generated from JSON Schema. Do not edit manually. */

export type ConsentRef = string | null;
export type ExpectedRevision = number;
export type Reason = string;
export type Status = "approved" | "revoked";

export interface RightsUpdate {
  consent_ref?: ConsentRef;
  expected_revision: ExpectedRevision;
  reason: Reason;
  status: Status;
}

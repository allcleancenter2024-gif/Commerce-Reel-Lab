/* Generated from JSON Schema. Do not edit manually. */

export type ApprovedAt = string | null;
export type ApprovedBy = string | null;
export type ClaimId = string;
export type EvidenceRef = string;
export type ProductId = string;
export type ProjectRevision = number;
export type Status = "draft" | "approved" | "revoked";
export type Text = string;

export interface ClaimRead {
  approved_at: ApprovedAt;
  approved_by: ApprovedBy;
  claim_id: ClaimId;
  evidence_ref: EvidenceRef;
  product_id: ProductId;
  project_revision: ProjectRevision;
  status: Status;
  text: Text;
  [k: string]: unknown;
}

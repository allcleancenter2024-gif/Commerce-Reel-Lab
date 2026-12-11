/* Generated from JSON Schema. Do not edit manually. */

export type EvidenceRef = string;
export type ExpectedRevision = number;
export type ProductId = string;
export type Text = string;

export interface ClaimCreate {
  evidence_ref: EvidenceRef;
  expected_revision: ExpectedRevision;
  product_id: ProductId;
  text: Text;
}

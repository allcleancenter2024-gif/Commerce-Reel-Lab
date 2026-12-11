/* Generated from JSON Schema. Do not edit manually. */

export type Id = string;
export type ProjectRevision = number;
export type Sku = string;
export type SourceRef = string;
export type VerifiedAt = string | null;

export interface ProductRead {
  id: Id;
  project_revision: ProjectRevision;
  sku: Sku;
  source_ref: SourceRef;
  specs: Specs;
  verified_at: VerifiedAt;
  [k: string]: unknown;
}
export interface Specs {
  [k: string]: string;
}

/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type Sku = string;
export type SourceRef = string;

export interface ProductCreate {
  expected_revision: ExpectedRevision;
  sku: Sku;
  source_ref: SourceRef;
  specs: Specs;
}
export interface Specs {
  [k: string]: string;
}

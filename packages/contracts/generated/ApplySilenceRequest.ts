/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
/**
 * @minItems 1
 * @maxItems 100
 */
export type Indices = [number, ...number[]];

export interface ApplySilenceRequest {
  expected_revision: ExpectedRevision;
  indices: Indices;
}

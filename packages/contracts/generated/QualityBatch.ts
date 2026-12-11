/* Generated from JSON Schema. Do not edit manually. */

/**
 * @minItems 1
 * @maxItems 100
 */
export type Cases = [QualityCase, ...QualityCase[]];
export type AudioCondition = "clean" | "noisy" | "not_applicable";
export type DurationMs = number;
export type Id = string;
export type ObservedBoundaries = Boundary[] | null;
export type Id1 = string;
export type TimeMs = number;
export type ObservedCutsMs = number[] | null;
export type ObservedText = string | null;
export type Origin = "synthetic" | "recorded";
export type ReferenceBoundaries = Boundary[] | null;
export type ReferenceCutsMs = number[] | null;
export type ReferenceText = string | null;
export type Sku = string | null;
export type SourceHash = string;
export type SchemaVersion = 1;

export interface QualityBatch {
  cases: Cases;
  schema_version?: SchemaVersion;
}
export interface QualityCase {
  audio_condition: AudioCondition;
  duration_ms: DurationMs;
  id: Id;
  observed_boundaries?: ObservedBoundaries;
  observed_cuts_ms?: ObservedCutsMs;
  observed_text?: ObservedText;
  origin: Origin;
  reference_boundaries?: ReferenceBoundaries;
  reference_cuts_ms?: ReferenceCutsMs;
  reference_text?: ReferenceText;
  sku?: Sku;
  source_hash: SourceHash;
}
export interface Boundary {
  id: Id1;
  time_ms: TimeMs;
}

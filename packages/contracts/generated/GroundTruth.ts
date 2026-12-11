/* Generated from JSON Schema. Do not edit manually. */

export type Id = string;
export type TimeMs = number;
/**
 * @maxItems 2000
 */
export type Boundaries = Boundary[];
/**
 * @maxItems 1000
 */
export type CutsMs = number[];
export type DurationMs = number;
export type Locale = "ko-KR";
export type Text = string;

export interface GroundTruth {
  boundaries?: Boundaries;
  cuts_ms?: CutsMs;
  duration_ms: DurationMs;
  locale?: Locale;
  text: Text;
}
export interface Boundary {
  id: Id;
  time_ms: TimeMs;
}

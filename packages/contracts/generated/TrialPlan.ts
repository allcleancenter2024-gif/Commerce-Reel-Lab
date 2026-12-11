/* Generated from JSON Schema. Do not edit manually. */

export type BudgetLimitMinor = number;
export type Currency = "USD" | "KRW" | "EUR" | "JPY";
export type Model = string;
export type PriceMinorPerMinute = string;
export type Provider = "openai";
export type Region = string;
export type RequiresWordTimestamps = boolean;
export type Role = "stt";
/**
 * @maxItems 20
 */
export type Samples =
  | []
  | [TrialSample]
  | [TrialSample, TrialSample]
  | [TrialSample, TrialSample, TrialSample]
  | [TrialSample, TrialSample, TrialSample, TrialSample]
  | [TrialSample, TrialSample, TrialSample, TrialSample, TrialSample]
  | [TrialSample, TrialSample, TrialSample, TrialSample, TrialSample, TrialSample]
  | [TrialSample, TrialSample, TrialSample, TrialSample, TrialSample, TrialSample, TrialSample]
  | [TrialSample, TrialSample, TrialSample, TrialSample, TrialSample, TrialSample, TrialSample, TrialSample]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ]
  | [
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample,
      TrialSample
    ];
export type AudioCondition = "clean" | "noisy";
export type AudioPath = string;
export type AudioSha256 = string;
export type HumanReferenceReviewed = boolean;
export type Id = string;
export type Origin = "recorded" | "synthetic";
export type ReferencePath = string;
export type ReferenceSha256 = string;
export type RightsConfirmed = boolean;
export type RightsRef = string;
export type SchemaVersion = 1;
export type TermsConfirmed = boolean;
export type TermsRef = string;
export type WordTimestampsVerified = boolean;

export interface TrialPlan {
  budget_limit_minor?: BudgetLimitMinor;
  currency?: Currency;
  model?: Model;
  price_minor_per_minute?: PriceMinorPerMinute;
  provider?: Provider;
  region?: Region;
  requires_word_timestamps?: RequiresWordTimestamps;
  role?: Role;
  samples?: Samples;
  schema_version?: SchemaVersion;
  terms_confirmed?: TermsConfirmed;
  terms_ref?: TermsRef;
  word_timestamps_verified?: WordTimestampsVerified;
}
export interface TrialSample {
  audio_condition: AudioCondition;
  audio_path: AudioPath;
  audio_sha256: AudioSha256;
  human_reference_reviewed?: HumanReferenceReviewed;
  id: Id;
  origin: Origin;
  reference_path: ReferencePath;
  reference_sha256: ReferenceSha256;
  rights_confirmed?: RightsConfirmed;
  rights_ref?: RightsRef;
}

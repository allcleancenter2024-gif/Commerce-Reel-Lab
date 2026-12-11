/* Generated from JSON Schema. Do not edit manually. */

export type ConsentRef = string | null;
export type DurationMs = number;
export type Hash = string;
export type Id = string;
export type Mime = string;
export type ProjectRevision = number;
export type RightsBasis = string;
export type RightsStatus = "pending" | "approved" | "revoked";
export type SizeBytes = number;
export type Source = string;
export type Uri = string;

export interface AssetRead {
  consent_ref: ConsentRef;
  duration_ms: DurationMs;
  hash: Hash;
  id: Id;
  mime: Mime;
  probe_data: ProbeData;
  project_revision: ProjectRevision;
  rights_basis: RightsBasis;
  rights_status: RightsStatus;
  size_bytes: SizeBytes;
  source: Source;
  uri: Uri;
  [k: string]: unknown;
}
export interface ProbeData {
  [k: string]: unknown;
}

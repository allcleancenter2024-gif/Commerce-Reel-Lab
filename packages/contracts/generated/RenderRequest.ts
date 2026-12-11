/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type Kind = "render";
export type Profile = "vertical-1080p-30";
export type Provider = "local";
export type RequestKey = string;

export interface RenderRequest {
  expected_revision: ExpectedRevision;
  kind: Kind;
  profile?: Profile;
  provider?: Provider;
  request_key?: RequestKey;
}

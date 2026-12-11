/* Generated from JSON Schema. Do not edit manually. */

export type CostMinor = number;
export type ExpectedRevision = number;
export type Kind = "provider_probe";
export type Provider = "mock";
export type RequestKey = string;
export type Scenario = "success" | "reject_400" | "retry_429" | "retry_503" | "response_lost";

export interface JobCreate {
  cost_minor?: CostMinor;
  expected_revision: ExpectedRevision;
  kind?: Kind;
  provider?: Provider;
  request_key?: RequestKey;
  scenario?: Scenario;
}

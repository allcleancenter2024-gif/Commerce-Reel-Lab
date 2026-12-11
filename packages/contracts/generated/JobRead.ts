/* Generated from JSON Schema. Do not edit manually. */

export type ActualCost = number | null;
export type Attempt = number;
export type CancelRequested = boolean;
export type CostSource = "mock" | "local";
export type CreatedAt = string;
export type ErrorCode = string | null;
export type Id = string;
export type Kind = string;
export type Model = string;
export type OperationId = string | null;
export type ProjectId = string;
export type Provider = string;
export type RequestHash = string;
export type ReservedCost = number;
export type ReservedStorageBytes = number;
export type Result = {
  [k: string]: unknown;
} | null;
export type Revision = number;
export type Status = string;

export interface JobRead {
  actual_cost: ActualCost;
  attempt: Attempt;
  cancel_requested: CancelRequested;
  cost_source?: CostSource;
  created_at: CreatedAt;
  error_code: ErrorCode;
  id: Id;
  kind: Kind;
  model: Model;
  operation_id: OperationId;
  project_id: ProjectId;
  provider: Provider;
  request_hash: RequestHash;
  reserved_cost: ReservedCost;
  reserved_storage_bytes?: ReservedStorageBytes;
  result: Result;
  revision: Revision;
  status: Status;
  [k: string]: unknown;
}

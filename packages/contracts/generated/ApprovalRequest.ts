/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type JobId = string | null;
export type Stage = "facts_verified" | "storyboard_approved" | "qa_passed" | "export_approved";

export interface ApprovalRequest {
  checks: Checks;
  expected_revision: ExpectedRevision;
  job_id?: JobId;
  stage: Stage;
}
export interface Checks {
  [k: string]: boolean;
}

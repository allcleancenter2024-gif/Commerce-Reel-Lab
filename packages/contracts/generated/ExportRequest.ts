/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type JobId = string;

export interface ExportRequest {
  expected_revision: ExpectedRevision;
  job_id: JobId;
}

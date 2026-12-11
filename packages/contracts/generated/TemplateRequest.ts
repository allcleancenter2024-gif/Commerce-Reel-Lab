/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type ReplaceExisting = boolean;
export type Template = "problem_demo_result" | "comparison" | "howto";

export interface TemplateRequest {
  expected_revision: ExpectedRevision;
  replace_existing?: ReplaceExisting;
  template?: Template;
}

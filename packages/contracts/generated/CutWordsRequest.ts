/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
/**
 * @minItems 1
 * @maxItems 100
 */
export type WordIds = [string, ...string[]];

export interface CutWordsRequest {
  expected_revision: ExpectedRevision;
  word_ids: WordIds;
}

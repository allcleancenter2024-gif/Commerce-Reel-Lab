/* Generated from JSON Schema. Do not edit manually. */

export type CanRedo = boolean;
export type CanUndo = boolean;
/**
 * @maxItems 100
 */
export type ClaimIds = string[];
export type EndMs = number;
export type Id = string;
export type Locale = "ko-KR" | "en-US";
export type NeedsReview = boolean;
export type Revision = number;
export type SceneId = string | null;
/**
 * @maxItems 100
 */
export type SourceWordIds = string[];
export type StartMs = number;
export type Text = string;
/**
 * @maxItems 300
 */
export type Captions = Caption[];
export type AiGenerated = boolean;
/**
 * @maxItems 30
 */
export type AssetRefs = string[];
/**
 * @maxItems 100
 */
export type CaptionIds = string[];
/**
 * @maxItems 100
 */
export type ClaimIds1 = string[];
export type DurationMs = number;
export type Id1 = string;
export type Narration = string;
export type Visual = string;
/**
 * @maxItems 30
 */
export type Scenes = Scene[];
export type AssetId = string;
export type Id2 = string;
export type Revision1 = number;
export type SceneId1 = string | null;
export type SourceInMs = number;
export type SourceOutMs = number;
export type TimelineInMs = number;
export type TimelineOutMs = number;
export type Track = "video" | "voice" | "music";
/**
 * @maxItems 96
 */
export type Segments = Segment[];
export type Template = "problem_demo_result" | "comparison" | "howto";
export type AssetId1 = string;
export type Confidence = number | null;
export type EndMs1 = number;
export type Id3 = string;
export type Origin = "manual";
export type StartMs1 = number;
export type Text1 = string;
/**
 * @maxItems 2000
 */
export type Words = TranscriptWord[];
export type ProjectRevision = number;
export type SnapshotId = string | null;

export interface DocumentRead {
  can_redo: CanRedo;
  can_undo: CanUndo;
  document: EditingDocument;
  project_revision: ProjectRevision;
  snapshot_id: SnapshotId;
}
export interface EditingDocument {
  captions?: Captions;
  scenes?: Scenes;
  segments?: Segments;
  template?: Template;
  words?: Words;
}
export interface Caption {
  claim_ids?: ClaimIds;
  end_ms: EndMs;
  id?: Id;
  locale?: Locale;
  needs_review?: NeedsReview;
  revision?: Revision;
  scene_id?: SceneId;
  source_word_ids?: SourceWordIds;
  start_ms: StartMs;
  text: Text;
}
export interface Scene {
  ai_generated?: AiGenerated;
  asset_refs?: AssetRefs;
  caption_ids?: CaptionIds;
  claim_ids?: ClaimIds1;
  duration_ms: DurationMs;
  id?: Id1;
  narration?: Narration;
  visual?: Visual;
}
export interface Segment {
  asset_id: AssetId;
  id?: Id2;
  revision?: Revision1;
  scene_id?: SceneId1;
  source_in_ms: SourceInMs;
  source_out_ms: SourceOutMs;
  timeline_in_ms: TimelineInMs;
  timeline_out_ms: TimelineOutMs;
  track: Track;
}
export interface TranscriptWord {
  asset_id: AssetId1;
  confidence?: Confidence;
  end_ms: EndMs1;
  id?: Id3;
  origin?: Origin;
  start_ms: StartMs1;
  text: Text1;
}

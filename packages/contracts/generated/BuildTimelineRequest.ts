/* Generated from JSON Schema. Do not edit manually. */

export type ExpectedRevision = number;
export type MusicAssetId = string | null;
export type VoiceAssetId = string | null;

export interface BuildTimelineRequest {
  expected_revision: ExpectedRevision;
  music_asset_id?: MusicAssetId;
  voice_asset_id?: VoiceAssetId;
}

/* Generated from JSON Schema. Do not edit manually. */

export type Code = string;
export type Details =
  | {
      [k: string]: unknown;
    }[]
  | null;
export type Message = string;
export type RequestId = string;

export interface ErrorEnvelope {
  error: ErrorDetail;
  [k: string]: unknown;
}
export interface ErrorDetail {
  code: Code;
  details?: Details;
  message: Message;
  request_id: RequestId;
  [k: string]: unknown;
}

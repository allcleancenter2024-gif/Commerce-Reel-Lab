import { useEffect, useState } from "react";
import type { PanelProps } from "./Workspace";
import { explain } from "./api";
import type { DocumentRead } from "../../../packages/contracts/generated/DocumentRead";
import type {
  EditingDocument,
  Scene,
  Caption,
  Segment,
  TranscriptWord,
} from "../../../packages/contracts/generated/EditingDocument";

type Doc = Required<Pick<EditingDocument, "template">> & {
  scenes: Required<Scene>[];
  captions: Required<Caption>[];
  segments: Required<Segment>[];
  words: Required<TranscriptWord>[];
};
type Saved = Pick<
  DocumentRead,
  "project_revision" | "snapshot_id" | "can_undo" | "can_redo"
> & { document: Doc };
const templates = [
  ["problem_demo_result", "문제 → 시연 → 결과"],
  ["comparison", "비교"],
  ["howto", "사용 방법"],
] as const;

export function EditorPanel({ api, data, busy, mutate }: PanelProps) {
  const base = "/projects/" + data.project.id;
  const [saved, setSaved] = useState<Saved | null>(null);
  const [draft, setDraft] = useState<Doc | null>(null);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState("");
  const [voice, setVoice] = useState("");
  const [music, setMusic] = useState("");
  const [template, setTemplate] = useState("problem_demo_result");
  const [replace, setReplace] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api
      .json<Saved>(base + "/timeline", "GET", undefined, controller.signal)
      .then((value) => {
        if (!dirty) {
          setSaved(value);
          setDraft(value.document);
        }
      })
      .catch((value) => {
        if (!controller.signal.aborted) setError(explain(value));
      });
    return () => controller.abort();
  }, [api, base, data.project.revision, dirty]);
  function change(work: (value: Doc) => void) {
    if (!draft) return;
    const next = structuredClone(draft);
    work(next);
    setDraft(next);
    setDirty(true);
  }
  function action(path: string, body: object = {}) {
    void mutate(async () => {
      const value = await api.json<Saved>(base + path, "POST", {
        expected_revision: data.project.revision,
        ...body,
      });
      if (value.document) {
        setSaved(value);
        setDraft(value.document);
        setDirty(false);
      }
    });
  }
  const audio = data.assets.filter(
    (asset) =>
      asset.rights_status === "approved" &&
      (asset.probe_data.streams as { codec_type?: string }[]).some(
        (stream) => stream.codec_type === "audio",
      ),
  );
  const visual = data.assets.filter(
    (asset) =>
      asset.rights_status === "approved" && /^(image|video)\//.test(asset.mime),
  );
  if (!draft || !saved)
    return <p role="status">{error || "편집 문서를 불러오고 있습니다…"}</p>;
  const locked =
    busy || dirty || saved.project_revision !== data.project.revision;
  return (
    <div className="editor-panel">
      <div className="panel-intro">
        <div>
          <span className="eyebrow">MANUAL STUDIO</span>
          <h2>근거에서 한 편의 영상으로</h2>
          <p>
            씬과 자막을 직접 작성하세요. 내레이션은 글로 저장되며, 음성은 직접
            녹음한 파일을 선택합니다.
          </p>
        </div>
        <span className="badge">
          {dirty ? "저장 전 변경" : "저장됨"} · v{saved.project_revision}
        </span>
      </div>
      {saved.project_revision !== data.project.revision && dirty && (
        <p className="warning" role="status">
          다른 작업이 프로젝트를 변경했습니다. 입력 내용은 유지됩니다. 최신
          문서와 비교한 뒤 다시 저장하세요.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      <section className="editor-toolbar">
        <label>
          씬 구성
          <select
            value={template}
            onChange={(e) => setTemplate(e.target.value)}
          >
            {templates.map(([value, label]) => (
              <option value={value} key={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {draft.scenes.length > 0 && (
          <label className="check-label">
            <input
              type="checkbox"
              checked={replace}
              onChange={(e) => setReplace(e.target.checked)}
            />
            현재 문서를 빈 씬 구성으로 교체
          </label>
        )}
        <button
          disabled={busy || dirty || (draft.scenes.length > 0 && !replace)}
          onClick={() =>
            action("/storyboard", { template, replace_existing: replace })
          }
        >
          빈 씬 구성 만들기
        </button>
        <button
          disabled={locked || !saved.can_undo}
          onClick={() => action("/timeline/undo")}
        >
          되돌리기
        </button>
        <button
          disabled={locked || !saved.can_redo}
          onClick={() => action("/timeline/redo")}
        >
          다시 실행
        </button>
      </section>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void mutate(async () => {
            const document = structuredClone(draft);
            document.scenes.forEach((scene) => {
              scene.caption_ids = document.captions
                .filter((caption) => caption.scene_id === scene.id)
                .map((caption) => caption.id);
            });
            const value = await api.json<Saved>(base + "/timeline", "PATCH", {
              expected_revision: saved.project_revision,
              document,
            });
            setSaved(value);
            setDraft(value.document);
            setDirty(false);
            setError("");
          });
        }}
      >
        <div className="section-heading">
          <h2>씬 대본</h2>
          <span>
            {draft.scenes.reduce((sum, scene) => sum + scene.duration_ms, 0) /
              1000}{" "}
            / {data.project.target_duration_ms / 1000}초
          </span>
        </div>
        {!draft.scenes.length && (
          <p className="empty-note">
            위에서 빈 씬 구성을 만든 뒤 장면을 채워 주세요.
          </p>
        )}
        <div className="scene-grid">
          {draft.scenes.map((scene, index) => (
            <fieldset className="scene-card" key={scene.id}>
              <legend>씬 {index + 1}</legend>
              <label>
                화면 설명
                <input
                  maxLength={2000}
                  value={scene.visual}
                  onChange={(e) =>
                    change((d) => {
                      d.scenes[index].visual = e.target.value;
                    })
                  }
                />
              </label>
              <label>
                내레이션
                <textarea
                  maxLength={2000}
                  value={scene.narration}
                  onChange={(e) =>
                    change((d) => {
                      d.scenes[index].narration = e.target.value;
                    })
                  }
                />
              </label>
              <label>
                길이 (ms)
                <input
                  type="number"
                  min="34"
                  step="1"
                  required
                  value={scene.duration_ms}
                  onChange={(e) =>
                    change((d) => {
                      d.scenes[index].duration_ms = Number(e.target.value);
                    })
                  }
                />
              </label>
              <label>
                화면 원본
                <select
                  value={scene.asset_refs[0] ?? ""}
                  onChange={(e) =>
                    change((d) => {
                      d.scenes[index].asset_refs = e.target.value
                        ? [e.target.value]
                        : [];
                    })
                  }
                >
                  <option value="">승인된 이미지·영상 선택</option>
                  {visual.map((asset) => (
                    <option key={asset.id} value={asset.id}>
                      {asset.source} · {asset.id.slice(0, 6)}
                    </option>
                  ))}
                </select>
              </label>
              <div className="claim-choices">
                <span>확인한 주장 근거</span>
                {data.claims
                  .filter((claim) => claim.status === "approved")
                  .map((claim) => (
                    <label className="check-label" key={claim.claim_id}>
                      <input
                        type="checkbox"
                        checked={scene.claim_ids.includes(claim.claim_id)}
                        onChange={(e) =>
                          change((d) => {
                            d.scenes[index].claim_ids = e.target.checked
                              ? [...scene.claim_ids, claim.claim_id]
                              : scene.claim_ids.filter(
                                  (id) => id !== claim.claim_id,
                                );
                          })
                        }
                      />
                      {claim.text}
                    </label>
                  ))}
              </div>
              <label className="check-label">
                <input
                  type="checkbox"
                  checked={scene.ai_generated}
                  onChange={(e) =>
                    change((d) => {
                      d.scenes[index].ai_generated = e.target.checked;
                    })
                  }
                />
                AI 생성 장면 포함
              </label>
            </fieldset>
          ))}
        </div>
        <div className="section-heading">
          <h2>자막</h2>
          <button
            type="button"
            disabled={busy || !draft.scenes.length}
            onClick={() =>
              change((d) => {
                let cursor = 0;
                d.captions = d.scenes
                  .filter((scene) => {
                    const keep = scene.narration.trim().length > 0;
                    return keep;
                  })
                  .map((scene) => {
                    const start = d.scenes
                      .slice(0, d.scenes.indexOf(scene))
                      .reduce((sum, item) => sum + item.duration_ms, 0);
                    cursor = start + scene.duration_ms;
                    return {
                      id: crypto.randomUUID(),
                      text: scene.narration.slice(0, 240),
                      start_ms: start,
                      end_ms: cursor,
                      scene_id: scene.id,
                      claim_ids: [...scene.claim_ids],
                      source_word_ids: [],
                      locale: data.project.locale,
                      needs_review: true,
                      revision: 0,
                    };
                  });
              })
            }
          >
            씬 대본으로 자막 다시 만들기
          </button>
        </div>
        <p className="muted">
          최대 240자. 자막이 잘리지 않는지 확인하고 검토 표시를 해 주세요.
        </p>
        {draft.captions.map((caption, index) => (
          <fieldset className="caption-row" key={caption.id}>
            <legend>자막 {index + 1}</legend>
            <label>
              문구
              <textarea
                required
                maxLength={240}
                value={caption.text}
                onChange={(e) =>
                  change((d) => {
                    d.captions[index].text = e.target.value;
                    d.captions[index].needs_review = true;
                  })
                }
              />
            </label>
            <label>
              시작 (ms)
              <input
                type="number"
                min="0"
                step="1"
                required
                value={caption.start_ms}
                onChange={(e) =>
                  change((d) => {
                    d.captions[index].start_ms = Number(e.target.value);
                    d.captions[index].needs_review = true;
                  })
                }
              />
            </label>
            <label>
              끝 (ms)
              <input
                type="number"
                min="1"
                step="1"
                required
                value={caption.end_ms}
                onChange={(e) =>
                  change((d) => {
                    d.captions[index].end_ms = Number(e.target.value);
                    d.captions[index].needs_review = true;
                  })
                }
              />
            </label>
            <label className="check-label">
              <input
                type="checkbox"
                checked={!caption.needs_review}
                onChange={(e) =>
                  change((d) => {
                    d.captions[index].needs_review = !e.target.checked;
                  })
                }
              />
              자막 검토 완료
            </label>
            <button
              type="button"
              onClick={() =>
                change((d) => {
                  d.captions.splice(index, 1);
                })
              }
            >
              삭제
            </button>
          </fieldset>
        ))}
        <section>
          <h2>수동 전사 · 원본 음성 시간</h2>
          <p className="muted">
            외부 전사는 연결하지 않았습니다. 원본 음성의 단어와 시간을 직접
            기록하세요. 저장된 시간은 수정하지 않고 새 항목으로 교정합니다.
          </p>
          {draft.words.map((word, index) => (
            <fieldset className="segment-row" key={word.id}>
              <legend>
                단어 {index + 1} · {word.start_ms}–{word.end_ms}ms
              </legend>
              <label>
                단어
                <input
                  value={word.text}
                  maxLength={100}
                  onChange={(e) =>
                    change((d) => {
                      d.words[index].text = e.target.value;
                    })
                  }
                />
              </label>
              <button
                type="button"
                disabled={locked}
                onClick={() =>
                  action("/timeline/cut-source", { word_ids: [word.id] })
                }
              >
                이 단어 구간 삭제
              </button>
              <button
                type="button"
                onClick={() =>
                  change((d) => {
                    d.words.splice(index, 1);
                    d.captions.forEach((caption) => {
                      caption.source_word_ids = caption.source_word_ids.filter(
                        (id) => id !== word.id,
                      );
                    });
                  })
                }
              >
                전사 항목 제거
              </button>
            </fieldset>
          ))}
          <button
            type="button"
            disabled={busy || !audio.length}
            onClick={() =>
              change((d) => {
                d.words.push({
                  id: crypto.randomUUID(),
                  asset_id: voice || audio[0].id,
                  text: "단어",
                  start_ms: 0,
                  end_ms: 500,
                  confidence: null,
                  origin: "manual",
                });
              })
            }
          >
            원본 단어 항목 추가
          </button>
          {draft.words.length > 0 && (
            <details>
              <summary>새 항목의 원본 시간 지정</summary>
              {draft.words
                .filter(
                  (word) =>
                    !saved.document.words.some((old) => old.id === word.id),
                )
                .map((word) => {
                  const index = draft.words.findIndex(
                    (item) => item.id === word.id,
                  );
                  return (
                    <fieldset className="segment-row" key={word.id}>
                      <legend>{word.text}</legend>
                      <label>
                        원본 음성
                        <select
                          value={word.asset_id}
                          onChange={(e) =>
                            change((d) => {
                              d.words[index].asset_id = e.target.value;
                            })
                          }
                        >
                          {audio.map((asset) => (
                            <option key={asset.id} value={asset.id}>
                              {asset.source}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        원본 시작 (ms)
                        <input
                          type="number"
                          min="0"
                          step="1"
                          value={word.start_ms}
                          onChange={(e) =>
                            change((d) => {
                              d.words[index].start_ms = Number(e.target.value);
                            })
                          }
                        />
                      </label>
                      <label>
                        원본 끝 (ms)
                        <input
                          type="number"
                          min="1"
                          step="1"
                          value={word.end_ms}
                          onChange={(e) =>
                            change((d) => {
                              d.words[index].end_ms = Number(e.target.value);
                            })
                          }
                        />
                      </label>
                    </fieldset>
                  );
                })}
            </details>
          )}
        </section>
        <div className="save-bar">
          <span>저장하면 이전 승인과 렌더의 최신 상태가 해제됩니다.</span>
          <button className="primary" disabled={busy || !dirty}>
            편집 내용 저장
          </button>
          {dirty && (
            <button
              type="button"
              onClick={() => {
                setDraft(saved.document);
                setDirty(false);
              }}
            >
              입력 취소
            </button>
          )}
        </div>
      </form>
      <section className="timeline-section">
        <div className="section-heading">
          <h2>타임라인</h2>
          <span>원본 시간과 출력 시간을 분리해 보관</span>
        </div>
        <div className="editor-toolbar">
          {(["voice", "music"] as const).map((track) => (
            <label key={track}>
              {track === "voice" ? "내레이션 음성" : "배경 음악"}
              <select
                value={track === "voice" ? voice : music}
                onChange={(e) =>
                  track === "voice"
                    ? setVoice(e.target.value)
                    : setMusic(e.target.value)
                }
              >
                <option value="">사용 안 함</option>
                {audio.map((asset) => (
                  <option key={asset.id} value={asset.id}>
                    {asset.source}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <button
            disabled={locked || !draft.scenes.length}
            onClick={() =>
              action("/timeline/from-storyboard", {
                voice_asset_id: voice || null,
                music_asset_id: music || null,
              })
            }
          >
            씬으로 타임라인 다시 만들기
          </button>
        </div>
        <p className="muted">
          다시 만들기는 저장된 씬과 선택한 음원으로 기존 트랙을 교체합니다.
          음원을 선택하지 않으면 무음 영상으로 검수합니다.
        </p>
        {draft.segments.map((segment, index) => (
          <fieldset className="segment-row" key={segment.id}>
            <legend>
              {segment.track} · {segment.asset_id.slice(0, 6)}
            </legend>
            {(
              [
                "source_in_ms",
                "source_out_ms",
                "timeline_in_ms",
                "timeline_out_ms",
              ] as const
            ).map((field, i) => (
              <label key={field}>
                {["원본 시작", "원본 끝", "출력 시작", "출력 끝"][i]} (ms)
                <input
                  type="number"
                  min="0"
                  step="1"
                  value={segment[field]}
                  onChange={(e) =>
                    change((d) => {
                      d.segments[index][field] = Number(e.target.value);
                    })
                  }
                />
              </label>
            ))}
          </fieldset>
        ))}
        {dirty && (
          <p className="warning">
            트랙 변경도 위의 ‘편집 내용 저장’으로 저장해 주세요. 원본과 출력
            구간의 길이는 같아야 합니다.
          </p>
        )}
        <form
          className="editor-toolbar"
          onSubmit={(e) => {
            e.preventDefault();
            const values = new FormData(e.currentTarget);
            action("/timeline/cut", {
              start_ms: Number(values.get("start")),
              end_ms: Number(values.get("end")),
            });
          }}
        >
          <label>
            삭제 시작 (ms)
            <input name="start" type="number" min="0" step="1" required />
          </label>
          <label>
            삭제 끝 (ms)
            <input name="end" type="number" min="1" step="1" required />
          </label>
          <button disabled={locked || !draft.segments.length}>
            모든 트랙에서 구간 삭제
          </button>
        </form>
        <p className="muted">
          구간 삭제 뒤 자막을 재검토하고, 목표 길이에 맞춰 장면을 보완하세요.
          원본 음성의 시간은 바뀌지 않습니다.
        </p>
      </section>
    </div>
  );
}

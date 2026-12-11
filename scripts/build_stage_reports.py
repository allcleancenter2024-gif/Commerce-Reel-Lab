"""Generate matching offline Markdown/HTML stage reports from sanitized records."""

import argparse
import os
import re
from datetime import date
from html import escape
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal
from urllib.parse import quote

from commerce_core.editing import StrictModel
from commerce_core.version import VERSION
from pydantic import Field, StringConstraints, model_validator

ROOT = Path(__file__).resolve().parents[1]
Line = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00-\x1f]+$"
    ),
]
CHECK_STATUS = {"passed": "통과", "blocked": "대기", "not_run": "미실행"}
STATUS = {"completed": "완료", "in_progress": "진행 중", "blocked": "대기"}


class Check(StrictModel):
    label: Line
    status: Literal["passed", "blocked", "not_run"]
    result: Line


class Evidence(StrictModel):
    label: Line
    path: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_./-]+$")]

    @model_validator(mode="after")
    def public_path(self):
        path = PurePosixPath(self.path)
        if (
            path.is_absolute()
            or ".." in path.parts
            or path.suffix not in {".md", ".html", ".json"}
            or not (self.path.startswith("docs/") or self.path in {"README.md", "CHANGELOG.md"})
        ):
            raise ValueError("Only public repository evidence paths are allowed")
        return self


class Stage(StrictModel):
    id: Annotated[str, StringConstraints(pattern=r"^s[0-9]{2}-[a-z0-9-]+$")]
    order: Annotated[int, Field(strict=True, ge=1, le=10000)]
    title: Line
    version: Annotated[str, StringConstraints(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]
    recorded_at: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
    status: Literal["completed", "in_progress", "blocked"]
    basis: Literal["historical", "current"]
    summary: Line
    outcomes: list[Line] = Field(min_length=1, max_length=30)
    checks: list[Check] = Field(min_length=1, max_length=30)
    blockers: list[Line] = Field(default_factory=list, max_length=30)
    next_step: Line
    gate_note: Line
    evidence: list[Evidence] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def completed_scope(self):
        date.fromisoformat(self.recorded_at)
        if self.status == "completed" and not any(c.status == "passed" for c in self.checks):
            raise ValueError("Completed stages need a passed verification")
        if self.status == "completed" and any(c.status == "blocked" for c in self.checks):
            raise ValueError("A blocked required check cannot be reported as completed")
        if self.status == "blocked" and not self.blockers:
            raise ValueError("A blocked stage must explain missing requirements")
        return self


def load_stages(root):
    paths = sorted((root / "docs/stages/records").glob("*.json"))
    if not paths:
        raise ValueError("Stage records are missing")
    stages = [Stage.model_validate_json(path.read_bytes()) for path in paths]
    if len({s.id for s in stages}) != len(stages) or len({s.order for s in stages}) != len(stages):
        raise ValueError("Duplicate stage IDs or order")
    for stage in stages:
        for evidence in stage.evidence:
            target = (root / evidence.path).resolve()
            if not target.is_relative_to(root.resolve()) or not target.is_file():
                raise ValueError("Stage evidence is missing or outside the repository")
    return sorted(stages, key=lambda stage: stage.order)


def href(root, output, target):
    return quote(Path(os.path.relpath(root / target, output.parent)).as_posix(), safe="/.-")


def md(value):
    return escape(value, quote=False).replace("|", r"\|").replace("[", r"\[").replace("]", r"\]")


def markdown(stage, root, output):
    title = "단계별 완료 보고서" if stage.status == "completed" else "단계별 진행 보고서"
    basis = (
        "기존 검증 기록 요약 · 이번 실행의 재시험 아님"
        if stage.basis == "historical"
        else "이번 실행 기록"
    )
    rows = "\n".join(
        f"| {md(c.label)} | {CHECK_STATUS[c.status]} | {md(c.result)} |" for c in stage.checks
    )
    evidence = "\n".join(f"- [{md(e.label)}]({href(root, output, e.path)})" for e in stage.evidence)
    blockers = (
        "\n".join("- " + md(item) for item in stage.blockers) or "- 이 단계의 추가 차단 조건 없음."
    )
    return (
        f"# {title} — {md(stage.title)}\n\n"
        f"상태: **{STATUS[stage.status]}** | 제품 버전: **{stage.version}** | "
        f"기록일: {stage.recorded_at}\n\n"
        f"근거 범위: {basis}\n\n{md(stage.summary)}\n\n## 처리 결과\n\n"
        + "\n".join("- " + md(item) for item in stage.outcomes)
        + f"\n\n## 검증\n\n| 항목 | 상태 | 관측 결과 |\n|---|---|---|\n{rows}\n\n"
        f"## 조건 및 남은 작업\n\n{blockers}\n\n다음 단계: {md(stage.next_step)}\n\n"
        f"출시 게이트: {md(stage.gate_note)}\n\n## 근거 문서\n\n{evidence}\n\n"
        f"[반응형 대시보드]({stage.id}.html) · [전체 단계 목록](../index.html)\n\n"
        "이 문서는 해당 단계 JSON에서 생성됩니다. 수정 후 보고서 생성·일치 검사를 실행하세요.\n"
    )


def shell(title, body, version):
    template = (ROOT / "docs/stages/report-template.html").read_text(encoding="utf-8")
    values = {"TITLE": escape(title), "VERSION": escape(version), "BODY": body}
    return re.sub(r"\{\{(TITLE|VERSION|BODY)\}\}", lambda match: values[match[1]], template)


def stage_html(stage, root, output):
    checks = "".join(
        f'<tr><th scope="row">{escape(c.label)}</th>'
        f'<td data-label="상태">{CHECK_STATUS[c.status]}</td>'
        f'<td data-label="관측 결과">{escape(c.result)}</td></tr>'
        for c in stage.checks
    )
    items = "".join(f"<li>{escape(item)}</li>" for item in stage.outcomes)
    blockers = (
        "".join(f"<li>{escape(item)}</li>" for item in stage.blockers)
        or "<li>이 단계의 추가 차단 조건 없음.</li>"
    )
    links = "".join(
        f'<li><a href="{escape(href(root, output, e.path))}">{escape(e.label)}</a></li>'
        for e in stage.evidence
    )
    basis = (
        "기존 검증 기록 요약 · 이번 실행의 재시험 아님"
        if stage.basis == "historical"
        else "이번 실행 기록"
    )
    body = (
        f'<nav aria-label="보고서 이동"><a href="../index.html">전체 단계 목록</a>'
        f'<a href="{stage.id}.md">Markdown 보고서</a></nav>'
        f'<header class="hero"><p class="stage-id">단계 {stage.order:02}</p>'
        f'<h1>{escape(stage.title)}</h1><p class="lead">{escape(stage.summary)}</p>'
        f'<div class="meta"><span class="badge {stage.status}">{STATUS[stage.status]}</span>'
        f"<span>기록일 {stage.recorded_at}</span><span>{basis}</span></div></header>"
        f'<div class="gate"><strong>출시 게이트</strong><p>{escape(stage.gate_note)}</p></div>'
        f'<div class="split"><section><h2>처리 결과</h2><ul class="outcomes">{items}</ul></section>'
        f"<aside><h2>다음 단계</h2><p>{escape(stage.next_step)}</p><h3>조건 및 남은 작업</h3>"
        f"<ul>{blockers}</ul></aside></div>"
        '<section><h2>검증 기록</h2><div class="table-wrap" role="region" '
        'aria-label="검증 결과" tabindex="0">'
        "<table><caption>단계의 검증 범위와 관측 결과</caption>"
        "<thead><tr><th>항목</th><th>상태</th>"
        f"<th>관측 결과</th></tr></thead><tbody>{checks}</tbody></table></div></section>"
        f"<section><h2>근거 문서</h2><ul>{links}</ul></section>"
    )
    return shell(stage.title, body, stage.version)


def index_html(stages):
    latest = stages[-1]
    done = sum(s.status == "completed" for s in stages)
    blocked = sum(s.status == "blocked" for s in stages)
    rows = []
    for stage in stages:
        rows.append(
            f'<article class="stage-row" data-status="{stage.status}">'
            f'<div class="number">{stage.order:02}</div><div><div class="row-meta">'
            f'<span class="badge {stage.status}">{STATUS[stage.status]}</span>'
            f"<span>v{stage.version}</span><span>{stage.recorded_at}</span></div>"
            f'<h2><a href="reports/{stage.id}.html">{escape(stage.title)}</a></h2>'
            f"<p>{escape(stage.summary)}</p><details><summary>범위와 다음 작업</summary>"
            f"<p>{escape(stage.next_step)}</p><p>{escape(stage.gate_note)}</p></details></div>"
            f'<div class="report-links"><a href="reports/{stage.id}.html">대시보드</a>'
            f'<a href="reports/{stage.id}.md">Markdown</a></div></article>'
        )
    body = (
        '<header class="hero"><p class="stage-id">Commerce Reel Lab · 단계별 완료 보고서</p>'
        '<h1>제작 도구의 진행 기록</h1><p class="lead">'
        "완료한 작업과 실제 시험에 필요한 조건을 함께 확인합니다.</p>"
        f'<div class="meta"><span>기록 {len(stages)}개</span><span>완료 {done}개</span>'
        f"<span>대기 {blocked}개</span></div></header>"
        '<div class="gate"><strong>현재 출시 게이트</strong>'
        f"<p>{escape(latest.gate_note)}</p></div>"
        '<section aria-labelledby="stages"><div class="toolbar"><h2 id="stages">단계 원장</h2>'
        '<label>상태 보기 <select id="status-filter"><option value="all">전체</option>'
        '<option value="completed">완료</option><option value="in_progress">진행 중</option>'
        '<option value="blocked">대기</option></select></label></div>'
        '<p id="filter-result" role="status" aria-live="polite">전체 단계를 표시합니다.</p>'
        + "".join(rows)
        + "</section>"
    )
    return shell("단계별 완료 보고서", body, latest.version)


def artifacts(root):
    stages = load_stages(root)
    if stages[-1].version != VERSION:
        raise ValueError("Latest stage version differs from the product version")
    for stage in stages:
        base = root / "docs/stages/reports" / stage.id
        yield base.with_suffix(".md"), markdown(stage, root, base.with_suffix(".md"))
        yield base.with_suffix(".html"), stage_html(stage, root, base.with_suffix(".html"))
    yield root / "docs/stages/index.html", index_html(stages)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        results = list(artifacts(ROOT))
        for path, content in results:
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError("Generated output crosses the repository boundary")
            if args.check:
                if not path.exists() or path.read_text(encoding="utf-8") != content:
                    raise ValueError("Stage report drift: " + path.relative_to(ROOT).as_posix())
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
    except (OSError, ValueError):
        parser.exit(
            2, "STAGE_REPORT_INPUT_OR_OUTPUT_INVALID; check records, evidence and generated files\n"
        )
    action = "check passed" if args.check else "generation complete"
    print(f"Stage report {action}: {len(results)} files")


if __name__ == "__main__":
    main()

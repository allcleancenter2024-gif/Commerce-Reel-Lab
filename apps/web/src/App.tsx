import { useCallback, useMemo, useState } from "react";
import { createApi } from "./api";
import type { ProjectList, ProjectRead } from "./api";
import { Brand, Login, NewProject } from "./components";
import { Workspace } from "./Workspace";

export function App() {
  const [token, setToken] = useState("");
  const [projects, setProjects] = useState<ProjectRead[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const api = useMemo(() => createApi(token), [token]);
  const updated = useCallback(
    (project: ProjectRead) =>
      setProjects((items) =>
        items.map((item) => (item.id === project.id ? project : item)),
      ),
    [],
  );
  async function connect(value: string) {
    const result = await createApi(value).json<ProjectList>(
      "/projects?limit=100",
    );
    setProjects(result.items);
    setToken(value);
    setSelected(result.items[0]?.id ?? null);
  }
  if (!token) return <Login onConnect={connect} />;
  return (
    <div className="app-shell">
      <header className="app-header">
        <Brand />
        <div className="header-actions">
          <span className="connection">
            <span />
            로컬 연결됨
          </span>
          <button
            onClick={() => {
              setToken("");
              setProjects([]);
              setSelected(null);
            }}
          >
            연결 해제
          </button>
        </div>
      </header>
      <aside className="sidebar">
        <div className="side-heading">
          <h2>프로젝트</h2>
          <span>{projects.length}</span>
        </div>
        <button
          className="primary new-project"
          onClick={() => setCreating(true)}
        >
          ＋ 새 프로젝트
        </button>
        <nav aria-label="프로젝트 목록">
          {projects.map((project) => (
            <button
              key={project.id}
              className={
                "project-link " + (selected === project.id ? "selected" : "")
              }
              aria-current={selected === project.id ? "page" : undefined}
              onClick={() => setSelected(project.id)}
            >
              <span className="project-frame">
                {project.target_duration_ms / 1000}
                <small>초</small>
              </span>
              <span>
                <strong>{project.target_duration_ms / 1000}초 프로젝트</strong>
                <small>
                  {new Date(project.created_at).toLocaleDateString("ko-KR")}{" "}
                  <code>{project.id.slice(0, 6)}</code>
                </small>
              </span>
            </button>
          ))}
        </nav>
        <p className="sidebar-note">
          승인된 자료와 근거가
          <br />
          영상 제작의 출발점입니다.
        </p>
      </aside>
      <main className="main-area" id="main" tabIndex={-1}>
        {selected ? (
          <Workspace
            key={selected}
            api={api}
            id={selected}
            onUpdated={updated}
          />
        ) : (
          <section className="empty-workspace">
            <div className="empty-film" aria-hidden="true">
              ▤
            </div>
            <h1>첫 프로젝트를 시작하세요</h1>
            <p>
              15초 또는 30초를 선택하고
              <br />
              상품 정보와 원본 자료를 모아 보세요.
            </p>
            <button className="primary" onClick={() => setCreating(true)}>
              프로젝트 만들기
            </button>
          </section>
        )}
      </main>
      {creating && (
        <NewProject
          api={api}
          onClose={() => setCreating(false)}
          onCreated={(project) => {
            setProjects((items) => [project, ...items]);
            setSelected(project.id);
            setCreating(false);
          }}
        />
      )}
    </div>
  );
}

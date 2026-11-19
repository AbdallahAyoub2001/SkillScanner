import React, { useEffect, useRef, useState } from "react";
import { request, droppedFiles } from "./api";
import "./styles.css";
import { Result } from "./Result";
import { FunModeUpload } from "./FunModeUpload";

export function App() {
  const [files, setFiles] = useState([]),
    [skill, setSkill] = useState(null),
    [result, setResult] = useState(null);
  const [phase, setPhase] = useState("empty"),
    [error, setError] = useState(""),
    [health, setHealth] = useState("checking");
  const [dragging, setDragging] = useState(false),
    [funMode, setFunMode] = useState(false);
  const picker = useRef(),
    folder = useRef(),
    active = useRef(),
    heading = useRef();
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/health", { signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((d) => setHealth(d.model_status))
      .catch((e) => {
        if (e.name !== "AbortError") setHealth("offline");
      });
    return () => {
      controller.abort();
      active.current?.abort();
    };
  }, []);
  async function select(next) {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setFiles(next);
    setResult(null);
    setSkill(null);
    setError("");
    if (!next.length) {
      setPhase("empty");
      return;
    }
    setPhase("validating");
    try {
      if (
        next.length > 100 ||
        next.reduce((sum, f) => sum + f.size, 0) > 10 * 1024 * 1024
      )
        throw Error("Choose up to 100 files, totaling no more than 10 MB.");
      const data = await request("validate", next, controller.signal);
      setSkill(data);
      setPhase("ready");
    } catch (e) {
      if (e.name !== "AbortError") {
        setError(e.message);
        setPhase("error");
      }
    }
  }
  async function analyze() {
    const controller = new AbortController();
    active.current = controller;
    setPhase("analyzing");
    setError("");
    try {
      setResult(await request("analyze", files, controller.signal));
      setPhase("done");
      setTimeout(() => heading.current?.focus(), 0);
    } catch (e) {
      if (e.name !== "AbortError") {
        setError(e.message);
        setPhase("error");
      }
    }
  }
  function reset() {
    active.current?.abort();
    setFiles([]);
    setSkill(null);
    setResult(null);
    setError("");
    setPhase("empty");
  }
  async function handleRegularDrop(event) {
    event.preventDefault();
    setDragging(false);
    if (busy) return;
    try {
      await select(await droppedFiles(Array.from(event.dataTransfer.items)));
    } catch (err) {
      setError(err.message);
    }
  }
  const busy = phase === "validating" || phase === "analyzing";
  const currentStep = result ? 3 : skill ? 2 : 1;
  const status =
    health === "ready"
      ? "Model connected"
      : health === "checking"
        ? "Connecting…"
        : health === "offline"
          ? "API unavailable"
          : "Model not connected";
  return (
    <div className="shell">
      <header>
        <a className="brand" href="/" aria-label="Skill Scanner home">
          <span className="brandmark">SC</span> Skill Scanner
          <span className="edition">Security workspace</span>
        </a>
        <span className={`connection ${health === "ready" ? "online" : ""}`}>
          <i />
          {status}
        </span>
      </header>
      <main>
        <section className="product-hero" aria-label="About Skill Scanner">
          <div className="product-copy">
            <div className="product-heading">
              <div className="product-icon" aria-hidden="true">
                <svg viewBox="0 0 64 64" fill="none">
                  <path
                    d="M32 7 51 15v15c0 13-8 22-19 27C21 52 13 43 13 30V15L32 7Z"
                    stroke="currentColor"
                    strokeWidth="3"
                  />
                  <path
                    d="m24 31 6 6 12-13"
                    stroke="currentColor"
                    strokeWidth="4"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </div>
              <div>
                <h1>Skill Scanner</h1>
              </div>
            </div>
            <p className="product-description">
              Know more about the skills you install. Check a skill and its
              scripts for patterns of risk with machine learning.
            </p>
            {/* <a className="hero-action" href="#inspection">
              {result ? "View your results" : "Start an inspection"}
            </a> */}
            <div className="product-facts">
              <span>
                <strong>3 classifications</strong>Normal, Suspicious, Malicious
              </span>
              <span>
                <strong>Text-only analysis</strong>Your scripts are never run
              </span>
            </div>
          </div>
          <div className="file-art" aria-hidden="true">
            <div className="art-file art-script">
              <span>PY</span>
              <b>scripts/</b>
              <i />
              <i />
              <i />
            </div>
            <div className="art-file art-skill">
              <span>MD</span>
              <b>SKILL.md</b>
              <i />
              <i />
              <i />
              <div className="art-check">✓</div>
            </div>
            <div className="art-file art-config">
              <span>{"{ }"}</span>
              <b>config.json</b>
              <i />
              <i />
            </div>
          </div>
        </section>
        <div className="workspace">
          <section
            id="inspection"
            className="inspection"
            aria-label="Skill inspection"
          >
            <div className="panel-heading">
              <div className="panel-title">
                <span>{result ? "Your results" : "Inspect your skill"}</span>
                {!result && (
                  <button
                    type="button"
                    className={`fun-toggle ${funMode ? "enabled" : ""}`}
                    aria-pressed={funMode}
                    onClick={() => {
                      setFunMode((enabled) => !enabled);
                      setError("");
                    }}
                  >
                    <span className="switch-track" aria-hidden="true">
                      <span />
                    </span>
                    fun mode
                  </button>
                )}
              </div>
              <span>{result ? "Analysis report" : "UTF-8 · 10 MB total"}</span>
            </div>
            <ol className="inspection-steps" aria-label="Inspection steps">
              {[
                ["Select files", "SKILL.md and supporting scripts"],
                ["Run an inspection", "Analyze with the trained model"],
                ["Review results", "Classification and contributing features"],
              ].map(([title, description], index) => {
                const step = index + 1;
                return (
                  <li
                    key={title}
                    className={
                      step < currentStep
                        ? "complete"
                        : step === currentStep
                          ? "active"
                          : ""
                    }
                    aria-current={step === currentStep ? "step" : undefined}
                  >
                    <span className="step-number" aria-hidden="true">
                      {step < currentStep ? "✓" : step}
                    </span>
                    <div>
                      <strong>{title}</strong>
                      <span>{description}</span>
                    </div>
                  </li>
                );
              })}
            </ol>
            {result ? (
              <Result result={result} heading={heading} reset={reset} />
            ) : (
              <>
                {funMode ? (
                  <FunModeUpload
                    files={files}
                    phase={phase}
                    onSelect={select}
                    onMiss={setError}
                    onChooseFiles={() => picker.current?.click()}
                    onChooseFolder={() => folder.current?.click()}
                  />
                ) : (
                  <div
                    className={`drop-zone ${dragging ? "dragging" : ""}`}
                    onDragOver={(e) => {
                      e.preventDefault();
                      if (!busy) setDragging(true);
                    }}
                    onDragLeave={(e) => {
                      if (!e.currentTarget.contains(e.relatedTarget))
                        setDragging(false);
                    }}
                    onDrop={handleRegularDrop}
                  >
                    <div className="upload-actions">
                      <button
                        className="primary"
                        disabled={busy}
                        onClick={() => picker.current.click()}
                      >
                        Choose files <span>↑</span>
                      </button>
                      <button
                        className="secondary"
                        disabled={busy}
                        onClick={() => folder.current.click()}
                      >
                        Choose folder
                      </button>
                    </div>
                    <small>One skill · Up to 100 files</small>
                    {!files.length && (
                      <div className="empty-files">
                        <div className="empty-message">
                          <span className="empty-symbol" aria-hidden="true">
                            ↑
                          </span>
                          <div>
                            <h2>Drag your skill folder here</h2>
                            <p>
                              Or choose files to include SKILL.md and its
                              supporting scripts.
                            </p>
                          </div>
                        </div>
                        <div className="empty-hint">
                          <strong>Start with SKILL.md</strong>
                          <span>
                            Include the scripts and text files it depends on.
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                )}
                <input
                  ref={picker}
                  aria-label="Choose skill files"
                  type="file"
                  multiple
                  hidden
                  onChange={(e) => {
                    select(Array.from(e.target.files));
                    e.target.value = "";
                  }}
                />
                <input
                  ref={folder}
                  aria-label="Choose skill folder"
                  type="file"
                  multiple
                  webkitdirectory=""
                  hidden
                  onChange={(e) => {
                    select(Array.from(e.target.files));
                    e.target.value = "";
                  }}
                />
                {files.length > 0 && (
                  <div className="file-list">
                    <div className="list-heading">
                      <span>
                        {files.length} FILE{files.length !== 1 ? "S" : ""} /{" "}
                        {(
                          files.reduce((sum, f) => sum + f.size, 0) / 1024
                        ).toFixed(1)}{" "}
                        KB
                      </span>
                      <button
                        disabled={busy}
                        className="text-button"
                        onClick={reset}
                      >
                        Clear all
                      </button>
                    </div>
                    {files.map((file, i) => (
                      <div className="file-row" key={`${file.name}-${i}`}>
                        <span className="extension">
                          {file.name.split(".").pop()}
                        </span>
                        <span className="filename">
                          {file.relativePath ||
                            file.webkitRelativePath ||
                            file.name}
                        </span>
                        <span>{(file.size / 1024).toFixed(1)} KB</span>
                        <button
                          disabled={busy}
                          aria-label={`Remove ${file.name}`}
                          onClick={() =>
                            select(files.filter((_, j) => j !== i))
                          }
                        >
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                )}
                <div aria-live="polite">
                  {busy && (
                    <div className="progress">
                      <span className="spinner" />
                      {phase === "validating"
                        ? "Validating files and reading skill metadata…"
                        : `Analyzing ${skill?.name}…`}
                      <button className="text-button" onClick={reset}>
                        Cancel
                      </button>
                    </div>
                  )}
                </div>
                {error && (
                  <div className="error" role="alert">
                    <strong>Inspection needs your attention.</strong>
                    <p>{error}</p>
                  </div>
                )}
                {skill && !busy && (
                  <div className="panel-actions">
                    <span className="validated">✓ Files validated</span>
                    <button className="primary" onClick={analyze}>
                      Inspect skill <span>→</span>
                    </button>
                  </div>
                )}
                {!files.length && (
                  <div className="desk-note">
                    <span>Required</span>
                    <p>
                      Include a <code>SKILL.md</code> with a name and
                      description in its YAML front matter, plus the scripts it
                      uses.
                    </p>
                  </div>
                )}
              </>
            )}
          </section>
        </div>
        <section className="result-guide" aria-labelledby="guide-title">
          <h2 id="guide-title">What your classification means</h2>
          <div className="classification-guide">
            <div>
              <h3>
                <span className="class-dot normal" />
                Normal
              </h3>
              <p>Patterns consistent with ordinary skill behavior.</p>
            </div>
            <div>
              <h3>
                <span className="class-dot suspicious" />
                Suspicious
              </h3>
              <p>Concerning patterns that need closer review.</p>
            </div>
            <div>
              <h3>
                <span className="class-dot malicious" />
                Malicious
              </h3>
              <p>
                Patterns associated with harmful behavior. Treat the skill with
                caution.
              </p>
            </div>
          </div>
          <p className="guide-note">
            Model predictions support your review; they do not certify that a
            skill is safe.
          </p>
        </section>
      </main>
      <footer>
        <span>Skill Scanner</span>
        <span>All rights reserved.</span>
      </footer>
    </div>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";

type ToolId = "optimize" | "docs" | "compress" | "handoff";

type WorkspaceSnapshot = {
  id: string;
  createdAt: string;
  activeTool: ToolId;
  provider: string;
  model: string;
  effort: string;
  promptInput: string;
  docIdInput: string;
  maxTokens: number;
  sourceProvider: string;
  sourceModel: string;
  targetProvider: string;
  targetModel: string;
  handoffLookupId: string;
  outputTitle: string;
  outputSubtitle: string;
  outputContent: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const STORAGE_KEY = "relaylm_workspaces_v1";
const MAX_SNAPSHOTS = 20;

const TOOL_META: Record<
  ToolId,
  { label: string; bannerTitle: string; bannerDesc: string; placeholder: string; cta: string }
> = {
  optimize: {
    label: "Prompt Optimizer",
    bannerTitle: "Prompt Optimizer",
    bannerDesc: "Shape your prompt for selected models and reasoning levels.",
    placeholder: "Enter a raw prompt to structure and optimize (e.g., explain fastapi)...",
    cta: "Optimize Prompt →",
  },
  docs: {
    label: "Smart Doc Links",
    bannerTitle: "Smart Doc Links",
    bannerDesc: "Upload a PDF/TXT/MD file or fetch an existing document ID by question.",
    placeholder: "Ask a question about your uploaded document...",
    cta: "Query Document →",
  },
  compress: {
    label: "Context Pruner",
    bannerTitle: "Context Pruner",
    bannerDesc: "Compress long conversation transcripts to fit target token budgets.",
    placeholder: "Paste a long conversation or context block to prune...",
    cta: "Compress Context →",
  },
  handoff: {
    label: "Model Handoff",
    bannerTitle: "Model Handoff",
    bannerDesc: "Package workspace context and state to continue in another model.",
    placeholder: "Paste current thread state, goals, and constraints for handoff...",
    cta: "Create Handoff →",
  },
};

async function readApiError(res: Response, fallbackLabel: string): Promise<string> {
  try {
    const data = await res.json();
    if (Array.isArray(data?.detail)) {
      const details = data.detail
        .map((d: { loc?: string[]; msg?: string }) => `${(d.loc || []).join(".")}: ${d.msg}`)
        .join(" | ");
      return `${fallbackLabel} (${res.status}): ${details}`;
    }
    if (typeof data?.detail === "string") {
      return `${fallbackLabel} (${res.status}): ${data.detail}`;
    }
  } catch {
    // ignore JSON parse errors
  }
  return `${fallbackLabel} (${res.status})`;
}

function formatDocResponse(docData: Record<string, unknown>): string {
  if (typeof docData.answer === "string" && docData.answer.trim()) return docData.answer;
  if (typeof docData.summary === "string" && docData.summary.trim()) return docData.summary;

  if (Array.isArray(docData.sections) && docData.sections.length > 0) {
    return docData.sections
      .map((sec, idx) => {
        if (typeof sec === "string") return `Section ${idx + 1}\n${sec}`;
        const obj = sec as Record<string, unknown>;
        const heading = obj.heading || obj.title || `Section ${idx + 1}`;
        const text = obj.text || obj.content || JSON.stringify(obj, null, 2);
        return `${heading}\n${text}`;
      })
      .join("\n\n");
  }

  if (Array.isArray(docData.chunks) && docData.chunks.length > 0) {
    return docData.chunks.join("\n\n");
  }

  return JSON.stringify(docData, null, 2);
}

function loadSavedWorkspaces(): WorkspaceSnapshot[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export default function RelayLMWorkspace() {
  const [activeTool, setActiveTool] = useState<ToolId>("optimize");
  const [apiConnected, setApiConnected] = useState<boolean>(false);
  const [workspaceVersion, setWorkspaceVersion] = useState<number>(0);
  const [savedWorkspaces, setSavedWorkspaces] = useState<WorkspaceSnapshot[]>([]);

  // Shared optimizer controls
  const [provider, setProvider] = useState("gemini");
  const [model, setModel] = useState("gemini-2.5-flash");
  const [effort, setEffort] = useState("medium");

  // Shared composer & tool inputs
  const [promptInput, setPromptInput] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docIdInput, setDocIdInput] = useState("");
  const [maxTokens, setMaxTokens] = useState(800);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Handoff fields
  const [sourceProvider, setSourceProvider] = useState("gemini");
  const [sourceModel, setSourceModel] = useState("gemini-2.5-flash");
  const [targetProvider, setTargetProvider] = useState("anthropic");
  const [targetModel, setTargetModel] = useState("claude-sonnet-4-5");
  const [handoffLookupId, setHandoffLookupId] = useState("");

  // Output state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [outputTitle, setOutputTitle] = useState("");
  const [outputSubtitle, setOutputSubtitle] = useState("");
  const [outputContent, setOutputContent] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setSavedWorkspaces(loadSavedWorkspaces());
  }, []);

  useEffect(() => {
    let mounted = true;
    fetch(`${API_BASE}/health`)
      .then((res) => {
        if (mounted) setApiConnected(res.ok);
      })
      .catch(() => {
        if (mounted) setApiConnected(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const persistWorkspaces = (items: WorkspaceSnapshot[]) => {
    setSavedWorkspaces(items);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    } catch {
      // ignore storage quota errors
    }
  };

  const handleResetWorkspace = () => {
    const hasContent =
      Boolean(outputContent.trim()) ||
      Boolean(promptInput.trim()) ||
      Boolean(docIdInput.trim()) ||
      Boolean(handoffLookupId.trim());

    if (hasContent) {
      const snapshot: WorkspaceSnapshot = {
        id: `${Date.now()}`,
        createdAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        activeTool,
        provider,
        model,
        effort,
        promptInput,
        docIdInput,
        maxTokens,
        sourceProvider,
        sourceModel,
        targetProvider,
        targetModel,
        handoffLookupId,
        outputTitle: outputTitle || TOOL_META[activeTool].label,
        outputSubtitle,
        outputContent,
      };
      const next = [snapshot, ...savedWorkspaces].slice(0, MAX_SNAPSHOTS);
      persistWorkspaces(next);
    }

    setActiveTool("optimize");
    setProvider("gemini");
    setModel("gemini-2.5-flash");
    setEffort("medium");
    setPromptInput("");
    setDocFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
    setDocIdInput("");
    setMaxTokens(800);
    setSourceProvider("gemini");
    setSourceModel("gemini-2.5-flash");
    setTargetProvider("anthropic");
    setTargetModel("claude-sonnet-4-5");
    setHandoffLookupId("");
    setOutputContent("");
    setOutputTitle("");
    setOutputSubtitle("");
    setError(null);
    setCopied(false);
    setLoading(false);
    setWorkspaceVersion((v) => v + 1);
  };

  const handleRestoreWorkspace = (snap: WorkspaceSnapshot) => {
    setActiveTool(snap.activeTool);
    setProvider(snap.provider);
    setModel(snap.model);
    setEffort(snap.effort);
    setPromptInput(snap.promptInput);
    setDocFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
    setDocIdInput(snap.docIdInput);
    setMaxTokens(snap.maxTokens);
    setSourceProvider(snap.sourceProvider);
    setSourceModel(snap.sourceModel);
    setTargetProvider(snap.targetProvider);
    setTargetModel(snap.targetModel);
    setHandoffLookupId(snap.handoffLookupId);
    setOutputTitle(snap.outputTitle);
    setOutputSubtitle(snap.outputSubtitle);
    setOutputContent(snap.outputContent);
    setError(null);
    setCopied(false);
    setWorkspaceVersion((v) => v + 1);
  };

  const handleDeleteWorkspace = (id: string) => {
    const next = savedWorkspaces.filter((item) => item.id !== id);
    persistWorkspaces(next);
  };

  const handleCopy = async () => {
    if (!outputContent) return;
    await navigator.clipboard.writeText(outputContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleExportMarkdown = () => {
    if (!outputContent) return;
    const blob = new Blob([outputContent], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `relaylm-${activeTool}-${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleSendToHandoff = () => {
    if (!outputContent) return;
    setActiveTool("handoff");
    setPromptInput(outputContent);
    setError(null);
  };

  const handleRun = async () => {
    setLoading(true);
    setError(null);

    try {
      if (activeTool === "optimize") {
        if (!promptInput.trim()) throw new Error("Enter a prompt to optimize.");
        const res = await fetch(`${API_BASE}/optimize`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            prompt: promptInput,
            provider,
            model,
            reasoning_effort: effort,
          }),
        });
        if (!res.ok) throw new Error(await readApiError(res, "Optimize failed"));
        const data = await res.json();
        setOutputTitle(`Optimized Prompt · ${provider.toUpperCase()}`);
        setOutputSubtitle(`${model} · ${effort}`);
        setOutputContent(data.optimized_prompt || JSON.stringify(data, null, 2));
      } else if (activeTool === "docs") {
        let activeDocId = docIdInput.trim();

        if (docFile) {
          const formData = new FormData();
          formData.append("file", docFile);
          const uploadRes = await fetch(`${API_BASE}/upload`, {
            method: "POST",
            body: formData,
          });
          if (!uploadRes.ok) throw new Error(await readApiError(uploadRes, "Upload failed"));
          const uploadData = await uploadRes.json();
          activeDocId = uploadData.doc_id;
          setDocIdInput(activeDocId);
        }

        if (!activeDocId) {
          throw new Error("Upload a document or paste an existing Document ID.");
        }

        const queryParam = promptInput.trim()
          ? `?query=${encodeURIComponent(promptInput.trim())}`
          : "";
        const docRes = await fetch(`${API_BASE}/doc/${encodeURIComponent(activeDocId)}${queryParam}`);
        if (!docRes.ok) throw new Error(await readApiError(docRes, "Document query failed"));
        const docData = (await docRes.json()) as Record<string, unknown>;

        setOutputTitle(`Document Context · ${activeDocId}`);
        setOutputSubtitle(
          typeof docData.query === "string" && docData.query
            ? `Query: ${docData.query}`
            : "Retrieved sections"
        );
        setOutputContent(formatDocResponse(docData));
      } else if (activeTool === "compress") {
        if (!promptInput.trim()) throw new Error("Paste conversation text to compress.");
        const budget = Math.max(100, Number(maxTokens) || 800);

        const res = await fetch(`${API_BASE}/compress-context`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            context: promptInput,
            target_tokens: budget,
          }),
        });
        if (!res.ok) throw new Error(await readApiError(res, "Compression failed"));
        const data = await res.json();

        setOutputTitle("Pruned Context");
        setOutputSubtitle(`Target budget: ${budget} tokens`);
        setOutputContent(
          String(
            data.compressed_context ||
              data.compressed_text ||
              data.summary ||
              JSON.stringify(data, null, 2)
          )
        );
      } else if (activeTool === "handoff") {
        if (handoffLookupId.trim() && !promptInput.trim()) {
          const res = await fetch(`${API_BASE}/handoff/${encodeURIComponent(handoffLookupId.trim())}`);
          if (!res.ok) throw new Error(await readApiError(res, "Handoff lookup failed"));
          const data = await res.json();
          setOutputTitle(`Loaded Handoff · ${handoffLookupId.trim()}`);
          setOutputSubtitle(
            `${data.source_provider || ""}/${data.source_model || ""} → ${data.target_provider || ""}/${data.target_model || ""}`
          );
          setOutputContent(
            String(
              data.handoff_prompt || data.conversation || data.summary || JSON.stringify(data, null, 2)
            )
          );
        } else {
          if (!promptInput.trim()) {
            throw new Error("Enter conversation context to hand off, or provide a Handoff ID to load.");
          }

          const res = await fetch(`${API_BASE}/handoff`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              source_provider: sourceProvider,
              source_model: sourceModel,
              target_provider: targetProvider,
              target_model: targetModel,
              conversation: promptInput,
            }),
          });
          if (!res.ok) throw new Error(await readApiError(res, "Handoff creation failed"));
          const data = await res.json();

          const handoffId = String(data.handoff_id || data.id || "");
          if (handoffId) setHandoffLookupId(handoffId);
          setOutputTitle(`Handoff Ready · ${handoffId || "Created"}`);
          setOutputSubtitle(`${sourceProvider}/${sourceModel} → ${targetProvider}/${targetModel}`);
          setOutputContent(
            String(data.handoff_prompt || data.summary || JSON.stringify(data, null, 2))
          );
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed.");
    } finally {
      setLoading(false);
    }
  };

  const meta = TOOL_META[activeTool];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <div className="sidebar-brand">
            <h1>RelayLM</h1>
            <p>One backend. Multiple models.</p>
          </div>

          <button type="button" className="new-workspace-btn" onClick={handleResetWorkspace}>
            + New Workspace
          </button>

          <div className="nav-section-label">Tools</div>
          <nav className="nav-list">
            {(Object.keys(TOOL_META) as ToolId[]).map((toolId) => (
              <button
                key={toolId}
                type="button"
                className={`nav-item ${activeTool === toolId ? "active" : ""}`}
                onClick={() => {
                  setActiveTool(toolId);
                  setError(null);
                }}
              >
                <span>{TOOL_META[toolId].label}</span>
                {activeTool === toolId && <span className="nav-dot" />}
              </button>
            ))}
          </nav>

          {savedWorkspaces.length > 0 && (
            <div style={{ marginTop: "1.25rem" }}>
              <div className="nav-section-label">Recent Workspaces</div>
              <div className="nav-list">
                {savedWorkspaces.map((snap) => (
                  <div
                    key={snap.id}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "0.25rem",
                    }}
                  >
                    <button
                      type="button"
                      className="nav-item"
                      onClick={() => handleRestoreWorkspace(snap)}
                      title={`${snap.outputTitle} (${snap.createdAt})`}
                    >
                      <span
                        style={{
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {snap.outputTitle || TOOL_META[snap.activeTool].label}
                      </span>
                      <span style={{ fontSize: "0.72rem", opacity: 0.7 }}>{snap.createdAt}</span>
                    </button>
                    <button
                      type="button"
                      className="ghost-btn"
                      style={{ padding: "0.35rem 0.5rem" }}
                      onClick={() => handleDeleteWorkspace(snap.id)}
                      aria-label="Delete saved workspace"
                      title="Delete saved workspace"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="sidebar-footer">
          <a href={`${API_BASE}/docs`} target="_blank" rel="noreferrer" className="docs-link">
            <span>API Docs (localhost:8000)</span>
            <span>↗</span>
          </a>
          <div className="user-badge">
            <div className="user-avatar">MR</div>
            <span className="user-name">Rehan</span>
          </div>
        </div>
      </aside>

      <main key={workspaceVersion} className="main-area">
        <header className="top-bar">
          <div className="top-pill">
            <span>Target:</span>
            <strong>
              {provider} ({model})
            </strong>
          </div>
          <div className="top-pill">
            <span>Effort:</span>
            <strong>{effort}</strong>
          </div>
          <div className={`top-pill ${apiConnected ? "status-pill-live" : "status-pill-offline"}`}>
            <span className="status-dot" />
            <span>{apiConnected ? "Connected to API" : "API Offline"}</span>
          </div>
        </header>

        <div className="workspace-container">
          <div className="hero-header">
            <h2>Move between models without losing the thread.</h2>
            <p>Shape prompts, extract document context, trim token budgets, or hand over to another model.</p>
          </div>

          <section className="output-stream">
            {outputContent ? (
              <>
                <div className="output-meta-line">
                  <span className="output-title">{outputTitle}</span>
                  {outputSubtitle && (
                    <>
                      <span className="output-meta-dot">•</span>
                      <span>{outputSubtitle}</span>
                    </>
                  )}
                </div>

                <div className="output-prose">{outputContent}</div>

                <div className="output-actions">
                  <button type="button" className="ghost-btn" onClick={handleCopy}>
                    {copied ? "Copied" : "Copy Prompt"}
                  </button>
                  <button type="button" className="ghost-btn" onClick={handleExportMarkdown}>
                    Export .md
                  </button>
                  <button type="button" className="ghost-btn" onClick={handleSendToHandoff}>
                    Send to Model Handoff →
                  </button>
                </div>
              </>
            ) : (
              <div className="output-empty">
                Run {meta.label} from the composer below to view structured output here.
              </div>
            )}
          </section>

          <section className="composer-stack">
            <div className="tool-banner">
              <strong>{meta.bannerTitle}</strong> — {meta.bannerDesc}
            </div>

            <div className="composer-box">
              {activeTool === "docs" && (
                <div className="inline-fields">
                  <label className="file-label">
                    <span>{docFile ? docFile.name : "Attach PDF / TXT / MD"}</span>
                    <input
                      ref={fileInputRef}
                      type="file"
                      hidden
                      accept=".pdf,.txt,.md"
                      onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                    />
                  </label>
                  <input
                    type="text"
                    className="inline-input"
                    placeholder="Or paste existing Document ID..."
                    value={docIdInput}
                    onChange={(e) => setDocIdInput(e.target.value)}
                  />
                </div>
              )}

              {activeTool === "handoff" && (
                <div className="inline-fields">
                  <select
                    className="chip-select"
                    value={sourceProvider}
                    onChange={(e) => setSourceProvider(e.target.value)}
                  >
                    <option value="gemini">From: Gemini</option>
                    <option value="openai">From: OpenAI</option>
                    <option value="anthropic">From: Anthropic</option>
                  </select>
                  <input
                    type="text"
                    className="inline-input"
                    placeholder="Source model (e.g., gemini-2.5-flash)"
                    value={sourceModel}
                    onChange={(e) => setSourceModel(e.target.value)}
                  />
                  <select
                    className="chip-select"
                    value={targetProvider}
                    onChange={(e) => setTargetProvider(e.target.value)}
                  >
                    <option value="anthropic">To: Anthropic</option>
                    <option value="openai">To: OpenAI</option>
                    <option value="gemini">To: Gemini</option>
                  </select>
                  <input
                    type="text"
                    className="inline-input"
                    placeholder="Target model (e.g., claude-sonnet-4-5)"
                    value={targetModel}
                    onChange={(e) => setTargetModel(e.target.value)}
                  />
                  <input
                    type="text"
                    className="inline-input"
                    placeholder="Load Handoff ID (optional)"
                    value={handoffLookupId}
                    onChange={(e) => setHandoffLookupId(e.target.value)}
                  />
                </div>
              )}

              <textarea
                className="composer-textarea"
                placeholder={meta.placeholder}
                value={promptInput}
                onChange={(e) => setPromptInput(e.target.value)}
              />

              {error && <p className="error-text">{error}</p>}

              <div className="composer-footer">
                <div className="control-group">
                  {activeTool === "optimize" && (
                    <>
                      <select
                        className="chip-select"
                        value={provider}
                        onChange={(e) => setProvider(e.target.value)}
                      >
                        <option value="gemini">Target: Gemini</option>
                        <option value="openai">Target: OpenAI</option>
                        <option value="anthropic">Target: Anthropic</option>
                      </select>

                      <input
                        type="text"
                        className="chip-input"
                        value={model}
                        onChange={(e) => setModel(e.target.value)}
                        placeholder="Model ID"
                      />

                      <select
                        className="chip-select"
                        value={effort}
                        onChange={(e) => setEffort(e.target.value)}
                      >
                        <option value="low">Effort: Low</option>
                        <option value="medium">Effort: Medium</option>
                        <option value="high">Effort: High</option>
                      </select>
                    </>
                  )}

                  {activeTool === "compress" && (
                    <input
                      type="number"
                      className="chip-input"
                      min={100}
                      max={32000}
                      value={maxTokens}
                      onChange={(e) => setMaxTokens(Number(e.target.value))}
                      placeholder="Max tokens"
                    />
                  )}
                </div>

                <button type="button" className="primary-cta" onClick={handleRun} disabled={loading}>
                  {loading ? "Running..." : meta.cta}
                </button>
              </div>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
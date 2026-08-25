import { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  Cpu,
  FolderSearch,
  Loader2,
  Play,
  PlusCircle,
  Send,
  Sparkles,
  Terminal,
  X,
  Zap,
} from 'lucide-react';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  currentProject: string;
  onRefresh: () => void;
}

export default function AgentWorkbenchModal({ isOpen, onClose, currentProject, onRefresh }: Props) {
  const [activeTab, setActiveTab] = useState<'scan' | 'task' | 'prompt'>('scan');

  // Scan state
  const [scanPath, setScanPath] = useState('');
  const [scanning, setScanning] = useState(false);
  const [scanResult, setScanResult] = useState<Record<string, any> | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);

  // Task creation state
  const [taskTitle, setTaskTitle] = useState('');
  const [taskGoal, setTaskGoal] = useState('');
  const [taskPriority, setTaskPriority] = useState('P0');
  const [creatingTask, setCreatingTask] = useState(false);
  const [taskSuccess, setTaskSuccess] = useState<string | null>(null);

  // Prompt copy state
  const [copied, setCopied] = useState(false);

  if (!isOpen) return null;

  const handleScanWorkspace = async () => {
    setScanning(true);
    setScanError(null);
    setScanResult(null);
    try {
      const res = await fetch('/api/workbench/scan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ directory_path: scanPath.trim() }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to scan codebase`);
      const data = await res.json();
      setScanResult(data);
      onRefresh();
    } catch (err: any) {
      setScanError(err.message || 'Scan failed');
    } finally {
      setScanning(false);
    }
  };

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!taskTitle.trim()) return;
    setCreatingTask(true);
    setTaskSuccess(null);
    try {
      const res = await fetch('/api/workbench/create_task', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: taskTitle.trim(),
          goal: taskGoal.trim() || taskTitle.trim(),
          priority: taskPriority,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to create task`);
      const data = await res.json();
      setTaskSuccess(`Task created successfully! Node ID: ${data.task_id}`);
      setTaskTitle('');
      setTaskGoal('');
      onRefresh();
    } catch (err: any) {
      setTaskSuccess(`Error: ${err.message}`);
    } finally {
      setCreatingTask(false);
    }
  };

  const cursorPrompt = `# OntoAgent Cognitive Protocol for Cursor / Claude
You are an expert AI Coding Agent operating on project: **${currentProject}**.
Before writing or modifying any code in this repository:
1. Always query the local knowledge graph via MCP tool: \`onto_get_task_context(task_id)\` or \`onto_execute_cypher(...)\`.
2. Adhere strictly to existing \`Contract\`, \`DataModel\`, and \`Steering\` architectural rules.
3. Validate all changes through \`onto_record_reflection\` and \`onto_trace_lineage\` before marking a task complete.
`;

  const copyPromptToClipboard = () => {
    navigator.clipboard.writeText(cursorPrompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-xs p-4">
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col rounded-2xl border border-[#E3E0D6] bg-white shadow-paper-lg overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#F4F3EE] px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FDF3EE] text-[#C25E3E]">
              <Zap size={16} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-[#1F1E1D] tracking-tight">
                  OntoAgent Workbench
                </h2>
                <span className="rounded-full bg-[#EEF7F2] px-2 py-0.5 text-[9px] font-mono font-semibold text-[#4E876A]">
                  ACTIVE REPO
                </span>
              </div>
              <p className="text-xs text-[#8C8983]">
                Extract AST architecture models and ingest live requirements to your local graph.
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-1.5 text-[#8C8983] transition-colors hover:border-[#D1CEC4] hover:text-[#1F1E1D]"
          >
            <X size={16} />
          </button>
        </div>

        {/* Navigation Tabs */}
        <div className="flex border-b border-[#F4F3EE] bg-[#FAF9F5] px-6">
          <button
            onClick={() => setActiveTab('scan')}
            className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-semibold transition-colors ${
              activeTab === 'scan'
                ? 'border-[#C25E3E] text-[#C25E3E]'
                : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
            }`}
          >
            <FolderSearch size={14} /> 1. Scan Codebase
          </button>
          <button
            onClick={() => setActiveTab('task')}
            className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-semibold transition-colors ${
              activeTab === 'task'
                ? 'border-[#C25E3E] text-[#C25E3E]'
                : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
            }`}
          >
            <PlusCircle size={14} /> 2. Ingest Requirement
          </button>
          <button
            onClick={() => setActiveTab('prompt')}
            className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-semibold transition-colors ${
              activeTab === 'prompt'
                ? 'border-[#C25E3E] text-[#C25E3E]'
                : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
            }`}
          >
            <Terminal size={14} /> 3. Agent Protocol
          </button>
        </div>

        {/* Tab Body */}
        <div className="flex-1 overflow-y-auto p-6">
          {/* TAB 1: Scan Codebase */}
          {activeTab === 'scan' && (
            <div className="space-y-5">
              <div className="rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-4">
                <h3 className="text-sm font-semibold text-[#1F1E1D] flex items-center gap-2">
                  <Sparkles size={15} className="text-[#C25E3E]" />
                  Automatic AST Architecture Extraction
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-[#54524F]">
                  Point OntoAgent to your local workspace directory. The engine scans Python classes (DataModels), REST API routes (Contracts), and test suites (TestCases), building a live Knowledge Graph in KùzuDB.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[#54524F] mb-1.5">
                  Target Local Workspace Directory Path
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={scanPath}
                    onChange={(e) => setScanPath(e.target.value)}
                    placeholder="e.g. C:\Users\Zs\Desktop\Onto-agent"
                    className="flex-1 rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-3.5 py-2 font-mono text-xs text-[#1F1E1D] placeholder-[#8C8983] outline-none focus:border-[#C25E3E] focus:bg-white"
                  />
                  <button
                    onClick={handleScanWorkspace}
                    disabled={scanning}
                    className="flex items-center gap-2 rounded-lg bg-[#C25E3E] px-4 py-2 text-xs font-semibold text-white shadow-paper-sm transition-all hover:bg-[#AC4E30] disabled:opacity-50"
                  >
                    {scanning ? (
                      <>
                        <Loader2 size={14} className="animate-spin" /> Scanning AST...
                      </>
                    ) : (
                      <>
                        <Play size={14} fill="currentColor" /> Scan & Ingest Graph
                      </>
                    )}
                  </button>
                </div>
              </div>

              {scanError && (
                <div className="flex items-center gap-2 rounded-xl border border-[#C24134]/30 bg-[#FEF2F2] p-3.5 text-xs text-[#C24134]">
                  <AlertCircle size={15} />
                  <span>{scanError}</span>
                </div>
              )}

              {scanResult && (
                <div className="rounded-xl border border-[#4E876A]/30 bg-[#EEF7F2] p-4 space-y-3">
                  <div className="flex items-center gap-2 text-[#4E876A] text-sm font-semibold">
                    <CheckCircle2 size={16} />
                    <span>Scan & Ingestion Complete: {scanResult.project_name}</span>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div className="rounded-lg border border-[#E3E0D6] bg-white p-2.5 text-center shadow-paper-sm">
                      <div className="text-[#8C8983] text-[10px] uppercase font-mono">DataModels</div>
                      <div className="text-base font-semibold text-[#1F1E1D] font-mono mt-0.5">
                        {scanResult.stats?.data_models_extracted ?? 0}
                      </div>
                    </div>
                    <div className="rounded-lg border border-[#E3E0D6] bg-white p-2.5 text-center shadow-paper-sm">
                      <div className="text-[#8C8983] text-[10px] uppercase font-mono">API Contracts</div>
                      <div className="text-base font-semibold text-[#1F1E1D] font-mono mt-0.5">
                        {scanResult.stats?.contracts_extracted ?? 0}
                      </div>
                    </div>
                    <div className="rounded-lg border border-[#E3E0D6] bg-white p-2.5 text-center shadow-paper-sm">
                      <div className="text-[#8C8983] text-[10px] uppercase font-mono">Test Suites</div>
                      <div className="text-base font-semibold text-[#1F1E1D] font-mono mt-0.5">
                        {scanResult.stats?.test_cases_extracted ?? 0}
                      </div>
                    </div>
                    <div className="rounded-lg border border-[#E3E0D6] bg-white p-2.5 text-center shadow-paper-sm">
                      <div className="text-[#8C8983] text-[10px] uppercase font-mono">Total Nodes</div>
                      <div className="text-base font-semibold text-[#4E876A] font-mono mt-0.5">
                        {scanResult.stats?.total_entities_ingested ?? 0}
                      </div>
                    </div>
                  </div>

                  <p className="text-[11px] text-[#54524F]">
                    The graph canvas and schema hierarchy have been live-updated with your genuine repository architecture.
                  </p>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: Ingest Real Task */}
          {activeTab === 'task' && (
            <form onSubmit={handleCreateTask} className="space-y-4">
              <div className="rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-4">
                <h3 className="text-sm font-semibold text-[#1F1E1D] flex items-center gap-2">
                  <Cpu size={15} className="text-[#7E5A8A]" />
                  Inject Engineering Goal
                </h3>
                <p className="mt-1 text-xs text-[#54524F]">
                  Input a feature requirement. OntoAgent will establish a Feature & Spec node, create an architectural Plan, and generate verifiable Task nodes linked in the graph.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[#54524F] mb-1">
                  Feature / Task Title
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Implement Redis Distributed Rate Limiting Middleware"
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  className="w-full rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-3.5 py-2 text-xs text-[#1F1E1D] placeholder-[#8C8983] outline-none focus:border-[#C25E3E] focus:bg-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[#54524F] mb-1">
                  Goal & Acceptance Criteria
                </label>
                <textarea
                  rows={3}
                  placeholder="e.g. Protect /api/topology and /api/schema against rate limits exceeding 100 req/min with token bucket algorithm."
                  value={taskGoal}
                  onChange={(e) => setTaskGoal(e.target.value)}
                  className="w-full rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-3 text-xs text-[#1F1E1D] placeholder-[#8C8983] outline-none focus:border-[#C25E3E] focus:bg-white"
                />
              </div>

              <div className="flex items-center justify-between pt-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs text-[#8C8983]">Priority:</span>
                  {(['P0', 'P1', 'P2'] as const).map((p) => (
                    <button
                      key={p}
                      type="button"
                      onClick={() => setTaskPriority(p)}
                      className={`rounded px-2.5 py-1 text-xs font-semibold font-mono transition-colors ${
                        taskPriority === p
                          ? 'border border-[#C25E3E] bg-[#FDF3EE] text-[#C25E3E]'
                          : 'border border-[#E3E0D6] bg-white text-[#8C8983]'
                      }`}
                    >
                      {p}
                    </button>
                  ))}
                </div>

                <button
                  type="submit"
                  disabled={creatingTask}
                  className="flex items-center gap-2 rounded-lg bg-[#C25E3E] px-4 py-2 text-xs font-semibold text-white shadow-paper-sm transition-all hover:bg-[#AC4E30] disabled:opacity-50"
                >
                  {creatingTask ? (
                    <>
                      <Loader2 size={14} className="animate-spin" /> Ingesting to Graph...
                    </>
                  ) : (
                    <>
                      <Send size={14} /> Commit to Graph
                    </>
                  )}
                </button>
              </div>

              {taskSuccess && (
                <div className="rounded-xl border border-[#4E876A]/30 bg-[#EEF7F2] p-3.5 text-xs text-[#4E876A] flex items-center gap-2">
                  <CheckCircle2 size={15} />
                  <span>{taskSuccess}</span>
                </div>
              )}
            </form>
          )}

          {/* TAB 3: Cursor / IDE Integration */}
          {activeTab === 'prompt' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-[#1F1E1D]">
                    Agent System Protocol
                  </h3>
                  <p className="text-xs text-[#8C8983]">
                    Copy and paste into your Cursor `.cursorrules` or Claude System Prompt.
                  </p>
                </div>
                <button
                  onClick={copyPromptToClipboard}
                  className="flex items-center gap-1.5 rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-3 py-1.5 text-xs font-medium text-[#C25E3E] transition-colors hover:bg-[#FDF3EE]"
                >
                  <Copy size={13} />
                  {copied ? 'Copied!' : 'Copy Protocol'}
                </button>
              </div>

              <pre className="overflow-x-auto rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-4 font-mono text-[11px] leading-relaxed text-[#1F1E1D]">
                {cursorPrompt}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}


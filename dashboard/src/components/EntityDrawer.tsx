import { useEffect, useState } from 'react';
import {
  ArrowRightLeft,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Code,
  Copy,
  FileCode2,
  Folder,
  FolderGit2,
  Info,
  Loader2,
  Maximize2,
  Minimize2,
  X,
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import type { TopologyLink, TopologyNode } from '../types';
import { colorForClass, colorForFolder, extractNodeFolder } from '../lib/colorMap';

interface Props {
  node: TopologyNode;
  relatedLinks: TopologyLink[];
  onClose: () => void;
  projectName?: string;
  onFilterFolder?: (folder: string) => void;
}

type DrawerTab = 'doc' | 'code' | 'props' | 'relations' | 'cypher';

interface CodeSnippet {
  found: boolean;
  file_path: string;
  absolute_path?: string;
  target_line?: number;
  start_line?: number;
  end_line?: number;
  total_lines?: number;
  language?: string;
  is_markdown?: boolean;
  lines: Array<{ line_no: number; content: string; is_target: boolean }>;
  raw_content?: string;
  full_content?: string;
  error?: string;
}

export default function EntityDrawer({
  node,
  relatedLinks,
  onClose,
  projectName = 'onto-agent',
  onFilterFolder,
}: Props) {
  const [snippet, setSnippet] = useState<CodeSnippet | null>(null);
  const [loadingCode, setLoadingCode] = useState(false);
  const [copied, setCopied] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);

  const folder = extractNodeFolder(node);
  const folderColor = colorForFolder(folder);
  const classColor = colorForClass(node.className);
  const pName = node.projectName || projectName;

  const incomingLinks = relatedLinks.filter((l) => l.target === node.id);
  const outgoingLinks = relatedLinks.filter((l) => l.source === node.id);

  // Extract file path and line number from node properties
  const reqSchema = node.properties?.request_schema as Record<string, unknown> | undefined;
  const filePath: string =
    (typeof node.properties?.file_path === 'string' && node.properties.file_path) ||
    (typeof node.properties?.schema_definition === 'string' &&
      node.properties.schema_definition.split('|')[0].replace('File:', '').trim().split(':')[0]) ||
    (typeof node.properties?.steps === 'string' && node.properties.steps.split('|')[0].trim()) ||
    (typeof reqSchema?.file === 'string' ? reqSchema.file : '') ||
    '';

  const lineNoMatch =
    typeof node.properties?.schema_definition === 'string'
      ? node.properties.schema_definition.match(/:(\d+)/)
      : null;
  const rawLine =
    typeof node.properties?.line_no === 'number'
      ? node.properties.line_no
      : lineNoMatch
      ? parseInt(lineNoMatch[1], 10)
      : 1;
  const targetLine: number = typeof rawLine === 'number' && !isNaN(rawLine) ? rawLine : 1;

  const isMdFile = filePath.toLowerCase().endsWith('.md') || filePath.toLowerCase().endsWith('.markdown');
  const hasMarkdownText = Boolean(
    isMdFile ||
      node.properties?.markdown_content ||
      node.properties?.description ||
      node.properties?.guideline ||
      node.properties?.goal ||
      node.properties?.lesson_learned ||
      node.properties?.raw_markdown
  );

  const [tab, setTab] = useState<DrawerTab>(hasMarkdownText ? 'doc' : 'code');

  useEffect(() => {
    setIsExpanded(false);
    if (hasMarkdownText) {
      setTab('doc');
    } else {
      setTab('code');
    }
  }, [node.id, hasMarkdownText]);

  useEffect(() => {
    if (!filePath) {
      setSnippet(null);
      return;
    }
    let cancelled = false;
    async function loadCode() {
      setLoadingCode(true);
      try {
        const res = await fetch(
          `/api/code_snippet?file=${encodeURIComponent(filePath)}&line=${targetLine}&window=30`
        );
        const data = await res.json();
        if (!cancelled) setSnippet(data);
      } catch (err) {
        if (!cancelled) setSnippet({ found: false, file_path: filePath, error: 'Network error', lines: [] });
      } finally {
        if (!cancelled) setLoadingCode(false);
      }
    }
    loadCode();
    return () => {
      cancelled = true;
    };
  }, [filePath, targetLine, node.id]);

  const sampleCypher = `MATCH (n {id: '${node.id}'})\nOPTIONAL MATCH (n)-[r]-(m)\nRETURN n, r, m;`;

  const copyCypher = () => {
    navigator.clipboard.writeText(sampleCypher);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  // Compile full markdown text from file or node properties
  const fullMarkdownContent: string =
    (typeof node.properties?.markdown_content === 'string' ? node.properties.markdown_content : '') ||
    (snippet?.full_content && isMdFile ? snippet.full_content : '') ||
    (typeof node.properties?.raw_markdown === 'string' ? node.properties.raw_markdown : '') ||
    (typeof node.properties?.description === 'string'
      ? `## ${node.label}\n\n${node.properties.description}`
      : '') ||
    (typeof node.properties?.guideline === 'string'
      ? `## Architectural Guideline\n\n> **Level**: \`${node.properties.level || 'MANDATORY'}\`\n\n${node.properties.guideline}`
      : '') ||
    (typeof node.properties?.goal === 'string'
      ? `## Plan Goal: ${node.label}\n\n- **Strategy**: \`${node.properties.execution_strategy || 'Default'}\`\n- **Status**: \`${node.properties.status || 'Active'}\``
      : '') ||
    (typeof node.properties?.lesson_learned === 'string'
      ? `## Reflection & Root Cause\n\n- **Trigger**: ${node.properties.trigger_event || 'Unknown'}\n- **Root Cause**: ${node.properties.root_cause || 'N/A'}\n\n### Lessons Learned\n\n${node.properties.lesson_learned}`
      : '') ||
    (snippet?.raw_content || '');

  const canExpandDoc = fullMarkdownContent.length > 280 || fullMarkdownContent.split('\n').length > 8;

  // Code lines to display (either sliced or full)
  const fullLines = snippet?.full_content
    ? snippet.full_content.split('\n').map((content, idx) => ({
        line_no: idx + 1,
        content,
        is_target: idx + 1 === targetLine,
      }))
    : snippet?.lines || [];

  const displayLines = isExpanded ? fullLines : fullLines.slice(0, 26);
  const totalLineCount = snippet?.total_lines || fullLines.length;
  const canExpandCode = fullLines.length > 26;

  return (
    <aside className="flex h-full w-[480px] flex-col border-l border-[#E3E0D6] bg-white shadow-paper-lg transition-all duration-200">
      {/* Header */}
      <div className="border-b border-[#F4F3EE] px-5 py-4">
        {/* Project & Folder Breadcrumb */}
        <div className="mb-2 flex items-center justify-between text-[11px] font-mono text-[#8C8983]">
          <div className="flex items-center gap-1.5 truncate">
            <FolderGit2 size={12} className="text-[#C25E3E] shrink-0" />
            <span className="font-semibold text-[#54524F]">{pName}</span>
            <span className="text-[#D1CEC4]">/</span>
            <button
              onClick={() => onFilterFolder?.(folder)}
              className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-medium transition-colors hover:bg-[#F4F3EE]"
              style={{ color: folderColor }}
              title="Filter by this folder"
            >
              <Folder size={11} />
              <span>{folder}</span>
            </button>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-1.5 text-[#8C8983] transition-colors hover:border-[#D1CEC4] hover:text-[#1F1E1D]"
          >
            <X size={15} />
          </button>
        </div>

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span
              className="rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider"
              style={{
                backgroundColor: `${classColor}18`,
                color: classColor,
                border: `1px solid ${classColor}35`,
              }}
            >
              {node.className}
            </span>
            <span
              className="rounded-md px-2 py-0.5 text-[10px] font-mono font-medium"
              style={{
                backgroundColor: `${folderColor}15`,
                color: folderColor,
                border: `1px solid ${folderColor}30`,
              }}
            >
              📁 {folder}
            </span>
            <span className="text-xs font-mono text-[#8C8983]">deg: {node.degree ?? 0}</span>
          </div>
        </div>

        <h3 className="mt-2.5 truncate text-base font-semibold text-[#1F1E1D]" title={node.label}>
          {node.label}
        </h3>
        <div className="mt-0.5 truncate font-mono text-[11px] text-[#8C8983]" title={node.id}>
          ID: {node.id}
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-[#F4F3EE] bg-[#FAF9F5] px-3">
        {hasMarkdownText && (
          <button
            onClick={() => setTab('doc')}
            className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
              tab === 'doc'
                ? 'border-[#C25E3E] text-[#C25E3E]'
                : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
            }`}
          >
            <BookOpen size={13} /> Document
          </button>
        )}

        <button
          onClick={() => setTab('code')}
          className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
            tab === 'code'
              ? 'border-[#C25E3E] text-[#C25E3E]'
              : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
          }`}
        >
          <FileCode2 size={13} /> Source ({totalLineCount || 0}L)
        </button>

        <button
          onClick={() => setTab('props')}
          className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
            tab === 'props'
              ? 'border-[#C25E3E] text-[#C25E3E]'
              : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
          }`}
        >
          <Info size={13} /> Properties
        </button>

        <button
          onClick={() => setTab('relations')}
          className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
            tab === 'relations'
              ? 'border-[#C25E3E] text-[#C25E3E]'
              : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
          }`}
        >
          <ArrowRightLeft size={13} /> Lineage ({relatedLinks.length})
        </button>

        <button
          onClick={() => setTab('cypher')}
          className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
            tab === 'cypher'
              ? 'border-[#C25E3E] text-[#C25E3E]'
              : 'border-transparent text-[#8C8983] hover:text-[#1F1E1D]'
          }`}
        >
          <Code size={13} /> Cypher
        </button>
      </div>

      {/* Drawer Content */}
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        {/* TAB 1: Markdown Document Viewer with Expand/Collapse */}
        {tab === 'doc' && (
          <div className="space-y-3">
            {filePath && (
              <div className="flex items-center justify-between rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-3 py-2 text-xs font-mono">
                <span className="truncate text-[#1F1E1D] font-medium">{filePath}</span>
                <span className="text-[#8C8983] shrink-0">{totalLineCount} lines</span>
              </div>
            )}

            {/* Top Expand/Collapse Toolbar for Markdown */}
            {canExpandDoc && (
              <div className="flex items-center justify-between px-1 text-xs">
                <span className="font-mono text-[11px] text-[#8C8983]">
                  {isExpanded ? `完整 Markdown 视图 (${fullMarkdownContent.length} 字符)` : `精简预览模式`}
                </span>
                <button
                  onClick={() => setIsExpanded(!isExpanded)}
                  className="flex items-center gap-1 font-mono text-[11px] font-semibold text-[#C25E3E] hover:text-[#AC4E30]"
                >
                  {isExpanded ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
                  <span>{isExpanded ? '收起 (Collapse)' : '展开全文 (Expand)'}</span>
                </button>
              </div>
            )}

            <div className="relative rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-4 text-xs">
              <div
                className={`prose prose-sm max-w-none text-[#1F1E1D] transition-all duration-300 ${
                  !isExpanded && canExpandDoc ? 'max-h-[240px] overflow-hidden' : ''
                }`}
              >
                <ReactMarkdown
                  components={{
                    h1: ({ ...props }) => (
                      <h1 className="text-base font-bold text-[#1F1E1D] border-b border-[#E3E0D6] pb-1.5 mb-3" {...props} />
                    ),
                    h2: ({ ...props }) => (
                      <h2 className="text-sm font-semibold text-[#1F1E1D] mt-3 mb-2" {...props} />
                    ),
                    h3: ({ ...props }) => (
                      <h3 className="text-xs font-semibold text-[#54524F] mt-2 mb-1" {...props} />
                    ),
                    p: ({ ...props }) => (
                      <p className="leading-relaxed text-[#3D3B39] mb-2" {...props} />
                    ),
                    ul: ({ ...props }) => (
                      <ul className="list-disc pl-4 space-y-1 mb-2 text-[#3D3B39]" {...props} />
                    ),
                    ol: ({ ...props }) => (
                      <ol className="list-decimal pl-4 space-y-1 mb-2 text-[#3D3B39]" {...props} />
                    ),
                    blockquote: ({ ...props }) => (
                      <blockquote className="border-l-2 border-[#C25E3E] bg-[#FDF3EE] pl-3 py-1 my-2 italic text-[#7C351E]" {...props} />
                    ),
                    code: ({ ...props }) => (
                      <code className="rounded bg-[#EFECE6] px-1 py-0.5 font-mono text-[11px] text-[#1F1E1D]" {...props} />
                    ),
                    pre: ({ ...props }) => (
                      <pre className="overflow-x-auto rounded-lg bg-[#1F1E1D] p-3 font-mono text-[11px] text-[#FAF9F5] my-2" {...props} />
                    ),
                  }}
                >
                  {fullMarkdownContent || '*No markdown description attached.*'}
                </ReactMarkdown>
              </div>

              {/* Bottom Gradient and Expand/Collapse Button for Markdown */}
              {canExpandDoc && (
                <div
                  className={`mt-2 flex flex-col items-center justify-center pt-2 ${
                    !isExpanded
                      ? 'border-t border-[#E3E0D6] bg-gradient-to-t from-[#FAF9F5] via-[#FAF9F5]/90 to-transparent pt-4'
                      : 'border-t border-[#E3E0D6]'
                  }`}
                >
                  <button
                    onClick={() => setIsExpanded(!isExpanded)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#C25E3E]/40 bg-white px-3.5 py-1.5 text-xs font-semibold text-[#C25E3E] shadow-sm transition-all hover:bg-[#FDF3EE] hover:border-[#C25E3E]"
                  >
                    {isExpanded ? (
                      <>
                        <ChevronUp size={14} />
                        <span>收起为精简预览 (Collapse)</span>
                      </>
                    ) : (
                      <>
                        <ChevronDown size={14} />
                        <span>展开阅读完整 Markdown (Expand Full Doc)</span>
                      </>
                    )}
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 2: Source Code Viewer with Expand/Collapse */}
        {tab === 'code' && (
          <div className="space-y-3">
            {filePath ? (
              <div className="flex items-center justify-between rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-3 py-2 text-xs font-mono">
                <span className="truncate text-[#1F1E1D] font-medium">{filePath}</span>
                <div className="flex items-center gap-2">
                  {targetLine > 0 && <span className="text-[#C25E3E] font-semibold shrink-0">Line {targetLine}</span>}
                  <span className="text-[#8C8983] shrink-0">/ {totalLineCount} lines</span>
                </div>
              </div>
            ) : (
              <div className="rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-3 text-xs text-[#8C8983] text-center font-mono">
                No direct source file path attached to this node
              </div>
            )}

            {/* Top Expand/Collapse Toolbar */}
            {canExpandCode && (
              <div className="flex items-center justify-between px-1 text-xs">
                <span className="font-mono text-[11px] text-[#8C8983]">
                  {isExpanded ? `显示全部 ${fullLines.length} 行代码` : `精简预览前 ${displayLines.length} 行`}
                </span>
                <button
                  onClick={() => setIsExpanded(!isExpanded)}
                  className="flex items-center gap-1 font-mono text-[11px] font-semibold text-[#C25E3E] hover:text-[#AC4E30]"
                >
                  {isExpanded ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
                  <span>{isExpanded ? '收起 (Collapse)' : '展开全部代码 (Expand All)'}</span>
                </button>
              </div>
            )}

            {loadingCode ? (
              <div className="flex flex-col items-center justify-center gap-2 py-12 text-[#8C8983]">
                <Loader2 size={18} className="animate-spin text-[#C25E3E]" />
                <span className="font-mono text-xs text-[#8C8983]">Loading source from workspace...</span>
              </div>
            ) : snippet?.found ? (
              <div className="relative rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-1 font-mono text-xs overflow-x-auto">
                <div className="flex flex-col">
                  {displayLines.map((l) => (
                    <div
                      key={l.line_no}
                      className={`flex items-start px-2.5 py-0.5 transition-colors ${
                        l.is_target
                          ? 'bg-[#FDF3EE] text-[#1F1E1D] font-semibold border-l-2 border-[#C25E3E]'
                          : 'text-[#54524F] hover:bg-white'
                      }`}
                    >
                      <span className="w-10 select-none text-right text-[11px] text-[#B8B5AD] pr-3 shrink-0">
                        {l.line_no}
                      </span>
                      <pre className="flex-1 font-mono text-[11px] leading-relaxed whitespace-pre overflow-x-auto text-[#1F1E1D]">
                        {l.content || ' '}
                      </pre>
                    </div>
                  ))}
                </div>

                {/* Bottom Gradient & Expand/Collapse trigger */}
                {canExpandCode && (
                  <div
                    className={`flex items-center justify-center p-2.5 ${
                      !isExpanded
                        ? 'border-t border-[#E3E0D6] bg-gradient-to-t from-[#FAF9F5] to-transparent pt-3'
                        : 'border-t border-[#E3E0D6] bg-white'
                    }`}
                  >
                    <button
                      onClick={() => setIsExpanded(!isExpanded)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#C25E3E]/40 bg-white px-3 py-1.5 text-xs font-semibold text-[#C25E3E] shadow-sm transition-all hover:bg-[#FDF3EE] hover:border-[#C25E3E]"
                    >
                      {isExpanded ? (
                        <>
                          <ChevronUp size={14} />
                          <span>收起代码预览 (Collapse)</span>
                        </>
                      ) : (
                        <>
                          <ChevronDown size={14} />
                          <span>展开查看全部 {fullLines.length} 行代码 (Expand All)</span>
                        </>
                      )}
                    </button>
                  </div>
                )}
              </div>
            ) : (
              snippet?.error && (
                <div className="rounded-lg border border-[#D97706]/30 bg-[#FEF3C7]/40 p-3 text-xs text-[#B45309] font-mono">
                  {snippet.error}
                </div>
              )
            )}
          </div>
        )}

        {/* TAB 3: Properties */}
        {tab === 'props' && (
          <div className="space-y-3">
            <h4 className="text-[10px] font-mono uppercase tracking-wider text-[#8C8983]">Entity Attributes</h4>
            <div className="space-y-1.5 rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-3 text-xs">
              <div className="flex flex-col border-b border-[#E3E0D6] pb-1.5">
                <span className="font-mono text-[10px] uppercase text-[#C25E3E] font-semibold">Folder Directory</span>
                <span className="mt-0.5 font-mono text-xs font-medium" style={{ color: folderColor }}>
                  📁 {folder}
                </span>
              </div>
              {Object.entries(node.properties || {}).map(([key, value]) => (
                <div key={key} className="flex flex-col border-b border-[#E3E0D6] pb-1.5 last:border-0 last:pb-0">
                  <span className="font-mono text-[10px] uppercase text-[#C25E3E] font-semibold">{key}</span>
                  <span className="mt-0.5 break-words font-mono text-xs text-[#1F1E1D]">
                    {typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB 4: Relations */}
        {tab === 'relations' && (
          <div className="space-y-4">
            <div>
              <h4 className="mb-2 text-[10px] font-mono uppercase tracking-wider text-[#8C8983]">
                Incoming Edges ({incomingLinks.length})
              </h4>
              {incomingLinks.length === 0 ? (
                <p className="text-xs text-[#8C8983] font-mono">No incoming edges</p>
              ) : (
                <div className="space-y-1.5">
                  {incomingLinks.map((l, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-2 text-xs"
                    >
                      <span className="truncate font-mono text-[#1F1E1D]">{l.source}</span>
                      <span className="rounded bg-[#FDF3EE] border border-[#C25E3E]/20 px-1.5 py-0.5 font-mono text-[10px] text-[#C25E3E] font-medium">
                        {l.relation}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <h4 className="mb-2 text-[10px] font-mono uppercase tracking-wider text-[#8C8983]">
                Outgoing Edges ({outgoingLinks.length})
              </h4>
              {outgoingLinks.length === 0 ? (
                <p className="text-xs text-[#8C8983] font-mono">No outgoing edges</p>
              ) : (
                <div className="space-y-1.5">
                  {outgoingLinks.map((l, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-2 text-xs"
                    >
                      <span className="rounded bg-[#EFF8FA] border border-[#3B7A8C]/20 px-1.5 py-0.5 font-mono text-[10px] text-[#3B7A8C] font-medium">
                        {l.relation}
                      </span>
                      <span className="truncate font-mono text-[#1F1E1D]">{l.target}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 5: Cypher */}
        {tab === 'cypher' && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-[10px] font-mono uppercase tracking-wider text-[#8C8983]">Cypher Query</h4>
              <button
                onClick={copyCypher}
                className="flex items-center gap-1 text-[11px] font-mono text-[#C25E3E] hover:text-[#AC4E30]"
              >
                <Copy size={11} /> {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
            <pre className="overflow-x-auto rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-3 font-mono text-xs leading-relaxed text-[#1F1E1D]">
              {sampleCypher}
            </pre>
          </div>
        )}
      </div>
    </aside>
  );
}

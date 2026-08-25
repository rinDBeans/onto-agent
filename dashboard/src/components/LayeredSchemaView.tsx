import { useMemo, useState, useCallback, useEffect } from 'react';
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import Dagre from '@dagrejs/dagre';
import {
  ArrowDownRight,
  ArrowUpRight,
  Boxes,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Code2,
  Cpu,
  Database,
  FileCode2,
  FileText,
  Filter,
  Folder,
  Layers,
  Sparkles,
  Zap,
} from 'lucide-react';
import type { ArchitectureFile, SchemaData, TopologyNode } from '../types';
import { colorForFolder } from '../lib/colorMap';

const NODE_WIDTH = 260;
const NODE_HEIGHT = 120;

interface FolderTreeNode {
  name: string;
  path: string;
  children: FolderTreeNode[];
  files: ArchitectureFile[];
}

interface ArchitectureNodeData extends Record<string, unknown> {
  file: ArchitectureFile;
  folderColor: string;
  isSelected: boolean;
  isHovered: boolean;
  isUpstream: boolean;
  isDownstream: boolean;
  isDimmed: boolean;
  onClick: (file: ArchitectureFile) => void;
  onHover: (filePath: string | null) => void;
}

function ArchitectureFileCard({ data }: NodeProps) {
  const d = data as unknown as ArchitectureNodeData;
  const file = d.file;

  const isPython = file.ext === '.py';
  const isDoc = file.ext === '.md' || file.ext === '.markdown';
  const isTs = file.ext === '.ts' || file.ext === '.tsx' || file.ext === '.js';

  let Icon = FileCode2;
  if (isDoc) Icon = FileText;
  else if (file.folder.includes('storage') || file.folder.includes('db')) Icon = Database;
  else if (file.folder.includes('engine') || file.folder.includes('scanner')) Icon = Cpu;
  else if (file.folder.includes('api') || file.folder.includes('client')) Icon = Zap;

  // Highlight styling
  let borderClass = 'border-[#E3E0D6] hover:border-[#D1CEC4] shadow-paper-sm';
  let ringClass = '';
  if (d.isSelected) {
    borderClass = 'border-[#C25E3E] shadow-paper-lg';
    ringClass = 'ring-2 ring-[#C25E3E]/30';
  } else if (d.isUpstream) {
    borderClass = 'border-[#3B7A8C] shadow-paper-md';
    ringClass = 'ring-2 ring-[#3B7A8C]/30';
  } else if (d.isDownstream) {
    borderClass = 'border-[#D97706] shadow-paper-md';
    ringClass = 'ring-2 ring-[#D97706]/30';
  } else if (d.isHovered) {
    borderClass = 'border-[#3D3929] shadow-paper-md';
  }

  const opacityClass = d.isDimmed ? 'opacity-35 grayscale-[40%]' : 'opacity-100';

  return (
    <div
      className={`group relative transition-all duration-200 ${opacityClass}`}
      style={{ width: NODE_WIDTH }}
      onMouseEnter={() => d.onHover(file.file_path)}
      onMouseLeave={() => d.onHover(null)}
      onClick={() => d.onClick(file)}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!h-2 !w-2 !rounded-full !border !border-white !bg-[#3B7A8C]"
      />

      <div
        className={`w-full cursor-pointer rounded-xl border bg-white p-3 transition-all duration-150 ${borderClass} ${ringClass}`}
      >
        {/* Header bar */}
        <div className="mb-1.5 flex items-center justify-between gap-1.5">
          <div className="flex items-center gap-1.5 min-w-0">
            <div
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md"
              style={{ backgroundColor: `${d.folderColor}18`, color: d.folderColor }}
            >
              <Icon className="h-3.5 w-3.5" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-xs font-semibold text-[#141413]" title={file.file_path}>
                {file.name}
              </div>
            </div>
          </div>

          <span
            className="shrink-0 rounded px-1.5 py-0.5 text-[9px] font-mono font-medium"
            style={{ backgroundColor: `${d.folderColor}15`, color: d.folderColor }}
          >
            {file.folder}
          </span>
        </div>

        {/* Docstring or brief summary */}
        {file.docstring ? (
          <p className="mb-2 line-clamp-1 text-[10px] text-[#87867F] italic leading-tight">
            {file.docstring}
          </p>
        ) : null}

        {/* Metrics and badges */}
        <div className="flex items-center justify-between border-t border-[#F0EFEA] pt-2 text-[10px] text-[#5D5D55]">
          <div className="flex items-center gap-2">
            <span className="font-mono text-[#87867F]">{file.line_count} lines</span>
            {file.classes.length > 0 ? (
              <span className="rounded bg-[#F4F3EE] px-1 py-0.5 font-mono text-[9px] text-[#3D3929]">
                {file.classes.length} {file.classes.length === 1 ? 'class' : 'classes'}
              </span>
            ) : null}
          </div>

          <div className="flex items-center gap-2 font-mono text-[9px]">
            <span className="flex items-center gap-0.5 text-[#3B7A8C]" title={`Imports ${file.out_degree || 0} modules`}>
              <ArrowUpRight className="h-3 w-3" />
              {file.out_degree || 0}
            </span>
            <span className="flex items-center gap-0.5 text-[#D97706]" title={`Imported by ${file.in_degree || 0} modules`}>
              <ArrowDownRight className="h-3 w-3" />
              {file.in_degree || 0}
            </span>
          </div>
        </div>
      </div>

      <Handle
        type="source"
        position={Position.Bottom}
        className="!h-2 !w-2 !rounded-full !border !border-white !bg-[#C25E3E]"
      />
    </div>
  );
}

const nodeTypes = {
  architectureFile: ArchitectureFileCard,
};

interface Props {
  schemaData: SchemaData;
  selectedNode?: TopologyNode | null;
  onSelectNode: (node: TopologyNode | null) => void;
}

export default function LayeredSchemaView({ schemaData, selectedNode, onSelectNode }: Props) {
  const [selectedFolder, setSelectedFolder] = useState<string>('all');
  const [selectedFilePath, setSelectedFilePath] = useState<string | null>(null);
  const [hoveredFilePath, setHoveredFilePath] = useState<string | null>(null);
  const [isFilterBarCollapsed, setIsFilterBarCollapsed] = useState<boolean>(false);
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set());

  // Reset folder selection and card selection when workspace or file count changes
  useEffect(() => {
    setSelectedFolder('all');
    setSelectedFilePath(null);
    setHoveredFilePath(null);
    // Expand top-level folders by default for a hierarchical first view
    const topLevel = new Set<string>();
    for (const f of schemaData.files || []) {
      const first = f.folder.split('/')[0];
      if (first) topLevel.add(first);
    }
    setExpandedFolders(topLevel);
  }, [schemaData.project_name, schemaData.root_path, schemaData.total_files, schemaData.files]);

  // Sync selectedNode from Topology Canvas or click
  const activeSelected = useMemo(() => {
    if (selectedFilePath) return selectedFilePath;
    if (selectedNode) {
      return (selectedNode.properties?.file_path as string) || selectedNode.id;
    }
    return null;
  }, [selectedFilePath, selectedNode]);

  const activeFocus = hoveredFilePath || activeSelected;

  // Handle clicking a file card -> open in EntityDrawer
  const handleCardClick = useCallback((file: ArchitectureFile) => {
    setSelectedFilePath((prev) => (prev === file.file_path ? null : file.file_path));

    const topoNode: TopologyNode = {
      id: file.file_path,
      label: file.name,
      className: file.ext === '.md' ? 'Spec' : 'DataModel',
      folder: file.folder,
      degree: (file.in_degree || 0) + (file.out_degree || 0),
      properties: {
        file_path: file.file_path,
        name: file.name,
        folder: file.folder,
        line_count: file.line_count,
        classes: file.classes,
        functions: file.functions,
        raw_imports: file.raw_imports,
        docstring: file.docstring,
      },
    };
    onSelectNode(topoNode);
  }, [onSelectNode]);

  // Compute upstream (imports) and downstream (imported by) file sets for focus highlight
  const { upstreamSet, downstreamSet } = useMemo(() => {
    const upstream = new Set<string>();
    const downstream = new Set<string>();
    if (!activeFocus || !schemaData.dependencies) {
      return { upstreamSet: upstream, downstreamSet: downstream };
    }

    for (const dep of schemaData.dependencies) {
      if (dep.source === activeFocus) {
        upstream.add(dep.target);
      }
      if (dep.target === activeFocus) {
        downstream.add(dep.source);
      }
    }
    return { upstreamSet: upstream, downstreamSet: downstream };
  }, [activeFocus, schemaData.dependencies]);

  // Distinct folders
  const folderList = useMemo(() => {
    const set = new Set<string>();
    for (const f of schemaData.files || []) {
      set.add(f.folder);
    }
    return Array.from(set).sort();
  }, [schemaData.files]);

  // Hierarchical folder tree for the file explorer panel
  const folderTree = useMemo<FolderTreeNode[]>(() => {
    const root: FolderTreeNode = { name: '', path: '', children: [], files: [] };
    for (const f of schemaData.files || []) {
      const parts = f.folder.split('/').filter(Boolean);
      let node = root;
      let path = '';
      for (const part of parts) {
        path = path ? `${path}/${part}` : part;
        let child = node.children.find((c) => c.path === path);
        if (!child) {
          child = { name: part, path, children: [], files: [] };
          node.children.push(child);
        }
        node = child;
      }
      node.files.push(f);
    }
    const sortTree = (nodes: FolderTreeNode[]): FolderTreeNode[] => {
      nodes.sort((a, b) => a.name.localeCompare(b.name));
      for (const n of nodes) sortTree(n.children);
      return nodes;
    };
    return sortTree(root.children);
  }, [schemaData.files]);

  const toggleFolder = useCallback((folderPath: string) => {
    setExpandedFolders((prev) => {
      const next = new Set(prev);
      if (next.has(folderPath)) next.delete(folderPath);
      else next.add(folderPath);
      return next;
    });
  }, []);

  // Filtered files: selecting a folder includes all descendants
  const filteredFiles = useMemo(() => {
    const all = schemaData.files || [];
    if (selectedFolder === 'all') return all;
    return all.filter((f) => f.folder === selectedFolder || f.folder.startsWith(`${selectedFolder}/`));
  }, [schemaData.files, selectedFolder]);

  const renderTree = (nodes: FolderTreeNode[], depth: number): React.ReactNode => {
    return (
      <>
        {nodes.map((node) => {
          const isExpanded = expandedFolders.has(node.path);
          const isSelected = selectedFolder === node.path || selectedFolder.startsWith(node.path + '/');
          const childFileCount = node.files.length + node.children.reduce((sum, c) => sum + c.files.length, 0);
          return (
            <div key={node.path}>
              <div
                style={{ paddingLeft: depth * 14 }}
                onClick={() => {
                  setSelectedFolder(node.path);
                  toggleFolder(node.path);
                }}
                className={`flex items-center gap-1.5 rounded-md px-2 py-1.5 cursor-pointer text-xs transition-colors ${
                  isSelected
                    ? 'bg-[#FDF3EE] text-[#C25E3E] font-medium'
                    : 'text-[#54524F] hover:bg-[#F4F3EE] hover:text-[#1F1E1D]'
                }`}
              >
                <span className="flex w-4 shrink-0 items-center justify-center text-[#8C8983]">
                  {node.children.length > 0 ? (
                    isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />
                  ) : null}
                </span>
                <Folder size={13} className={`shrink-0 ${isSelected ? 'text-[#C25E3E]' : 'text-[#8C8983]'}`} />
                <span className="truncate font-medium">{node.name}</span>
                <span className="ml-auto font-mono text-[9px] text-[#8C8983]">{childFileCount}</span>
              </div>

              {isExpanded && (
                <div>
                  {node.files.map((f) => (
                    <div
                      key={f.file_path}
                      style={{ paddingLeft: (depth + 1) * 14 + 8 }}
                      onClick={() => handleCardClick(f)}
                      className={`flex items-center gap-1.5 rounded-md px-2 py-1 text-[11px] cursor-pointer transition-colors ${
                        selectedFilePath === f.file_path
                          ? 'bg-[#FDF3EE] text-[#C25E3E] font-medium'
                          : 'text-[#5D5D55] hover:bg-[#F4F3EE] hover:text-[#1F1E1D]'
                      }`}
                    >
                      <FileText size={12} className="shrink-0 text-[#8C8983]" />
                      <span className="truncate">{f.name}</span>
                    </div>
                  ))}
                  {renderTree(node.children, depth + 1)}
                </div>
              )}
            </div>
          );
        })}
      </>
    );
  };

  // Layout with Dagre
  const { nodes, edges } = useMemo(() => {
    const rawFiles = filteredFiles;
    const allDeps = schemaData.dependencies || [];

    if (rawFiles.length === 0) {
      return { nodes: [], edges: [] };
    }

    const fileSet = new Set(rawFiles.map((f) => f.file_path));

    const g = new Dagre.graphlib.Graph().setDefaultEdgeLabel(() => ({}));
    g.setGraph({
      rankdir: 'TB',
      nodesep: 40,
      ranksep: 70,
      marginx: 40,
      marginy: 40,
    });

    for (const f of rawFiles) {
      g.setNode(f.file_path, { width: NODE_WIDTH, height: NODE_HEIGHT });
    }

    const filteredDeps = allDeps.filter((d) => fileSet.has(d.source) && fileSet.has(d.target));
    for (const d of filteredDeps) {
      g.setEdge(d.source, d.target);
    }

    Dagre.layout(g);

    const isAnyFocused = Boolean(activeFocus);

    const layoutNodes: Node[] = rawFiles.map((f) => {
      const pos = g.node(f.file_path) || { x: 0, y: 0 };
      const isSelected = selectedFilePath === f.file_path;
      const isHovered = hoveredFilePath === f.file_path;
      const isUpstream = upstreamSet.has(f.file_path);
      const isDownstream = downstreamSet.has(f.file_path);
      const isSelf = isSelected || isHovered;

      const isDimmed = isAnyFocused && !isSelf && !isUpstream && !isDownstream;

      return {
        id: f.file_path,
        type: 'architectureFile',
        position: {
          x: pos.x - NODE_WIDTH / 2,
          y: pos.y - NODE_HEIGHT / 2,
        },
        width: NODE_WIDTH,
        height: NODE_HEIGHT,
        style: { width: NODE_WIDTH, height: NODE_HEIGHT },
        data: {
          file: f,
          folderColor: colorForFolder(f.folder),
          isSelected,
          isHovered,
          isUpstream,
          isDownstream,
          isDimmed,
          onClick: handleCardClick,
          onHover: setHoveredFilePath,
        },
      };
    });

    const layoutEdges: Edge[] = filteredDeps.map((d, idx) => {
      const isHighlightedUp = activeFocus === d.source && upstreamSet.has(d.target);
      const isHighlightedDown = activeFocus === d.target && downstreamSet.has(d.source);
      const isEdgeActive = isHighlightedUp || isHighlightedDown;
      const isEdgeDimmed = isAnyFocused && !isEdgeActive;

      let edgeColor = '#D1CEC4';
      let strokeWidth = 1.2;
      if (isHighlightedUp) {
        edgeColor = '#3B7A8C';
        strokeWidth = 2.4;
      } else if (isHighlightedDown) {
        edgeColor = '#D97706';
        strokeWidth = 2.4;
      }

      return {
        id: `dep-${d.source}-${d.target}-${idx}`,
        source: d.source,
        target: d.target,
        type: 'smoothstep',
        animated: isEdgeActive,
        style: {
          stroke: edgeColor,
          strokeWidth,
          opacity: isEdgeDimmed ? 0.2 : 1,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 14,
          height: 14,
          color: edgeColor,
        },
      };
    });

    return { nodes: layoutNodes, edges: layoutEdges };
  }, [
    filteredFiles,
    schemaData.dependencies,
    selectedFilePath,
    hoveredFilePath,
    activeFocus,
    upstreamSet,
    downstreamSet,
    handleCardClick,
  ]);

  return (
    <div className="relative flex h-full w-full flex-col bg-[#FAF9F5]">
      {/* Top Architecture Controls & Insights Bar */}
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[#E3E0D6] bg-white px-6 py-3 shadow-paper-sm">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#C25E3E]/10 text-[#C25E3E]">
            <Layers className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#141413]">
              {schemaData.project_name || 'Project'} · 工程架构与文件依赖图谱
            </h2>
            <div className="flex items-center gap-2 text-[11px] text-[#87867F]">
              <span>📁 {schemaData.total_files || (schemaData.files || []).length} 源文件</span>
              <span>•</span>
              <span>🔗 {schemaData.total_dependencies || (schemaData.dependencies || []).length} 条跨文件依赖</span>
              <span>•</span>
              <span>📦 {folderList.length} 个功能模块</span>
            </div>
          </div>
        </div>

        {/* Module Filter Pills & Collapse Toggle */}
        <div className="flex items-center gap-2">
          {!isFilterBarCollapsed ? (
            <div className="flex items-center gap-1.5 overflow-x-auto rounded-lg border border-[#E3E0D6] bg-[#F4F3EE] p-1 max-w-[580px]">
              <button
                onClick={() => setSelectedFolder('all')}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-all ${
                  selectedFolder === 'all'
                    ? 'bg-white text-[#141413] shadow-paper-sm font-semibold'
                    : 'text-[#5D5D55] hover:text-[#141413]'
                }`}
              >
                全部 ({schemaData.files?.length || 0})
              </button>
              {folderList.map((folder) => {
                const count = (schemaData.files || []).filter((f) => f.folder === folder).length;
                const color = colorForFolder(folder);
                const isSelected = selectedFolder === folder;
                return (
                  <button
                    key={folder}
                    onClick={() => setSelectedFolder(folder)}
                    className={`flex items-center gap-1.5 rounded-md px-2 py-1 text-xs transition-all whitespace-nowrap ${
                      isSelected
                        ? 'bg-white text-[#141413] shadow-paper-sm font-semibold'
                        : 'text-[#5D5D55] hover:text-[#141413]'
                    }`}
                  >
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />
                    <span>{folder}</span>
                    <span className="rounded bg-[#E3E0D6] px-1 text-[9px] text-[#5D5D55]">{count}</span>
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="flex items-center gap-1.5 rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-2.5 py-1 text-xs font-medium text-[#5D5D55]">
              <span>当前过滤: </span>
              <span className="font-semibold text-[#141413]">{selectedFolder === 'all' ? '全部模块' : selectedFolder}</span>
            </div>
          )}

          <button
            onClick={() => setIsFilterBarCollapsed((v) => !v)}
            title={isFilterBarCollapsed ? '展开模块筛选 (Expand Filters)' : '收起模块筛选 (Collapse Filters)'}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#E3E0D6] bg-white text-[#87867F] hover:border-[#C25E3E] hover:text-[#C25E3E] shadow-paper-xs"
          >
            {isFilterBarCollapsed ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
          </button>
        </div>

        {/* Legend */}
        <div className="hidden xl:flex items-center gap-3 text-[11px] text-[#5D5D55]">
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-[#3B7A8C]" />
            <span>上游依赖 (Imports)</span>
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-[#D97706]" />
            <span>下游调用 (Imported By)</span>
          </span>
        </div>
      </div>

      {/* Main Viewport: Folder Tree + Graph */}
      <div className="flex min-h-0 flex-1">
        {/* Hierarchical folder explorer */}
        <aside className="flex w-72 shrink-0 flex-col border-r border-[#E3E0D6] bg-white">
          <div className="flex items-center justify-between border-b border-[#F4F3EE] px-3 py-2">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#8C8983]">Folders</span>
            <button
              onClick={() => setSelectedFolder('all')}
              className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                selectedFolder === 'all' ? 'bg-[#FDF3EE] text-[#C25E3E]' : 'text-[#54524F] hover:bg-[#F4F3EE]'
              }`}
            >
              Show All
            </button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-2">
            {folderTree.length === 0 ? (
              <p className="px-2 py-4 text-[11px] text-[#8C8983]">No files scanned.</p>
            ) : (
              renderTree(folderTree, 0)
            )}
          </div>
        </aside>

        {/* Architecture dependency graph */}
        <div className="relative min-w-0 flex-1">
          <ReactFlow
            key={selectedFolder}
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ padding: 0.2 }}
            minZoom={0.15}
            maxZoom={2.2}
            onlyRenderVisibleElements={false}
          >
            <Background color="#E3E0D6" gap={20} size={1} />
            <Controls className="!border-[#E3E0D6] !bg-white !shadow-paper-md" />
            <MiniMap
              nodeColor={(n) => {
                const d = n.data as unknown as ArchitectureNodeData;
                return d?.folderColor || '#94A3B8';
              }}
              className="!border-[#E3E0D6] !bg-white/90 !shadow-paper-sm"
            />
          </ReactFlow>
        </div>
      </div>
    </div>
  );
}

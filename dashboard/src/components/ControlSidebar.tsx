import { useState } from 'react';
import {
  ChevronDown,
  ChevronRight,
  Filter,
  Folder,
  FolderGit2,
  Layers,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sliders,
  Zap,
} from 'lucide-react';
import type { ProjectDef, SchemaClassDef } from '../types';
import { colorForClass, colorForFolder } from '../lib/colorMap';

interface Props {
  classes: SchemaClassDef[];
  selectedClasses: Set<string>;
  onToggleClass: (className: string) => void;
  onAll: () => void;
  onNone: () => void;
  labelThreshold: number;
  onLabelThresholdChange: (value: number) => void;
  linkDistance: number;
  onLinkDistanceChange: (value: number) => void;
  repulsion: number;
  onRepulsionChange: (value: number) => void;
  searchQuery?: string;
  onSearchChange?: (query: string) => void;
  projects?: ProjectDef[];
  activeProject?: string;
  onSelectProject?: (projectName: string) => void;
  colorMode?: 'class' | 'folder';
  onColorModeChange?: (mode: 'class' | 'folder') => void;
  folders?: Array<{ folder: string; instanceCount: number }>;
  selectedFolders?: Set<string>;
  onToggleFolder?: (folder: string) => void;
  onAllFolders?: () => void;
  onNoneFolders?: () => void;
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}

export default function ControlSidebar({
  classes,
  selectedClasses,
  onToggleClass,
  onAll,
  onNone,
  labelThreshold,
  onLabelThresholdChange,
  linkDistance,
  onLinkDistanceChange,
  repulsion,
  onRepulsionChange,
  searchQuery = '',
  onSearchChange,
  projects = [],
  activeProject = 'SecureAuth-Gateway',
  onSelectProject,
  colorMode = 'class',
  onColorModeChange,
  folders = [],
  selectedFolders = new Set(),
  onToggleFolder,
  onAllFolders,
  onNoneFolders,
  isCollapsed = false,
  onToggleCollapse,
}: Props) {
  const [filterText, setFilterText] = useState('');

  // Accordion expansion states
  const [scopeExpanded, setScopeExpanded] = useState(true);
  const [colorExpanded, setColorExpanded] = useState(true);
  const [physicsExpanded, setPhysicsExpanded] = useState(true);
  const [filtersExpanded, setFiltersExpanded] = useState(true);

  const sorted = [...classes].sort((a, b) => a.layer - b.layer || a.className.localeCompare(a.className));
  const filteredClasses = sorted.filter((c) =>
    c.className.toLowerCase().includes(filterText.toLowerCase())
  );

  const filteredFolders = folders.filter((f) =>
    f.folder.toLowerCase().includes(filterText.toLowerCase())
  );

  const totalInstances = classes.reduce((sum, c) => sum + c.instanceCount, 0);

  if (isCollapsed) {
    return (
      <aside className="flex h-full w-12 flex-col items-center justify-between border-r border-[#E3E0D6] bg-white py-3 shadow-paper-sm transition-all duration-200 z-10">
        <div className="flex flex-col items-center gap-3">
          <button
            onClick={onToggleCollapse}
            title="展开控制面板 (Expand Sidebar)"
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] text-[#5D5D55] transition-colors hover:border-[#C25E3E] hover:text-[#C25E3E] shadow-paper-xs"
          >
            <PanelLeftOpen size={16} />
          </button>
          <div className="h-px w-6 bg-[#E3E0D6]" />
          <button
            onClick={() => onColorModeChange?.(colorMode === 'class' ? 'folder' : 'class')}
            title={`当前色彩模式: ${colorMode === 'class' ? '按本体类型' : '按目录文件夹'} (点击切换)`}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-[#87867F] hover:bg-[#F4F3EE] hover:text-[#141413]"
          >
            {colorMode === 'class' ? <Layers size={16} /> : <Folder size={16} />}
          </button>
          <button
            onClick={onToggleCollapse}
            title="搜索与过滤"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-[#87867F] hover:bg-[#F4F3EE] hover:text-[#141413]"
          >
            <Search size={16} />
          </button>
          <button
            onClick={onToggleCollapse}
            title="物理参数调节"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-[#87867F] hover:bg-[#F4F3EE] hover:text-[#141413]"
          >
            <Sliders size={16} />
          </button>
        </div>

        <div className="writing-vertical text-[10px] font-mono font-medium text-[#87867F] tracking-widest uppercase">
          CONTROLS
        </div>
      </aside>
    );
  }

  return (
    <aside className="flex h-full w-80 flex-col border-r border-[#E3E0D6] bg-white shadow-paper-sm transition-all duration-200">
      {/* Sidebar Header with Collapse Button */}
      <div className="flex items-center justify-between border-b border-[#F4F3EE] px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#F4F3EE] text-[#C25E3E]">
            <Sliders size={14} />
          </div>
          <div>
            <div className="text-[10px] font-mono uppercase tracking-wider text-[#8C8983]">
              Graph Controls
            </div>
            <div className="text-sm font-semibold tracking-tight text-[#1F1E1D]">
              Topology & Filters
            </div>
          </div>
        </div>

        <button
          onClick={onToggleCollapse}
          title="收起控制面板 (Collapse Sidebar)"
          className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] text-[#8C8983] transition-colors hover:border-[#C25E3E] hover:text-[#C25E3E]"
        >
          <PanelLeftClose size={14} />
        </button>
      </div>

      {/* Control Body */}
      <div className="flex-1 space-y-3.5 overflow-y-auto px-4 py-3.5">
        {/* Project Scope Context Card (Collapsible) */}
        <section className="rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-3 transition-all">
          <div
            className="flex cursor-pointer items-center justify-between"
            onClick={() => setScopeExpanded((v) => !v)}
          >
            <div className="flex items-center gap-1.5 text-[#C25E3E]">
              <FolderGit2 size={13} />
              <span className="text-[10px] font-bold uppercase tracking-widest">
                Active Scope
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="rounded-full bg-[#EEF7F2] px-2 py-0.5 text-[9px] font-mono font-semibold text-[#4E876A]">
                READY
              </span>
              {scopeExpanded ? <ChevronDown size={14} className="text-[#8C8983]" /> : <ChevronRight size={14} className="text-[#8C8983]" />}
            </div>
          </div>

          {scopeExpanded && (
            <div className="mt-2 pt-2 border-t border-[#E3E0D6]/60">
              <div className="font-semibold text-sm text-[#1F1E1D] tracking-tight truncate">
                {activeProject}
              </div>
              <div className="mt-0.5 text-[10px] text-[#8C8983]">
                SE-Ontology AST & Semantic Instance Graph
              </div>
            </div>
          )}
        </section>

        {/* Color Classification & Search (Collapsible) */}
        <section className="rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-3 transition-all">
          <div
            className="flex cursor-pointer items-center justify-between"
            onClick={() => setColorExpanded((v) => !v)}
          >
            <span className="text-[10px] font-bold uppercase tracking-widest text-[#8C8983]">
              Color & Search
            </span>
            <div className="flex items-center gap-1.5">
              <span className="text-[9px] font-mono font-medium text-[#C25E3E]">
                {colorMode === 'class' ? 'BY CLASS' : 'BY FOLDER'}
              </span>
              {colorExpanded ? <ChevronDown size={14} className="text-[#8C8983]" /> : <ChevronRight size={14} className="text-[#8C8983]" />}
            </div>
          </div>

          {colorExpanded && (
            <div className="mt-2.5 space-y-2.5 pt-2 border-t border-[#E3E0D6]/60">
              <div className="grid grid-cols-2 gap-1 rounded-lg border border-[#E3E0D6] bg-white p-0.5">
                <button
                  onClick={() => onColorModeChange?.('class')}
                  className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-medium transition-all ${
                    colorMode === 'class'
                      ? 'bg-[#FAF9F5] text-[#C25E3E] font-semibold shadow-xs border border-[#E3E0D6]'
                      : 'text-[#8C8983] hover:text-[#1F1E1D]'
                  }`}
                >
                  <Layers size={13} />
                  <span>By Class</span>
                </button>
                <button
                  onClick={() => onColorModeChange?.('folder')}
                  className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-medium transition-all ${
                    colorMode === 'folder'
                      ? 'bg-[#FAF9F5] text-[#C25E3E] font-semibold shadow-xs border border-[#E3E0D6]'
                      : 'text-[#8C8983] hover:text-[#1F1E1D]'
                  }`}
                >
                  <Folder size={13} />
                  <span>By Folder</span>
                </button>
              </div>

              <div className="relative">
                <Search size={13} className="absolute left-2.5 top-2.5 text-[#8C8983]" />
                <input
                  type="text"
                  placeholder="Filter class, folder, or label..."
                  value={searchQuery || filterText}
                  onChange={(e) => {
                    setFilterText(e.target.value);
                    onSearchChange?.(e.target.value);
                  }}
                  className="w-full rounded-lg border border-[#E3E0D6] bg-white py-1.5 pl-8 pr-3 text-xs text-[#1F1E1D] placeholder-[#8C8983] outline-none transition-colors focus:border-[#C25E3E]"
                />
              </div>
            </div>
          )}
        </section>

        {/* Physics & Force Parameters (Collapsible) */}
        <section className="rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-3 transition-all space-y-2.5">
          <div
            className="flex cursor-pointer items-center justify-between"
            onClick={() => setPhysicsExpanded((v) => !v)}
          >
            <div className="flex items-center gap-1.5">
              <Zap size={12} className="text-[#D97706]" />
              <span className="text-[10px] font-bold uppercase tracking-widest text-[#8C8983]">
                Physics & Scale
              </span>
            </div>
            {physicsExpanded ? <ChevronDown size={14} className="text-[#8C8983]" /> : <ChevronRight size={14} className="text-[#8C8983]" />}
          </div>

          {physicsExpanded && (
            <div className="space-y-3 pt-2 border-t border-[#E3E0D6]/60">
              {/* Label Visibility */}
              <div>
                <div className="mb-1.5 flex items-center justify-between text-xs text-[#54524F]">
                  <span>Label Threshold</span>
                  <span className="rounded-md bg-white border border-[#E3E0D6] px-1.5 py-0.5 text-[10px] font-mono text-[#54524F]">
                    {labelThreshold === 0 ? 'SHOW ALL' : `Degree ≥ ${labelThreshold}`}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="range"
                    min={0}
                    max={15}
                    value={labelThreshold}
                    onChange={(e) => onLabelThresholdChange(Number(e.target.value))}
                    className="flex-1"
                  />
                  <input
                    type="number"
                    min={0}
                    max={999}
                    value={labelThreshold}
                    onChange={(e) => onLabelThresholdChange(Number(e.target.value) || 0)}
                    className="w-10 rounded-md border border-[#E3E0D6] bg-white px-1 py-0.5 text-center font-mono text-xs text-[#1F1E1D] outline-none focus:border-[#C25E3E]"
                  />
                </div>
              </div>

              {/* Link Distance */}
              <div>
                <div className="mb-1 flex justify-between text-xs text-[#54524F]">
                  <span>Link Distance</span>
                  <span className="font-mono text-[#1F1E1D] font-medium">{linkDistance}</span>
                </div>
                <input
                  type="range"
                  min={50}
                  max={500}
                  value={linkDistance}
                  onChange={(e) => onLinkDistanceChange(Number(e.target.value))}
                  className="w-full"
                />
              </div>

              {/* Repulsion / Charge */}
              <div>
                <div className="mb-1 flex justify-between text-xs text-[#54524F]">
                  <span>Repulsion / Charge</span>
                  <span className="font-mono text-[#1F1E1D] font-medium">{repulsion}</span>
                </div>
                <input
                  type="range"
                  min={-2500}
                  max={-100}
                  value={repulsion}
                  onChange={(e) => onRepulsionChange(Number(e.target.value))}
                  className="w-full"
                />
              </div>
            </div>
          )}
        </section>

        {/* Filter List: Switches based on colorMode (Collapsible) */}
        <section className="rounded-xl border border-[#E3E0D6] bg-[#FAF9F5] p-3 transition-all">
          <div
            className="flex cursor-pointer items-center justify-between"
            onClick={() => setFiltersExpanded((v) => !v)}
          >
            <div className="flex items-center gap-1.5">
              <Filter size={12} className="text-[#8C8983]" />
              <span className="text-[10px] font-bold uppercase tracking-widest text-[#8C8983]">
                {colorMode === 'class' ? 'Ontology Classes' : 'Directory Folders'}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
                <button
                  onClick={colorMode === 'class' ? onAll : onAllFolders}
                  className="rounded border border-[#E3E0D6] bg-white px-1.5 py-0.5 text-[9px] font-medium text-[#54524F] transition-colors hover:border-[#D1CEC4] hover:bg-[#FAF9F5]"
                >
                  All
                </button>
                <button
                  onClick={colorMode === 'class' ? onNone : onNoneFolders}
                  className="rounded border border-[#E3E0D6] bg-white px-1.5 py-0.5 text-[9px] font-medium text-[#54524F] transition-colors hover:border-[#D1CEC4] hover:bg-[#FAF9F5]"
                >
                  None
                </button>
              </div>
              {filtersExpanded ? <ChevronDown size={14} className="text-[#8C8983]" /> : <ChevronRight size={14} className="text-[#8C8983]" />}
            </div>
          </div>

          {filtersExpanded && (
            <div className="mt-2 pt-2 border-t border-[#E3E0D6]/60">
              {colorMode === 'class' ? (
                <div className="max-h-[240px] space-y-1 overflow-y-auto pr-1">
                  {filteredClasses.map((c) => {
                    const checked = selectedClasses.has(c.className);
                    const color = colorForClass(c.className);
                    return (
                      <div
                        key={c.className}
                        onClick={() => onToggleClass(c.className)}
                        className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition-all duration-120 ${
                          checked
                            ? 'border-[#E3E0D6] bg-white text-[#1F1E1D] shadow-2xs'
                            : 'border-transparent text-[#8C8983] hover:bg-[#F4F3EE] hover:text-[#54524F]'
                        }`}
                      >
                        <span
                          className="flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded border transition-colors"
                          style={{
                            backgroundColor: checked ? color : '#FFFFFF',
                            borderColor: checked ? color : '#D1CEC4',
                          }}
                        >
                          {checked && <span className="h-1.5 w-1.5 rounded-xs bg-white" />}
                        </span>

                        <span
                          className="h-2 w-2 shrink-0 rounded-full"
                          style={{ background: color }}
                        />

                        <span className="flex-1 truncate font-medium">{c.className}</span>

                        <span
                          className="rounded px-1.5 py-0.2 text-[10px] font-mono"
                          style={{
                            backgroundColor: c.instanceCount > 0 ? `${color}18` : '#F4F3EE',
                            color: c.instanceCount > 0 ? color : '#8C8983',
                          }}
                        >
                          {c.instanceCount}
                        </span>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="max-h-[240px] space-y-1 overflow-y-auto pr-1">
                  {filteredFolders.map((f) => {
                    const checked = selectedFolders.has(f.folder);
                    const color = colorForFolder(f.folder);
                    return (
                      <div
                        key={f.folder}
                        onClick={() => onToggleFolder?.(f.folder)}
                        className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition-all duration-120 ${
                          checked
                            ? 'border-[#E3E0D6] bg-white text-[#1F1E1D] shadow-2xs'
                            : 'border-transparent text-[#8C8983] hover:bg-[#F4F3EE] hover:text-[#54524F]'
                        }`}
                      >
                        <span
                          className="flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded border transition-colors"
                          style={{
                            backgroundColor: checked ? color : '#FFFFFF',
                            borderColor: checked ? color : '#D1CEC4',
                          }}
                        >
                          {checked && <span className="h-1.5 w-1.5 rounded-xs bg-white" />}
                        </span>

                        <span
                          className="h-2 w-2 shrink-0 rounded-full"
                          style={{ background: color }}
                        />

                        <span className="flex-1 truncate font-medium font-mono text-[11px]">
                          📁 {f.folder}
                        </span>

                        <span
                          className="rounded px-1.5 py-0.2 text-[10px] font-mono"
                          style={{
                            backgroundColor: f.instanceCount > 0 ? `${color}18` : '#F4F3EE',
                            color: f.instanceCount > 0 ? color : '#8C8983',
                          }}
                        >
                          {f.instanceCount}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {/* Footer Status */}
      <div className="border-t border-[#F4F3EE] bg-[#FAF9F5] px-4 py-2.5 text-[10px] font-mono text-[#8C8983] flex justify-between">
        {colorMode === 'class' ? (
          <span>Classes: {selectedClasses.size} / {classes.length}</span>
        ) : (
          <span>Folders: {selectedFolders.size} / {folders.length}</span>
        )}
        <span>Instances: {totalInstances}</span>
      </div>
    </aside>
  );
}

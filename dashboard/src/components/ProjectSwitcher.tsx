import { useEffect, useRef, useState } from 'react';
import {
  Check,
  ChevronDown,
  FolderGit2,
  FolderOpen,
  FolderPlus,
  Loader2,
  Sparkles,
} from 'lucide-react';
import type { ProjectDef } from '../types';
import { fetchProjects, switchWorkspace } from '../api/client';

interface Props {
  activeProject: string;
  projects?: ProjectDef[];
  onProjectSwitched: () => void;
}

export default function ProjectSwitcher({ activeProject, onProjectSwitched }: Props) {
  const [isOpen, setIsOpen] = useState(false);
  const [showAddDialog, setShowAddDialog] = useState(false);
  const [customPath, setCustomPath] = useState('');
  const [switching, setSwitching] = useState(false);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const [projectList, setProjectList] = useState<ProjectDef[]>([]);
  const [workspaceRoot, setWorkspaceRoot] = useState<string>('');

  const containerRef = useRef<HTMLDivElement>(null);

  const loadProjects = async () => {
    try {
      const data = await fetchProjects();
      if (data.projects && data.projects.length > 0) {
        setProjectList(data.projects);
      }
      if (data.workspace_root) {
        setWorkspaceRoot(data.workspace_root);
      }
    } catch {
      // Ignore network errors
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  useEffect(() => {
    if (isOpen) {
      loadProjects();
    }
  }, [isOpen]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSwitchProject = async (targetPath: string) => {
    if (!targetPath) return;
    setSwitching(true);
    setSwitchError(null);
    try {
      const data = await switchWorkspace(targetPath);
      if (data.status === 'error') {
        throw new Error(data.message || 'Failed to switch project');
      }
      setIsOpen(false);
      setShowAddDialog(false);
      await onProjectSwitched();
      await loadProjects();
    } catch (err: any) {
      setSwitchError(err.message || 'Switch failed');
    } finally {
      setSwitching(false);
    }
  };

  return (
    <div ref={containerRef} className="relative inline-block text-left">
      {/* Trigger Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2.5 rounded-lg border border-[#E3E0D6] bg-white px-3 py-1.5 text-xs font-medium text-[#1F1E1D] shadow-paper-sm transition-all hover:border-[#D1CEC4] hover:bg-[#FAF9F5]"
      >
        <div className="flex h-5 w-5 items-center justify-center rounded bg-[#F4F3EE] text-[#C25E3E]">
          <FolderGit2 size={13} />
        </div>
        <div className="flex flex-col text-left">
          <span className="text-[10px] uppercase font-mono tracking-wider text-[#8C8983] leading-none">
            Workspace
          </span>
          <span className="max-w-[180px] truncate font-medium text-[#1F1E1D] text-xs mt-0.5">
            {activeProject || 'onto-agent'}
          </span>
        </div>
        <ChevronDown size={13} className={`text-[#8C8983] transition-transform duration-150 ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {/* Dropdown Menu */}
      {isOpen && (
        <div className="absolute left-0 mt-1.5 w-80 origin-top-left rounded-xl border border-[#E3E0D6] bg-white p-1.5 shadow-paper-lg z-50 animate-in fade-in zoom-in-95">
          <div className="flex items-center justify-between px-3 py-1.5 text-[10px] font-mono uppercase tracking-wider text-[#8C8983] border-b border-[#F4F3EE]">
            <span>Active Workspaces</span>
            {switching && <Loader2 size={11} className="animate-spin text-[#C25E3E]" />}
          </div>

          <div className="max-h-64 overflow-y-auto py-1 space-y-0.5">
            {projectList.length === 0 ? (
              <div
                onClick={() => workspaceRoot && handleSwitchProject(workspaceRoot)}
                className="flex items-center justify-between rounded-lg px-3 py-2 text-xs text-[#1F1E1D] hover:bg-[#F4F3EE] cursor-pointer"
              >
                <div className="flex items-center gap-2 truncate">
                  <FolderOpen size={14} className="text-[#C25E3E] shrink-0" />
                  <span className="truncate font-mono">{activeProject || 'onto-agent'}</span>
                </div>
                <Check size={14} className="text-[#C25E3E]" />
              </div>
            ) : (
              projectList.map((p) => {
                const isActive = p.name === activeProject || p.title === activeProject || (p.path && p.path === workspaceRoot);
                const targetPath = p.path || p.id;
                return (
                  <div
                    key={p.id || p.name}
                    onClick={() => targetPath && handleSwitchProject(targetPath)}
                    className={`flex items-center justify-between rounded-lg px-3 py-2 text-xs transition-colors cursor-pointer ${
                      isActive
                        ? 'bg-[#FDF3EE] text-[#C25E3E] font-medium'
                        : 'text-[#54524F] hover:bg-[#F4F3EE] hover:text-[#1F1E1D]'
                    }`}
                  >
                    <div className="flex items-center gap-2 truncate">
                      <FolderOpen size={14} className={isActive ? 'text-[#C25E3E]' : 'text-[#8C8983]'} />
                      <div className="flex flex-col truncate">
                        <span className="truncate font-semibold">{p.name}</span>
                        {p.path && (
                          <span className="text-[9.5px] font-mono text-[#8C8983] truncate">{p.path}</span>
                        )}
                      </div>
                    </div>
                    {isActive && <Check size={14} className="text-[#C25E3E] shrink-0" />}
                  </div>
                );
              })
            )}
          </div>

          {/* Add / Open new local workspace */}
          <div className="border-t border-[#F4F3EE] pt-1 mt-1">
            <button
              onClick={() => {
                setShowAddDialog(true);
                setIsOpen(false);
              }}
              className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-[#C25E3E] hover:bg-[#FDF3EE] transition-colors"
            >
              <FolderPlus size={14} />
              <span>Open & Scan Any Local Folder...</span>
            </button>
          </div>
        </div>
      )}

      {/* Switch Path Dialog Modal */}
      {showAddDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-2xl border border-[#E3E0D6] bg-white p-6 shadow-paper-lg">
            <div className="flex items-center gap-2 text-[#1F1E1D] font-bold text-sm mb-1">
              <Sparkles size={16} className="text-[#C25E3E]" />
              <span>Switch Workspace & Ingest All Files</span>
            </div>
            <p className="text-xs text-[#54524F] mb-3">
              Enter the absolute path to any local Git repository or folder on your computer. All files and AST imports will be scanned in real-time.
            </p>

            {/* Quick Presets (derived from active workspace root) */}
            {workspaceRoot && (
              <div className="mb-3 flex flex-wrap gap-1.5">
                <span className="text-[10px] font-mono uppercase text-[#8C8983] self-center mr-1">Presets:</span>
                {[
                  { label: 'Workspace Root', path: workspaceRoot },
                  { label: 'src/storage', path: `${workspaceRoot}/src/onto_agent/storage` },
                  { label: 'src/engine', path: `${workspaceRoot}/src/onto_agent/engine` },
                  { label: 'dashboard', path: `${workspaceRoot}/dashboard` },
                ].map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => setCustomPath(preset.path)}
                    className="rounded border border-[#E3E0D6] bg-[#FAF9F5] px-2 py-0.5 font-mono text-[10px] text-[#54524F] hover:border-[#C25E3E] hover:text-[#C25E3E]"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            )}

            <input
              type="text"
              placeholder="e.g. C:\Users\Zs\Desktop\Onto-agent\src\onto_agent\storage"
              value={customPath}
              onChange={(e) => setCustomPath(e.target.value)}
              className="w-full rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] px-3.5 py-2 font-mono text-xs text-[#1F1E1D] placeholder-[#8C8983] outline-none focus:border-[#C25E3E] focus:bg-white transition-all"
            />

            {switchError && (
              <p className="mt-2 text-xs text-[#C24134] font-mono">{switchError}</p>
            )}

            <div className="mt-5 flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={() => setShowAddDialog(false)}
                className="rounded-lg px-3.5 py-1.5 text-xs font-medium text-[#54524F] hover:text-[#1F1E1D] hover:bg-[#F4F3EE] transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={switching || !customPath.trim()}
                onClick={() => handleSwitchProject(customPath.trim())}
                className="flex items-center gap-2 rounded-lg bg-[#C25E3E] px-4 py-2 text-xs font-semibold text-white shadow-paper-sm transition-all hover:bg-[#AC4E30] disabled:opacity-50"
              >
                {switching ? (
                  <>
                    <Loader2 size={13} className="animate-spin" /> Scanning All Files...
                  </>
                ) : (
                  'Scan & Load Folder'
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

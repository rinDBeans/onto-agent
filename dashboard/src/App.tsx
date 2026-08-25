import { useEffect, useMemo, useRef, useState } from 'react';
import { Folder, Layers, Loader2, Network, Orbit, Sparkles, Zap } from 'lucide-react';
import type { SchemaData, TopologyData, TopologyLink, TopologyNode } from './types';
import { fetchSchema, fetchTopology, fetchTopologyVersion } from './api/client';
import { generateMockTopology, getMockSchema } from './data/mockData';
import { extractNodeFolder } from './lib/colorMap';
import LayeredSchemaView from './components/LayeredSchemaView';
import InstanceGalaxy3D from './components/InstanceGalaxy3D';
import ControlSidebar from './components/ControlSidebar';
import EntityDrawer from './components/EntityDrawer';
import AgentWorkbenchModal from './components/AgentWorkbenchModal';
import ProjectSwitcher from './components/ProjectSwitcher';

type ViewMode = 'layered' | 'galaxy';
type ColorMode = 'class' | 'folder';

export default function App() {
  const [view, setView] = useState<ViewMode>('galaxy');
  const [colorMode, setColorMode] = useState<ColorMode>('class');
  const [schema, setSchema] = useState<SchemaData | null>(null);
  const [topology, setTopology] = useState<TopologyData | null>(null);
  const [apiOnline, setApiOnline] = useState(false);
  const [dataSource, setDataSource] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const versionRef = useRef<string>('');

  const [selectedClass, setSelectedClass] = useState<string | null>(null);
  const [expandedClasses, setExpandedClasses] = useState<Record<string, boolean>>({});
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [selectedNode, setSelectedNode] = useState<TopologyNode | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  const [labelThreshold, setLabelThreshold] = useState(20);
  const [linkDistance, setLinkDistance] = useState(260);
  const [repulsion, setRepulsion] = useState(-1000);
  const [selectedClasses, setSelectedClasses] = useState<Set<string>>(new Set());
  const [selectedFolders, setSelectedFolders] = useState<Set<string>>(new Set());
  const [workbenchOpen, setWorkbenchOpen] = useState(false);

  const activeProjectName = useMemo(() => {
    if (topology?.active_project) return topology.active_project;
    if (topology?.projects && topology.projects.length > 0) return topology.projects[0].name;
    return 'SecureAuth-Gateway';
  }, [topology]);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [s, t, v] = await Promise.all([fetchSchema(), fetchTopology(), fetchTopologyVersion()]);
        if (!cancelled) {
          setSchema(s);
          setTopology(t);
          setApiOnline(true);
          setDataSource(t.dataSource ?? v.dataSource ?? 'live_kuzu');
          versionRef.current = v.revision_id ?? t.revision_id ?? '';
        }
      } catch {
        if (!cancelled) {
          const mockTopology = generateMockTopology();
          const counts: Record<string, number> = {};
          for (const n of mockTopology.nodes) counts[n.className] = (counts[n.className] ?? 0) + 1;
          setSchema(getMockSchema(counts));
          setTopology(mockTopology);
          setApiOnline(false);
          setDataSource('mock_fallback');
          versionRef.current = 'mock-fallback';
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  // Compute folder statistics across all nodes
  const folderStats = useMemo(() => {
    if (!topology || !topology.nodes) return [];
    const map = new Map<string, number>();
    for (const n of topology.nodes) {
      const f = extractNodeFolder(n);
      map.set(f, (map.get(f) ?? 0) + 1);
    }
    return Array.from(map.entries())
      .map(([folder, count]) => ({ folder, instanceCount: count }))
      .sort((a, b) => b.instanceCount - a.instanceCount);
  }, [topology]);

  // Synchronize selection filter sets when topology revision or active project changes
  useEffect(() => {
    if (topology && topology.nodes.length > 0) {
      const allClassNames = new Set(topology.nodes.map((n) => n.className));
      if (schema && schema.classes) {
        for (const c of schema.classes) allClassNames.add(c.className);
      }
      setSelectedClasses(allClassNames);

      const allF = new Set(topology.nodes.map((n) => extractNodeFolder(n)));
      setSelectedFolders(allF);
    }
  }, [topology?.revision_id, topology?.active_project]);

  // Real-time backend sync poller (every 1.5s)
  useEffect(() => {
    const id = window.setInterval(async () => {
      try {
        const v = await fetchTopologyVersion();
        if (v.revision_id && v.revision_id !== versionRef.current) {
          versionRef.current = v.revision_id;
          const [s, t] = await Promise.all([fetchSchema(), fetchTopology()]);
          setSchema(s);
          setTopology(t);
          setApiOnline(true);
          setDataSource(t.dataSource ?? v.dataSource ?? 'live_kuzu');
          setSelectedNode(null);
        }
      } catch {
        // Backend temporarily busy
      }
    }, 1500);
    return () => window.clearInterval(id);
  }, []);

  const schemaWithCounts = useMemo<SchemaData | null>(() => {
    if (!schema) return null;
    if (!topology) return schema;
    const counts = new Map<string, number>();
    for (const n of topology.nodes) counts.set(n.className, (counts.get(n.className) ?? 0) + 1);
    return {
      ...schema,
      classes: schema.classes.map((c) => ({
        ...c,
        instanceCount: counts.get(c.className) ?? c.instanceCount,
      })),
    };
  }, [schema, topology]);

  const filteredTopology = useMemo<TopologyData>(() => {
    if (!topology || !topology.nodes.length) return { nodes: [], links: [] };

    let nodes = topology.nodes;
    if (colorMode === 'class') {
      const activeFilter = selectedClasses.size > 0 ? selectedClasses : new Set(topology.nodes.map((n) => n.className));
      nodes = nodes.filter((n) => activeFilter.has(n.className));
    } else {
      const activeFolders = selectedFolders.size > 0 ? selectedFolders : new Set(folderStats.map((f) => f.folder));
      nodes = nodes.filter((n) => activeFolders.has(extractNodeFolder(n)));
    }

    const allowed = new Set(nodes.map((n) => n.id));
    const links = topology.links.filter((l) => {
      const s = typeof l.source === 'object' && l.source !== null ? (l.source as Record<string, unknown>).id : l.source;
      const t = typeof l.target === 'object' && l.target !== null ? (l.target as Record<string, unknown>).id : l.target;
      return allowed.has(String(s)) && allowed.has(String(t));
    });

    return {
      nodes,
      links,
      projects: topology.projects,
      active_project: topology.active_project,
      dataSource: topology.dataSource,
      revision_id: topology.revision_id,
    };
  }, [topology, colorMode, selectedClasses, selectedFolders, folderStats]);

  const selectedNodeLinks = useMemo<TopologyLink[]>(() => {
    if (!selectedNode || !topology) return [];
    return topology.links.filter((l) => {
      const s = typeof l.source === 'object' && l.source !== null ? (l.source as Record<string, unknown>).id : l.source;
      const t = typeof l.target === 'object' && l.target !== null ? (l.target as Record<string, unknown>).id : l.target;
      return s === selectedNode.id || t === selectedNode.id;
    });
  }, [selectedNode, topology]);

  const handleToggleClass = (className: string) => {
    setSelectedClasses((prev) => {
      const next = new Set(prev);
      if (next.has(className)) next.delete(className);
      else next.add(className);
      return next;
    });
  };

  const handleToggleFolder = (folder: string) => {
    setSelectedFolders((prev) => {
      const next = new Set(prev);
      if (next.has(folder)) next.delete(folder);
      else next.add(folder);
      return next;
    });
  };

  const handleToggleExpanded = (className: string) => {
    setExpandedClasses((prev) => ({ ...prev, [className]: !prev[className] }));
  };

  const handleFilterFolderFromDrawer = (targetFolder: string) => {
    setColorMode('folder');
    setSelectedFolders(new Set([targetFolder]));
  };

  const nodeCount = topology?.nodes.length ?? 0;
  const linkCount = topology?.links.length ?? 0;

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#FAF9F5] text-[#1F1E1D] font-sans antialiased selection:bg-[#FDF3EE] selection:text-[#C25E3E]">
      {/* Top Header */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-[#E3E0D6] bg-white px-5 shadow-paper-sm z-20">
        {/* Left Branding & Project Switcher */}
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#C25E3E] text-white shadow-paper-sm">
              <Sparkles size={16} />
            </div>
            <div>
              <div className="flex items-center gap-1.5 leading-none">
                <span className="font-bold text-sm tracking-tight text-[#1F1E1D]">OntoAgent</span>
                <span className="rounded bg-[#F4F3EE] px-1 py-0.2 font-mono text-[10px] text-[#8C8983] border border-[#E3E0D6]">
                  v1.1
                </span>
              </div>
              <p className="font-mono text-[9.5px] text-[#8C8983] mt-0.5 tracking-tight">
                Cognitive Graph Explorer
              </p>
            </div>
          </div>

          <div className="h-4 w-px bg-[#E3E0D6]" />

          {/* Project Switcher */}
          <ProjectSwitcher
            projects={topology?.projects}
            activeProject={activeProjectName}
            onProjectSwitched={async () => {
              try {
                setSelectedNode(null);
                versionRef.current = '';
                const [s, t] = await Promise.all([fetchSchema(), fetchTopology()]);
                setSchema(s);
                setTopology(t);
                if (t.revision_id) versionRef.current = t.revision_id;
              } catch (e) {
                console.error(e);
              }
            }}
          />
        </div>

        {/* Center Telemetry Counter */}
        <div className="hidden md:flex items-center gap-3">
          <div className="flex items-center gap-2 rounded-full border border-[#E3E0D6] bg-[#FAF9F5] px-3.5 py-1 text-xs font-mono">
            <span className="text-[#8C8983]">GRAPH:</span>
            <span className="font-semibold text-[#1F1E1D]">{nodeCount}</span> <span className="text-[#8C8983]">Nodes</span>
            <span className="text-[#D1CEC4]">|</span>
            <span className="font-semibold text-[#1F1E1D]">{linkCount}</span> <span className="text-[#8C8983]">Edges</span>
          </div>

          <span
            className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-[10px] font-mono font-medium uppercase tracking-wider ${
              apiOnline
                ? 'border-[#4E876A]/30 bg-[#EEF7F2] text-[#4E876A]'
                : 'border-[#D97706]/30 bg-[#FEF3C7] text-[#B45309]'
            }`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${apiOnline ? 'bg-[#4E876A]' : 'bg-[#D97706]'}`} />
            {apiOnline ? (dataSource === 'live_kuzu' ? 'LIVE KÙZU' : 'FASTAPI') : 'OFFLINE'}
          </span>
        </div>

        {/* View Switcher Capsule & Workbench Action */}
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => setWorkbenchOpen(true)}
            className="flex items-center gap-1.5 rounded-lg border border-[#C25E3E] bg-[#C25E3E] px-3.5 py-1.5 text-xs font-medium text-white shadow-paper-sm transition-all hover:bg-[#AC4E30]"
          >
            <Zap size={14} />
            <span>Workbench</span>
          </button>

          <div className="flex rounded-lg border border-[#E3E0D6] bg-[#FAF9F5] p-1">
            <button
              onClick={() => setView('layered')}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-all duration-150 ${
                view === 'layered'
                  ? 'bg-white text-[#1F1E1D] font-semibold shadow-paper-sm'
                  : 'text-[#8C8983] hover:text-[#1F1E1D]'
              }`}
            >
              <Network size={14} className={view === 'layered' ? 'text-[#C25E3E]' : ''} />
              Architecture & Dependencies
            </button>
            <button
              onClick={() => setView('galaxy')}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-all duration-150 ${
                view === 'galaxy'
                  ? 'bg-white text-[#1F1E1D] font-semibold shadow-paper-sm'
                  : 'text-[#8C8983] hover:text-[#1F1E1D]'
              }`}
            >
              <Orbit size={14} className={view === 'galaxy' ? 'text-[#C25E3E]' : ''} />
              Topology Canvas
            </button>
          </div>
        </div>
      </header>

      {/* Main Canvas Body */}
      <main className="relative min-h-0 flex-1 overflow-hidden">
        {loading && (
          <div className="flex h-full flex-col items-center justify-center gap-3 text-[#8C8983]">
            <Loader2 size={24} className="animate-spin text-[#C25E3E]" />
            <span className="font-mono text-xs uppercase tracking-widest text-[#8C8983]">
              Loading Ontology Knowledge Graph…
            </span>
          </div>
        )}

        {!loading && view === 'layered' && schemaWithCounts && (
          <div className="relative h-full w-full overflow-hidden">
            <LayeredSchemaView
              key={schemaWithCounts.root_path || schemaWithCounts.project_name || 'layered'}
              schemaData={schemaWithCounts}
              selectedNode={selectedNode}
              onSelectNode={setSelectedNode}
            />
            {selectedNode && (
              <div className="absolute inset-y-0 right-0 z-30">
                <EntityDrawer
                  node={selectedNode}
                  relatedLinks={selectedNodeLinks}
                  onClose={() => setSelectedNode(null)}
                  projectName={activeProjectName}
                  onFilterFolder={handleFilterFolderFromDrawer}
                />
              </div>
            )}
          </div>
        )}

        {!loading && view === 'galaxy' && schemaWithCounts && topology && (
          <div className="flex h-full w-full overflow-hidden">
            <ControlSidebar
              classes={schemaWithCounts.classes}
              selectedClasses={selectedClasses}
              onToggleClass={handleToggleClass}
              onAll={() => setSelectedClasses(new Set(schemaWithCounts.classes.map((c) => c.className)))}
              onNone={() => setSelectedClasses(new Set())}
              labelThreshold={labelThreshold}
              onLabelThresholdChange={setLabelThreshold}
              linkDistance={linkDistance}
              onLinkDistanceChange={setLinkDistance}
              repulsion={repulsion}
              onRepulsionChange={setRepulsion}
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
              projects={topology.projects}
              activeProject={activeProjectName}
              colorMode={colorMode}
              onColorModeChange={setColorMode}
              folders={folderStats}
              selectedFolders={selectedFolders}
              onToggleFolder={handleToggleFolder}
              onAllFolders={() => setSelectedFolders(new Set(folderStats.map((f) => f.folder)))}
              onNoneFolders={() => setSelectedFolders(new Set())}
              isCollapsed={isSidebarCollapsed}
              onToggleCollapse={() => setIsSidebarCollapsed((v) => !v)}
            />
            <div className="relative h-full min-w-0 flex-1 overflow-hidden bg-[#090A0F] border-l border-[#E3E0D6]">
              <InstanceGalaxy3D
                topology={filteredTopology}
                labelThreshold={labelThreshold}
                linkDistance={linkDistance}
                repulsion={repulsion}
                selectedNode={selectedNode}
                onSelectNode={setSelectedNode}
                searchQuery={searchQuery}
                projectName={activeProjectName}
                colorMode={colorMode}
                onToggleColorMode={() => setColorMode((m) => (m === 'class' ? 'folder' : 'class'))}
              />
              {selectedNode && (
                <div className="absolute inset-y-0 right-0 z-30">
                  <EntityDrawer
                    node={selectedNode}
                    relatedLinks={selectedNodeLinks}
                    onClose={() => setSelectedNode(null)}
                    projectName={activeProjectName}
                    onFilterFolder={handleFilterFolderFromDrawer}
                  />
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      <AgentWorkbenchModal
        isOpen={workbenchOpen}
        onClose={() => setWorkbenchOpen(false)}
        currentProject={activeProjectName}
        onRefresh={async () => {
          try {
            const [s, t] = await Promise.all([fetchSchema(), fetchTopology()]);
            setSchema(s);
            setTopology(t);
          } catch (e) {
            console.error('Failed to reload topology', e);
          }
        }}
      />
    </div>
  );
}

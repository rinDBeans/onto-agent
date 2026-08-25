import { useEffect, useRef, useState, useCallback } from 'react';
import ForceGraph, { type NodeObject, type LinkObject } from 'force-graph';
import { forceCenter, forceCollide, forceRadial, forceX, forceY } from 'd3-force-3d';
import { Focus, Folder, Layers, Minus, Plus, Tag } from 'lucide-react';
import type { TopologyData, TopologyNode } from '../types';
import { colorForClass, colorForFolder, colorForNode, extractNodeFolder } from '../lib/colorMap';

interface Props {
  topology: TopologyData;
  labelThreshold: number;
  linkDistance: number;
  repulsion: number;
  selectedNode?: TopologyNode | null;
  onSelectNode: (node: TopologyNode | null) => void;
  searchQuery?: string;
  projectName?: string;
  colorMode?: 'class' | 'folder';
  onToggleColorMode?: () => void;
}

type GraphNode = TopologyNode & NodeObject;
type GraphLink = LinkObject<GraphNode> & {
  source: string | GraphNode;
  target: string | GraphNode;
  relation?: string;
};

function cleanNodeLabel(raw: string): string {
  // Strip leading emoji/markdown icons or trailing brackets
  let label = raw.replace(/^[\s\u{1F300}-\u{1F9FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}\u{1FA70}-\u{1FAFF}]+/gu, '').trim();
  label = label.replace(/^\[+|\]+$/g, '').trim();
  return label || raw;
}

function truncateLabel(text: string, maxChars: number = 20): string {
  if (text.length <= maxChars) return text;
  return text.slice(0, maxChars - 1) + '…';
}

export default function InstanceGalaxy3D({
  topology,
  labelThreshold,
  linkDistance,
  repulsion,
  selectedNode,
  onSelectNode,
  searchQuery = '',
  projectName = 'SecureAuth-Gateway',
  colorMode = 'class',
  onToggleColorMode,
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<ForceGraph<GraphNode, GraphLink> | null>(null);

  const [hoveredNode, setHoveredNode] = useState<string | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(selectedNode?.id ?? null);
  const [forceLabels, setForceLabels] = useState(false);

  const labelThresholdRef = useRef(labelThreshold);
  const onSelectNodeRef = useRef(onSelectNode);
  const searchQueryRef = useRef(searchQuery);
  const projectNameRef = useRef(projectName);
  const forceLabelsRef = useRef(forceLabels);
  const hoveredNodeRef = useRef(hoveredNode);
  const selectedNodeIdRef = useRef(selectedNodeId);
  const colorModeRef = useRef(colorMode);

  useEffect(() => {
    const id = selectedNode ? selectedNode.id : null;
    setSelectedNodeId(id);
    selectedNodeIdRef.current = id;
  }, [selectedNode]);

  useEffect(() => {
    colorModeRef.current = colorMode;
  }, [colorMode]);

  useEffect(() => {
    onSelectNodeRef.current = onSelectNode;
  }, [onSelectNode]);

  useEffect(() => {
    labelThresholdRef.current = labelThreshold;
  }, [labelThreshold]);

  useEffect(() => {
    searchQueryRef.current = searchQuery;
  }, [searchQuery]);

  useEffect(() => {
    projectNameRef.current = projectName;
  }, [projectName]);

  useEffect(() => {
    forceLabelsRef.current = forceLabels;
  }, [forceLabels]);

  useEffect(() => {
    hoveredNodeRef.current = hoveredNode;
  }, [hoveredNode]);

  useEffect(() => {
    selectedNodeIdRef.current = selectedNodeId;
  }, [selectedNodeId]);

  /* Smart Core Component Centering & Focus */
  const fitToCore = useCallback((animateMs = 600) => {
    const graph = graphRef.current;
    if (!graph) return;

    const data = graph.graphData();
    const allNodes = data.nodes || [];
    if (allNodes.length === 0) return;

    // Prioritize connected core nodes (Degree >= 1)
    const connectedNodes = allNodes.filter(
      (n) => (n.degree ?? 0) > 0 && typeof n.x === 'number' && typeof n.y === 'number'
    );
    const targetNodes =
      connectedNodes.length > 0
        ? connectedNodes
        : allNodes.filter((n) => typeof n.x === 'number' && typeof n.y === 'number');

    if (targetNodes.length === 0) {
      graph.zoomToFit(animateMs, 50);
      return;
    }

    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    let sumX = 0;
    let sumY = 0;

    for (const n of targetNodes) {
      const nx = n.x ?? 0;
      const ny = n.y ?? 0;
      minX = Math.min(minX, nx);
      maxX = Math.max(maxX, nx);
      minY = Math.min(minY, ny);
      maxY = Math.max(maxY, ny);
      sumX += nx;
      sumY += ny;
    }

    const cx = sumX / targetNodes.length;
    const cy = sumY / targetNodes.length;

    const coreW = Math.max(160, maxX - minX + 180);
    const coreH = Math.max(160, maxY - minY + 180);

    const containerW = graph.width() || 800;
    const containerH = graph.height() || 600;

    const scaleX = containerW / coreW;
    const scaleY = containerH / coreH;
    const rawScale = Math.min(scaleX, scaleY);

    // Clamp zoom strictly between 0.85x and 1.25x for optimal reading aesthetics
    const targetZoom = Math.max(0.85, Math.min(1.25, rawScale * 0.88));

    graph.centerAt(cx, cy, animateMs);
    graph.zoom(targetZoom, animateMs);
  }, []);

  /* Initialize 2D Canvas Force Graph */
  useEffect(() => {
    if (!containerRef.current) return;
    const container = containerRef.current;

    const rect = container.getBoundingClientRect();
    const initWidth = rect.width > 50 ? rect.width : Math.max(300, window.innerWidth - 320);
    const initHeight = rect.height > 50 ? rect.height : Math.max(300, window.innerHeight - 60);

    const graph = new ForceGraph<GraphNode, GraphLink>(container)
      .width(initWidth)
      .height(initHeight)
      .backgroundColor('rgba(0,0,0,0)')
      .nodeId('id')
      .nodeCanvasObject((node: GraphNode, ctx: CanvasRenderingContext2D, globalScale: number) => {
        const x = node.x ?? 0;
        const y = node.y ?? 0;
        const color = colorModeRef.current === 'folder'
          ? (node._folderColor || '#3B7A8C')
          : (node._classColor || '#94A3B8');
        const degree = node.degree ?? 1;
        const isHovered = hoveredNodeRef.current === node.id;
        const isSelected = selectedNodeIdRef.current === node.id;
        const isRoot = node._isRoot ?? (degree >= 3);
        const baseRadius = node._baseRadius ?? 7;

        // 1. Selection / Hover Outer Glow Aura
        if (isSelected || isHovered) {
          ctx.beginPath();
          ctx.arc(x, y, baseRadius + 4.5, 0, 2 * Math.PI, false);
          ctx.fillStyle = isSelected ? `${color}35` : 'rgba(255,255,255,0.12)';
          ctx.fill();
          ctx.lineWidth = 1.5;
          ctx.strokeStyle = isSelected ? color : '#FFFFFF';
          ctx.stroke();
        }

        // 2. Hub/Root Core indicator ring
        if (isRoot) {
          ctx.beginPath();
          ctx.arc(x, y, baseRadius + 2.5, 0, 2 * Math.PI, false);
          ctx.lineWidth = 1;
          ctx.strokeStyle = `${color}95`;
          ctx.stroke();
        }

        // 3. Crisp Solid 2D Flat Circle
        ctx.beginPath();
        ctx.arc(x, y, baseRadius, 0, 2 * Math.PI, false);
        ctx.fillStyle = color;
        ctx.fill();

        // 1px hairline border for high contrast
        ctx.lineWidth = 1.2;
        ctx.strokeStyle = isHovered || isSelected ? '#FFFFFF' : 'rgba(255, 255, 255, 0.45)';
        ctx.stroke();

        // Dynamic Level of Detail (LOD) - Skip low-degree labels when zoomed far out
        if (globalScale < 0.35 && !isHovered && !isSelected && !isRoot) {
          return;
        }

        // 4. Centered Symmetrical Label Badge (Below Circle in World Coordinates)
        const showLabel =
          forceLabelsRef.current ||
          isHovered ||
          isSelected ||
          isRoot ||
          labelThresholdRef.current === 0 ||
          (degree >= labelThresholdRef.current && labelThresholdRef.current > 0) ||
          globalScale >= 1.1;

        if (showLabel) {
          const displayLabel = isHovered || isSelected
            ? (node._cleanLabel || node.label || node.id)
            : (node._truncatedLabel || node._cleanLabel || node.label || node.id);

          const fontSize = isRoot ? 11 : 9.5;
          ctx.font = `${isRoot ? '600' : '500'} ${fontSize}px "Plus Jakarta Sans", Inter, -apple-system, sans-serif`;

          const textMetrics = ctx.measureText(displayLabel);
          const textWidth = textMetrics.width;

          const padX = 5;
          const padY = 2.5;
          const dotSize = 1.8;
          const dotGap = 3.5;

          const totalBadgeWidth = textWidth + padX * 2 + dotSize * 2 + dotGap;
          const badgeHeight = fontSize + padY * 2;

          // Symmetrically centered directly below the circle
          const badgeX = x - totalBadgeWidth / 2;
          const badgeY = y + baseRadius + 4;

          // Rounded background badge (Obsidian surface)
          ctx.beginPath();
          if (typeof ctx.roundRect === 'function') {
            ctx.roundRect(badgeX, badgeY, totalBadgeWidth, badgeHeight, 3.5);
          } else {
            ctx.rect(badgeX, badgeY, totalBadgeWidth, badgeHeight);
          }
          ctx.fillStyle = isSelected
            ? 'rgba(18, 22, 36, 0.98)'
            : isHovered
            ? 'rgba(24, 28, 44, 0.96)'
            : 'rgba(9, 11, 17, 0.92)';
          ctx.fill();

          // 1px Crisp Border
          ctx.lineWidth = 1;
          ctx.strokeStyle = isSelected
            ? color
            : isHovered
            ? 'rgba(255, 255, 255, 0.65)'
            : 'rgba(255, 255, 255, 0.12)';
          ctx.stroke();

          // Left indicator dot with node color
          ctx.beginPath();
          const dotX = badgeX + padX + dotSize;
          const dotY = badgeY + badgeHeight / 2;
          ctx.arc(dotX, dotY, dotSize, 0, 2 * Math.PI);
          ctx.fillStyle = color;
          ctx.fill();

          // Text content
          ctx.textAlign = 'left';
          ctx.textBaseline = 'middle';
          ctx.fillStyle = isHovered || isSelected ? '#FFFFFF' : '#CBD5E1';
          ctx.fillText(displayLabel, dotX + dotSize + dotGap, dotY);
        }
      })
      .nodePointerAreaPaint((node: GraphNode, color: string, ctx: CanvasRenderingContext2D) => {
        const x = node.x ?? 0;
        const y = node.y ?? 0;
        const degree = node.degree ?? 1;
        const baseRadius = Math.max(5.5, Math.min(16, Math.sqrt(degree + 1) * 3.2));
        ctx.fillStyle = color;
        ctx.beginPath();
        // Include circle and bottom badge in hit area
        ctx.arc(x, y, baseRadius + 14, 0, 2 * Math.PI, false);
        ctx.fill();
      })
      .nodeLabel((rawNode: GraphNode) => {
        const d = rawNode;
        const degree = d.degree ?? 0;
        const className = d.className || (d as unknown as Record<string, string>).class || 'Entity';
        const label = cleanNodeLabel(d.label || d.id);
        const color = colorForNode(d, colorModeRef.current);
        const folder = extractNodeFolder(d);
        const pName = d.projectName || projectNameRef.current || 'SecureAuth-Gateway';

        return `<div style="background: rgba(9, 10, 15, 0.96); padding: 8px 12px; border-radius: 8px; border: 1px solid ${color}60; font-family: 'Plus Jakarta Sans', Inter, sans-serif; color: #FFFFFF; box-shadow: 0 8px 24px rgba(0,0,0,0.8); min-width: 180px;">
          <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; gap: 8px;">
            <span style="font-size: 9px; font-weight: 600; color: #94A3B8; background: #1E2230; padding: 1px 5px; border-radius: 4px; font-family: monospace;">📁 ${folder}</span>
            <span style="font-size: 9px; font-weight: 700; color: ${color}; text-transform: uppercase;">[${className}]</span>
          </div>
          <div style="font-size: 12px; font-weight: 600; color: #FFFFFF; letter-spacing: -0.2px;">${label}</div>
          <div style="display: flex; align-items: center; justify-content: space-between; margin-top: 6px; padding-top: 4px; border-top: 1px solid #1E2230; font-size: 9px; font-family: monospace; color: #94A3B8;">
            <span>Degree: <b style="color: #FFFFFF;">${degree}</b></span>
            <span>ID: ${d.id}</span>
          </div>
        </div>`;
      })
      .linkColor((link: GraphLink) => {
        const srcId = typeof link.source === 'object' ? link.source.id : link.source;
        const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
        const activeId = hoveredNodeRef.current || selectedNodeIdRef.current;

        if (activeId) {
          if (srcId === activeId || tgtId === activeId) {
            return '#C25E3E';
          }
          return 'rgba(30, 35, 50, 0.35)';
        }
        return 'rgba(60, 68, 90, 0.65)';
      })
      .linkWidth((link: GraphLink) => {
        const srcId = typeof link.source === 'object' ? link.source.id : link.source;
        const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
        const activeId = hoveredNodeRef.current || selectedNodeIdRef.current;

        if (activeId && (srcId === activeId || tgtId === activeId)) {
          return 1.8;
        }
        return 0.8;
      })
      .linkDirectionalArrowLength(3.5)
      .linkDirectionalArrowRelPos(0.96)
      .linkDirectionalArrowColor((link: GraphLink) => {
        const srcId = typeof link.source === 'object' ? link.source.id : link.source;
        const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
        const activeId = hoveredNodeRef.current || selectedNodeIdRef.current;

        if (activeId && (srcId === activeId || tgtId === activeId)) {
          return '#C25E3E';
        }
        return 'rgba(80, 90, 115, 0.7)';
      })
      .linkDirectionalParticles(1)
      .linkDirectionalParticleSpeed(0.005)
      .linkDirectionalParticleWidth(1.4)
      .linkDirectionalParticleColor(() => '#C25E3E')
      .d3AlphaDecay(0.04)
      .d3VelocityDecay(0.42);

    // 1. Center Anchor Force: Strictly lock center of mass to (0, 0)
    graph.d3Force('center', forceCenter(0, 0));

    // 2. Inward Gravity: Constant centripetal pull preventing drift to infinity
    graph.d3Force('x', forceX(0).strength(0.045));
    graph.d3Force('y', forceY(0).strength(0.045));

    // 3. Radial Orbit Force: Keep isolated nodes in a neat outer galaxy ring (280~350px)
    const radialForce = forceRadial<GraphNode>((node: GraphNode) => {
      const deg = node.degree ?? 0;
      return deg > 0 ? 0 : 300;
    }, 0, 0).strength((node: GraphNode) => {
      const deg = node.degree ?? 0;
      return deg > 0 ? 0.03 : 0.16;
    });
    graph.d3Force('radial', radialForce);

    // 4. Collision Force: Prevent overlapping
    const collide = forceCollide<GraphNode>((node: GraphNode) => {
      const degree = node.degree ?? 1;
      const baseRadius = Math.max(5.5, Math.min(16, Math.sqrt(degree + 1) * 3.2));
      return baseRadius + 38;
    }).strength(0.9);

    graph.d3Force('collide', collide);

    graph.onNodeHover((node: GraphNode | null) => {
      const id = node ? node.id : null;
      setHoveredNode(id);
    });

    graph.onNodeClick((node: GraphNode) => {
      setSelectedNodeId(node.id);
      onSelectNodeRef.current(node);
      if (typeof node.x === 'number' && typeof node.y === 'number') {
        graph.centerAt(node.x, node.y, 600);
      }
    });

    graph.onBackgroundClick(() => {
      setSelectedNodeId(null);
      onSelectNodeRef.current(null);
    });

    graphRef.current = graph;
    (window as unknown as Record<string, unknown>).__ONTO_SELECT_NODE__ = (id: string) => {
      const data = graph.graphData();
      const n = (data.nodes || []).find((x) => x.id === id || (x.label && x.label.includes(id)) || (x.id && x.id.includes(id)));
      if (n) {
        setSelectedNodeId(n.id);
        onSelectNodeRef.current(n);
      }
    };
    (window as unknown as Record<string, unknown>).__ONTO_GET_NODES__ = () => {
      return graph.graphData().nodes || [];
    };

    const handleResize = () => {
      if (!containerRef.current || !graphRef.current) return;
      const r = containerRef.current.getBoundingClientRect();
      if (r.width > 20 && r.height > 20) {
        graphRef.current.width(r.width).height(r.height);
      }
    };

    const ro = new ResizeObserver(handleResize);
    ro.observe(container);
    window.addEventListener('resize', handleResize);

    return () => {
      ro.disconnect();
      window.removeEventListener('resize', handleResize);
      graph._destructor();
      graphRef.current = null;
    };
  }, []);

  /* Update graph data when topology changes */
  useEffect(() => {
    const graph = graphRef.current;
    if (!graph) return;

    const safeNodes = (topology.nodes || []).map((n) => {
      const id = String(n.id);
      const label = String(n.label || n.id);
      const className = String(n.className || (n as unknown as Record<string, string>).class || 'Unknown');
      const projectName = String(n.projectName || projectNameRef.current || 'SecureAuth-Gateway');
      const degree = typeof n.degree === 'number' ? n.degree : 1;
      const isRoot = degree >= 3 || /Project|Spec|Plan/i.test(className);
      const cleanLabel = cleanNodeLabel(label);
      const folder = n.folder || extractNodeFolder(n);
      const classColor = colorForClass(className);
      const folderColor = colorForFolder(folder);
      const baseRadius = Math.max(5.5, Math.min(16, Math.sqrt(degree + 1) * 3.2));

      return {
        ...n,
        id,
        label,
        className,
        projectName,
        degree,
        folder,
        _cleanLabel: cleanLabel,
        _truncatedLabel: truncateLabel(cleanLabel, isRoot ? 24 : 15),
        _classColor: classColor,
        _folderColor: folderColor,
        _baseRadius: baseRadius,
        _isRoot: isRoot,
      };
    });

    const safeNodeIdSet = new Set(safeNodes.map((n) => n.id));

    const safeLinks = (topology.links || [])
      .map((l) => {
        const s = typeof l.source === 'object' && l.source !== null ? String((l.source as Record<string, unknown>).id) : String(l.source);
        const t = typeof l.target === 'object' && l.target !== null ? String((l.target as Record<string, unknown>).id) : String(l.target);
        return {
          source: s,
          target: t,
          relation: String(l.relation || 'RELATED_TO'),
        };
      })
      .filter((l) => safeNodeIdSet.has(l.source) && safeNodeIdSet.has(l.target));

    graph.graphData({ nodes: safeNodes, links: safeLinks });
    graph.d3ReheatSimulation();

    if (safeNodes.length > 0) {
      setTimeout(() => {
        fitToCore(600);
      }, 250);
    }
  }, [topology, fitToCore]);

  /* Force parameter dynamic adjustments - Smooth with orbital gravity */
  useEffect(() => {
    const graph = graphRef.current;
    if (!graph) return;

    const linkForce = graph.d3Force('link');
    if (linkForce && typeof linkForce.distance === 'function') {
      linkForce.distance((link: any) => {
        const sDeg = (typeof link.source === 'object' ? link.source.degree : 1) || 1;
        const tDeg = (typeof link.target === 'object' ? link.target.degree : 1) || 1;
        const maxDeg = Math.max(sDeg, tDeg);
        return Math.max(linkDistance * 0.6, Math.min(linkDistance * 1.5, linkDistance * 0.5 + Math.sqrt(maxDeg) * 24));
      });
    }

    const chargeForce = graph.d3Force('charge');
    if (chargeForce && typeof chargeForce.strength === 'function') {
      chargeForce.strength((node: any) => {
        const deg = (node && node.degree) || 1;
        return repulsion * (1 + Math.sqrt(deg) * 0.4);
      });
    }

    const collideForce = graph.d3Force('collide');
    if (collideForce && typeof collideForce.radius === 'function') {
      collideForce.radius((node: any) => {
        const deg = (node && node.degree) || 1;
        const baseRadius = Math.max(5.5, Math.min(16, Math.sqrt(deg + 1) * 3.2));
        return baseRadius + 38;
      });
    }

    const radialForce = graph.d3Force('radial');
    if (radialForce && typeof radialForce.radius === 'function') {
      // Dynamic orbital ring radius expands gently with repulsion
      const orbitR = Math.max(260, Math.min(460, 260 + Math.abs(repulsion) * 0.1));
      radialForce.radius((node: any) => {
        const deg = (node && node.degree) || 0;
        return deg > 0 ? 0 : orbitR;
      });
    }

    // Keep center anchored and gently reheat
    const centerForce = graph.d3Force('center');
    if (centerForce && typeof centerForce.x === 'function') {
      centerForce.x(0).y(0);
    }

    graph.d3ReheatSimulation();
  }, [linkDistance, repulsion]);

  /* HUD Button actions */
  const handleZoomIn = () => {
    const graph = graphRef.current;
    if (graph) graph.zoom(graph.zoom() * 1.3, 300);
  };

  const handleZoomOut = () => {
    const graph = graphRef.current;
    if (graph) graph.zoom(graph.zoom() / 1.3, 300);
  };

  const handleFitView = () => {
    fitToCore(500);
  };

  return (
    <div
      className="relative h-full w-full overflow-hidden"
      style={{
        backgroundColor: '#090A0F',
        backgroundImage: 'radial-gradient(#1A1D2C 1px, transparent 1px)',
        backgroundSize: '24px 24px',
      }}
    >
      {/* 2D Canvas Floating HUD */}
      <div className="absolute right-5 top-5 z-20 flex items-center gap-1 rounded-lg border border-[#232736] bg-[#0E1017]/90 p-1 shadow-2xl backdrop-blur-md">
        <button
          onClick={handleFitView}
          title="Fit Core View"
          className="flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-[#94A3B8] transition-all hover:bg-[#1E2335] hover:text-white"
        >
          <Focus className="h-3.5 w-3.5 text-[#C25E3E]" />
          <span>Fit View</span>
        </button>

        <div className="mx-1 h-3.5 w-px bg-[#232736]" />

        <button
          onClick={() => setForceLabels((v) => !v)}
          title="Toggle All Node Labels"
          className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-all ${
            forceLabels
              ? 'bg-[#C25E3E]/20 text-[#E07A5F] border border-[#C25E3E]/40 shadow-sm'
              : 'text-[#94A3B8] hover:bg-[#1E2335] hover:text-white'
          }`}
        >
          <Tag className="h-3.5 w-3.5" />
          <span>Labels</span>
        </button>

        <div className="mx-1 h-3.5 w-px bg-[#232736]" />

        <button
          onClick={handleZoomIn}
          title="Zoom In"
          className="rounded-md p-1.5 text-[#94A3B8] transition-all hover:bg-[#1E2335] hover:text-white"
        >
          <Plus className="h-3.5 w-3.5" />
        </button>

        <button
          onClick={handleZoomOut}
          title="Zoom Out"
          className="rounded-md p-1.5 text-[#94A3B8] transition-all hover:bg-[#1E2335] hover:text-white"
        >
          <Minus className="h-3.5 w-3.5" />
        </button>
      </div>

      <div ref={containerRef} className="h-full w-full cursor-grab active:cursor-grabbing" />
    </div>
  );
}



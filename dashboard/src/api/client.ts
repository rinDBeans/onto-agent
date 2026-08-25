import type { ProjectDef, SchemaData, TopologyData, TopologyNode } from '../types';

export interface TopologyVersion {
  revision_id: string;
  node_count: number;
  link_count: number;
  dataSource?: 'live_kuzu' | 'mock_demo' | string;
  generated_at?: string;
}

async function fetchJson<T>(url: string, timeoutMs = 4500): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
    return (await res.json()) as T;
  } finally {
    window.clearTimeout(timer);
  }
}

/* eslint-disable @typescript-eslint/no-explicit-any */
function normalizeTopology(raw: any): TopologyData {
  const nodes = (raw.nodes ?? []).map((n: any): TopologyNode => {
    const className = String(n.className ?? n.class ?? 'Unknown');
    const projectName = String(n.projectName ?? n.properties?.project_name ?? n.properties?.project ?? 'SecureAuth-Gateway');
    return {
      id: String(n.id),
      label: String(n.label ?? n.id),
      className,
      projectName,
      degree: typeof n.degree === 'number' ? n.degree : undefined,
      x: typeof n.x === 'number' ? n.x : undefined,
      y: typeof n.y === 'number' ? n.y : undefined,
      z: typeof n.z === 'number' ? n.z : undefined,
      properties: (n.properties ?? {}) as Record<string, unknown>,
    };
  });
  const links = (raw.links ?? []).map((l: any) => ({
    source: String(l.source),
    target: String(l.target),
    relation: String(l.relation ?? 'RELATED_TO'),
  }));
  const projects = (raw.projects ?? []).map((p: any): ProjectDef => ({
    id: String(p.id),
    name: String(p.name ?? p.title ?? 'Project'),
    title: String(p.title ?? p.name ?? 'Project'),
    path: p.path ? String(p.path) : undefined,
    description: String(p.description ?? ''),
    status: String(p.status ?? 'ACTIVE'),
  }));
  return {
    nodes,
    links,
    projects: projects.length > 0 ? projects : undefined,
    active_project: raw.active_project,
    dataSource: raw.dataSource,
    revision_id: raw.revision_id,
  };
}

export async function fetchSchema(): Promise<SchemaData> {
  const data = await fetchJson<SchemaData>('/api/schema');
  return data;
}

export async function fetchTopology(): Promise<TopologyData> {
  const raw = await fetchJson<unknown>('/api/topology');
  return normalizeTopology(raw);
}

export async function fetchTopologyVersion(): Promise<TopologyVersion> {
  return fetchJson<TopologyVersion>('/api/topology/version');
}

export async function fetchProjects(): Promise<{ active_project: ProjectDef; projects: ProjectDef[]; workspace_root: string }> {
  return fetchJson<{ active_project: ProjectDef; projects: ProjectDef[]; workspace_root: string }>('/api/projects');
}

export async function switchWorkspace(projectPath: string): Promise<any> {
  const res = await fetch('/api/projects/switch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ project_path: projectPath }),
  });
  return res.json();
}

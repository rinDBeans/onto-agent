export interface SchemaClassDef {
  className: string;
  layer: number;
  instanceCount: number;
  color?: string;
}

export interface SchemaLayerDef {
  layer: number;
  name: string;
  classes: string[];
}

export interface SchemaRelationDef {
  source: string;
  target: string;
  relation: string;
}

export interface ArchitectureFile {
  file_path: string;
  name: string;
  folder: string;
  line_count: number;
  ext: string;
  docstring: string;
  classes: string[];
  functions: string[];
  raw_imports: string[];
  in_degree?: number;
  out_degree?: number;
}

export interface ArchitectureModule {
  name: string;
  file_count: number;
  total_lines: number;
  files: ArchitectureFile[];
}

export interface ArchitectureDependency {
  source: string;
  target: string;
  relation: string;
}

export interface SchemaData {
  project_name?: string;
  root_path?: string;
  total_files?: number;
  total_dependencies?: number;
  modules?: ArchitectureModule[];
  files?: ArchitectureFile[];
  dependencies?: ArchitectureDependency[];
  layers: SchemaLayerDef[];
  classes: SchemaClassDef[];
  relations: SchemaRelationDef[];
  dataSource?: 'live_kuzu' | 'mock_demo' | string;
}

export interface ProjectDef {
  id: string;
  name: string;
  title: string;
  description?: string;
  status?: string;
  path?: string;
}

export interface TopologyNode {
  id: string;
  label: string;
  className: string;
  projectName?: string;
  folder?: string;
  degree?: number;
  x?: number;
  y?: number;
  z?: number;
  properties: Record<string, unknown>;
  // Pre-computed zero-allocation render fields
  _cleanLabel?: string;
  _truncatedLabel?: string;
  _classColor?: string;
  _folderColor?: string;
  _baseRadius?: number;
  _isRoot?: boolean;
}

export interface TopologyLink {
  source: string;
  target: string;
  relation: string;
}

export interface TopologyData {
  nodes: TopologyNode[];
  links: TopologyLink[];
  projects?: ProjectDef[];
  active_project?: string;
  dataSource?: 'live_kuzu' | 'mock_demo' | string;
  revision_id?: string;
}

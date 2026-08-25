import type { TopologyNode } from '../types';

/**
 * SPEC 6.2 strict node color mapping table.
 * Re-mapped to Anthropic / Claude Muted Swiss Morandi Palette.
 */
export const SPEC_62_COLOR_MAP: Record<string, string> = {
  Spec: '#D96B43',        // Muted Terracotta
  Feature: '#E07A5F',     // Warm Coral
  Plan: '#4E876A',        // Sage Green
  Task: '#3D785B',        // Forest Sage
  DataModel: '#3B7A8C',   // Slate Teal
  Contract: '#2C6575',    // Deep Teal
  TestCase: '#4B6B94',    // Steel Blue
  TestRun: '#5C7CA5',     // Light Steel Blue
  Bug: '#C24134',         // Muted Brick Red
  Steering: '#7E5A8A',    // Muted Plum
  Reflection: '#8F6B9B',  // Dusty Orchid
  Log: '#7E796F',         // Pebble Gray
  Message: '#969085',     // Warm Sand Gray
};

export const FALLBACK_COLOR = '#8C8983';

const DOMAIN_FALLBACKS: Array<[RegExp, string]> = [
  [/Log/i, SPEC_62_COLOR_MAP.Log],
  [/Project|Idea|UserStory|AcceptanceScenario|ClarifyQuestion/i, '#D97706'], // Warm Amber
  [/AnalysisReport|ArchiveReport/i, '#C25E3E'],                             // Terracotta
  [/GateCheck/i, '#B45309'],                                                // Dark Amber
  [/ComplianceViolation/i, '#C24134'],                                      // Brick
  [/TestSuite|JenkinsJob|JenkinsBuild/i, '#4B6B94'],                        // Steel Blue
  [/Checklist/i, '#4E876A'],                                                // Sage
  [/ADR/i, '#3B7A8C'],                                                      // Slate Teal
  [/Metric|Measurement|Dimension/i, '#607A8A'],                             // Slate Gray
];

export function colorForClass(className: string): string {
  if (SPEC_62_COLOR_MAP[className]) return SPEC_62_COLOR_MAP[className];
  for (const [re, color] of DOMAIN_FALLBACKS) {
    if (re.test(className)) return color;
  }
  return FALLBACK_COLOR;
}

/**
 * Directory / Folder Morandi Color Palette
 */
export const FOLDER_COLOR_MAP: Record<string, string> = {
  'src/core': '#3B7A8C',       // Ocean Slate Teal
  'src/ontology': '#4E876A',   // Sage Forest Green
  'src/storage': '#7E5A8A',    // Muted Plum Purple
  'src/engine': '#C25E3E',     // Terracotta Amber
  'src/api': '#4B6B94',        // Steel Blue
  'src/server': '#5C7CA5',     // Light Steel Blue
  'tests': '#D97706',          // Ochre Amber
  'docs/spec': '#E07A5F',      // Coral Rose
  'docs': '#D96B43',           // Terracotta
  'dashboard': '#3D785B',      // Forest Pine
  'root': '#8C8983',           // Sand Pebble Gray
};

const EXTRA_PALETTE = [
  '#3B7A8C', '#4E876A', '#7E5A8A', '#C25E3E', '#4B6B94',
  '#D97706', '#E07A5F', '#3D785B', '#607A8A', '#8F6B9B'
];

export function extractNodeFolder(node: Partial<TopologyNode>): string {
  if (node.folder) return node.folder;
  const props = node.properties || {};
  const fp =
    (typeof props.file_path === 'string' && props.file_path) ||
    (typeof props.schema_definition === 'string' && props.schema_definition.replace(/^File:/, '').split(':')[0]) ||
    (typeof props.steps === 'string' && props.steps.split('|')[0]) ||
    '';

  if (fp) {
    const clean = fp.replace(/\\/g, '/').replace(/^\.\//, '');
    const parts = clean.split('/');
    if (parts.length > 1) {
      if (parts[0] === 'src' && parts.length > 2) {
        return `src/${parts[1]}`;
      }
      return parts[0];
    }
    return 'root';
  }

  const cls = node.className || '';
  const nid = node.id || '';

  if (/spec|idea|userstory|adr/i.test(cls)) return 'docs/spec';
  if (/test|run|suite/i.test(cls) || nid.startsWith('test_')) return 'tests';
  if (/engine|scanner/i.test(cls) || nid.includes('Engine') || nid.includes('Scanner')) return 'src/engine';
  if (/storage|kuzu/i.test(cls) || nid.includes('Storage') || nid.includes('Kuzu')) return 'src/storage';
  if (/model|schema|ontology/i.test(cls)) return 'src/ontology';
  return 'src/core';
}

export function colorForFolder(folderName: string): string {
  const norm = folderName.replace(/\\/g, '/').toLowerCase();
  if (FOLDER_COLOR_MAP[folderName]) return FOLDER_COLOR_MAP[folderName];
  for (const [k, v] of Object.entries(FOLDER_COLOR_MAP)) {
    if (norm.includes(k.toLowerCase())) return v;
  }
  // Deterministic hash fallback
  let hash = 0;
  for (let i = 0; i < folderName.length; i++) {
    hash = (hash << 5) - hash + folderName.charCodeAt(i);
    hash |= 0;
  }
  return EXTRA_PALETTE[Math.abs(hash) % EXTRA_PALETTE.length];
}

export function colorForNode(node: TopologyNode, colorMode: 'class' | 'folder' = 'class'): string {
  if (colorMode === 'folder') {
    const f = extractNodeFolder(node);
    return colorForFolder(f);
  }
  return colorForClass(node.className);
}

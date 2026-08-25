import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import z from '@deepseek-ai/schemastery';
import { defineTool } from '@deepseek-ai/dsh-tools';

const execFileAsync = promisify(execFile);

export const name = 'onto-agent';
export const inject = ['tools'];

export const Config = z.object({
  pythonBin: z.string().default('python'),
  workspace: z.string().optional(),
  pythonPath: z.string().optional(),
});

async function runOntoCli(config, args, explicitWorkspace) {
  const workspace = explicitWorkspace || config.workspace || process.cwd();
  const cliArgs = ['-m', 'onto_agent.cli', ...args, '--path', workspace, '--json'];
  try {
    const { stdout } = await execFileAsync(config.pythonBin, cliArgs, {
      cwd: workspace,
      encoding: 'utf8',
      windowsHide: true,
      maxBuffer: 32 * 1024 * 1024,
      env: {
        ...process.env,
        ...(config.pythonPath ? { PYTHONPATH: config.pythonPath } : {}),
      },
    });
    return JSON.parse(stdout);
  } catch (err) {
    // Some OntoAgent CLI commands (e.g. compliance) intentionally exit
    // non-zero when violations are found, while still printing valid JSON.
    if (err?.stdout) {
      try {
        return JSON.parse(err.stdout);
      } catch {
        // fall through to the structured error below
      }
    }
    const detail = err?.stderr || err?.message || String(err);
    throw new Error(`OntoAgent CLI failed: ${detail}`);
  }
}

function textOutput(extra = '') {
  return {
    schema: { type: 'object', additionalProperties: true },
    render: (_args, value) => [{
      type: 'text',
      text: extra || JSON.stringify(value, null, 2),
    }],
  };
}

export function apply(ctx, config) {
  ctx.tools.register(defineTool({
    name: 'onto_get_blast_radius',
    description: 'Get the blast radius of a file or symbol in the workspace: direct callers, indirect affected modules, downstream dependencies, API contracts and required tests.',
    parameters: {
      file_path: {
        type: 'string',
        required: true,
        description: 'Target file path, class name, function name or module name.',
      },
      workspace: {
        type: 'string',
        description: 'Optional workspace directory. Defaults to the DSH working directory.',
      },
    },
    output: {
      schema: { type: 'object', additionalProperties: true },
      render: (_args, value) => [{
        type: 'text',
        text: [
          `Target: ${value?.target?.file_path || value?.target || 'unknown'}`,
          `Direct callers: ${(value?.direct_callers || []).length}`,
          ...(value?.direct_callers || []).map((x) => `  - ${x}`),
          `Indirect affected: ${(value?.indirect_affected || []).length}`,
          ...(value?.indirect_affected || []).map((x) => `  - ${x}`),
          `Dependencies: ${(value?.downstream_dependencies || []).length}`,
          ...(value?.downstream_dependencies || []).map((x) => `  - ${x}`),
          `API contracts: ${(value?.api_contracts || []).length}`,
          ...(value?.api_contracts || []).map((x) => `  - ${x.endpoint} (${x.protocol})`),
          `Tests: ${(value?.tests || []).length}`,
          ...(value?.tests || []).map((x) => `  - ${x.file_path}`),
        ].join('\n'),
      }],
    },
    async execute(args) {
      return runOntoCli(config, ['blast-radius', '--target', args.file_path], args.workspace);
    },
    presentCall: (args) => ({
      card: 'generic',
      title: 'OntoAgent blast radius',
      kind: 'other',
      rawInput: args,
    }),
    timeoutMs: 120000,
  }));

  ctx.tools.register(defineTool({
    name: 'onto_check_architecture_compliance',
    description: 'Check the current workspace for circular imports, cross-layer violations and untested core classes.',
    parameters: {
      strict: {
        type: 'boolean',
        description: 'Strict mode: treat untested core classes as violations. Defaults to true.',
      },
      workspace: {
        type: 'string',
        description: 'Optional workspace directory. Defaults to the DSH working directory.',
      },
    },
    output: {
      schema: { type: 'object', additionalProperties: true },
      render: (_args, value) => [{
        type: 'text',
        text: [
          `Compliant: ${value?.compliant}`,
          `Files scanned: ${value?.summary?.files_scanned}`,
          `Import links: ${value?.summary?.import_links}`,
          `Circular imports: ${value?.summary?.circular_imports}`,
          `Cross-layer violations: ${value?.summary?.cross_layer_violations}`,
          `Untested core classes: ${value?.summary?.untested_core_classes}`,
          ...(value?.violations || []).map((v) => `- [${v.severity}] ${v.message}`),
        ].join('\n'),
      }],
    },
    async execute(args) {
      const strictArgs = args.strict === false ? ['--no-strict'] : [];
      return runOntoCli(config, ['compliance', ...strictArgs], args.workspace);
    },
    presentCall: (args) => ({
      card: 'generic',
      title: 'OntoAgent architecture compliance',
      kind: 'other',
      rawInput: args,
    }),
    timeoutMs: 120000,
  }));

  ctx.tools.register(defineTool({
    name: 'onto_get_smart_context',
    description: 'Extract a high-signal graph context for a symbol before editing: definition, imports, callers, API contracts, tests and related docs.',
    parameters: {
      query_or_symbol: {
        type: 'string',
        required: true,
        description: 'Class name, function name, module name or file path.',
      },
      workspace: {
        type: 'string',
        description: 'Optional workspace directory. Defaults to the DSH working directory.',
      },
    },
    output: {
      schema: { type: 'object', additionalProperties: true },
      render: (_args, value) => [{
        type: 'text',
        text: value?.markdown || JSON.stringify(value, null, 2),
      }],
    },
    async execute(args) {
      return runOntoCli(config, ['context', '--query', args.query_or_symbol], args.workspace);
    },
    presentCall: (args) => ({
      card: 'generic',
      title: 'OntoAgent smart context',
      kind: 'other',
      rawInput: args,
    }),
    timeoutMs: 120000,
  }));
}

import type { SchemaData, SchemaRelationDef, SchemaLayerDef, TopologyData, TopologyLink, TopologyNode } from '../types';

/* Deterministic PRNG so the mock fallback is stable across reloads */
function mulberry32(seed: number): () => number {
  return function () {
    let t = (seed += 0x6d2b79f5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function uuid(rand: () => number): string {
  const hx = () => Math.floor(rand() * 16).toString(16);
  return (
    `${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}-${hx()}${hx()}${hx()}${hx()}-4${hx()}${hx()}${hx()}-a${hx()}${hx()}${hx()}-` +
    `${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}${hx()}`
  );
}

const CLASS_PREFIX: Record<string, string> = {
  Project: 'project', Idea: 'idea', Feature: 'feature', Spec: 'spec', UserStory: 'story',
  AcceptanceScenario: 'scenario', ClarifyQuestion: 'clarify', AnalysisReport: 'analysis',
  ArchiveReport: 'archive', Plan: 'plan', Task: 'task', DataModel: 'datamodel', ADR: 'adr',
  Contract: 'contract', Checklist: 'checklist', ChecklistItem: 'checkitem', TestSuite: 'suite',
  TestCase: 'testcase', TestRun: 'testrun', Bug: 'bug', GateCheck: 'gatecheck',
  ComplianceViolation: 'violation', JenkinsJob: 'job', JenkinsBuild: 'build',
  JenkinsBuildLog: 'buildlog', ServiceLog: 'servicelog', ExecutionLog: 'execlog',
  Measurement: 'measurement', Metric: 'metric', Dimension: 'dimension',
  Steering: 'steering', Reflection: 'reflection',
};

export const LAYER_NAMES: string[] = [
  'Project / Idea / Feature',
  'Spec / Reports / GateCheck',
  'Plan / Contract / ADR / DataModel',
  'Task / Checklist / Bug / TestCase',
  'TestRun / JenkinsBuild / Logs / Metrics',
];

export const SCHEMA_LAYERS: SchemaLayerDef[] = [
  { layer: 1, name: LAYER_NAMES[0], classes: ['Project', 'Idea', 'Feature'] },
  { layer: 2, name: LAYER_NAMES[1], classes: ['Spec', 'AnalysisReport', 'ArchiveReport', 'UserStory', 'AcceptanceScenario', 'ClarifyQuestion', 'GateCheck', 'ComplianceViolation'] },
  { layer: 3, name: LAYER_NAMES[2], classes: ['Plan', 'Contract', 'ADR', 'DataModel'] },
  { layer: 4, name: LAYER_NAMES[3], classes: ['Task', 'Checklist', 'ChecklistItem', 'Bug', 'TestCase', 'TestSuite', 'Steering', 'Reflection'] },
  { layer: 5, name: LAYER_NAMES[4], classes: ['TestRun', 'JenkinsJob', 'JenkinsBuild', 'JenkinsBuildLog', 'ServiceLog', 'ExecutionLog', 'Measurement', 'Metric', 'Dimension'] },
];

export const SCHEMA_RELATIONS: SchemaRelationDef[] = [
  { source: 'Project', target: 'Idea', relation: 'HAS_IDEA' },
  { source: 'Project', target: 'Feature', relation: 'HAS_FEATURE' },
  { source: 'Feature', target: 'Spec', relation: 'FORMALIZED_BY' },
  { source: 'Spec', target: 'Plan', relation: 'DECOMPOSES_TO' },
  { source: 'Plan', target: 'Task', relation: 'BREAKS_DOWN_INTO' },
  { source: 'Plan', target: 'DataModel', relation: 'DEFINES_SCHEMA' },
  { source: 'Plan', target: 'ADR', relation: 'RECORDS_DECISION' },
  { source: 'Plan', target: 'Contract', relation: 'ESTABLISHES_CONTRACT' },
  { source: 'Spec', target: 'UserStory', relation: 'DEFINES_STORY' },
  { source: 'UserStory', target: 'AcceptanceScenario', relation: 'CONTAINS_SCENARIO' },
  { source: 'Task', target: 'Bug', relation: 'PRODUCES_BUG' },
  { source: 'Bug', target: 'TestCase', relation: 'REPRODUCED_BY' },
  { source: 'Task', target: 'TestCase', relation: 'VALIDATED_BY' },
  { source: 'TestCase', target: 'TestRun', relation: 'EXECUTED_IN' },
  { source: 'GateCheck', target: 'ComplianceViolation', relation: 'DETECTS_VIOLATION' },
  { source: 'ComplianceViolation', target: 'Steering', relation: 'MITIGATED_BY' },
  { source: 'Task', target: 'Steering', relation: 'GOVERNED_BY' },
  { source: 'Task', target: 'Reflection', relation: 'CRITIQUED_BY' },
  { source: 'Spec', target: 'AnalysisReport', relation: 'HAS_REPORT' },
  { source: 'Feature', target: 'AnalysisReport', relation: 'HAS_REPORT' },
  { source: 'TestSuite', target: 'TestCase', relation: 'CONTAINS_CASE' },
  { source: 'JenkinsJob', target: 'JenkinsBuild', relation: 'TRIGGERS_BUILD' },
  { source: 'JenkinsBuild', target: 'JenkinsBuildLog', relation: 'PRODUCES_LOG' },
  { source: 'Task', target: 'ExecutionLog', relation: 'EMITS_LOG' },
  { source: 'TestRun', target: 'ServiceLog', relation: 'EMITS_LOG' },
  { source: 'Measurement', target: 'Metric', relation: 'MEASURES_METRIC' },
  { source: 'Metric', target: 'Dimension', relation: 'HAS_DIMENSION' },
  { source: 'Checklist', target: 'ChecklistItem', relation: 'CONTAINS_ITEM' },
  { source: 'Task', target: 'Checklist', relation: 'USES_CHECKLIST' },
  { source: 'Bug', target: 'Reflection', relation: 'CRITIQUED_BY' },
];

export function getMockSchema(instanceCounts?: Record<string, number>): SchemaData {
  const counts = instanceCounts ?? {};
  return {
    layers: SCHEMA_LAYERS,
    classes: SCHEMA_LAYERS.flatMap((layer) =>
      layer.classes.map((className) => ({
        className,
        layer: layer.layer,
        instanceCount: counts[className] ?? 0,
      }))
    ),
    relations: SCHEMA_RELATIONS,
  };
}

/* Mock instance topology generator (~1.3k nodes, deterministic) */
export function generateMockTopology(): TopologyData {
  const rand = mulberry32(20260824);
  const nodes: TopologyNode[] = [];
  const links: TopologyLink[] = [];
  const counts: Record<string, number> = {};

  const addNode = (className: string, label: string, props: Record<string, unknown> = {}): TopologyNode => {
    counts[className] = (counts[className] ?? 0) + 1;
    const prefix = CLASS_PREFIX[className] ?? className.toLowerCase();
    const node: TopologyNode = {
      id: `${prefix}_${uuid(rand)}`,
      label,
      className,
      properties: { ...props, name: label },
    };
    nodes.push(node);
    return node;
  };

  const link = (source: string, target: string, relation: string): void => {
    links.push({ source, target, relation });
  };

  const pick = <T,>(arr: T[]): T => arr[Math.floor(rand() * arr.length)];

  const projects = Array.from({ length: 6 }, (_, i) =>
    addNode('Project', `Project ${String.fromCharCode(65 + i)}`, { repo_url: `https://git.example.com/project-${i}` })
  );

  const specs: TopologyNode[] = [];
  const plans: TopologyNode[] = [];
  const tasks: TopologyNode[] = [];
  const testSuites: TopologyNode[] = [];
  const testCases: TopologyNode[] = [];
  const steerings: TopologyNode[] = [];
  const reflections: TopologyNode[] = [];

  for (const project of projects) {
    for (let i = 0; i < 3; i++) {
      const idea = addNode('Idea', `Idea: ${project.label} #${i + 1}`, {
        raw_content: `Raw idea ${i + 1} for ${project.label}`,
        source: pick(['brainstorm', 'user-interview', 'support-ticket']),
      });
      link(project.id, idea.id, 'HAS_IDEA');
    }

    for (let i = 0; i < 4; i++) {
      const feature = addNode('Feature', `Feature ${project.label}-F${i + 1}`, {
        priority: pick(['P0', 'P1', 'P2', 'P3']),
        status: pick(['draft', 'approved', 'implementing']),
      });
      link(project.id, feature.id, 'HAS_FEATURE');

      const specCount = 1;
      for (let s = 0; s < specCount; s++) {
        const spec = addNode('Spec', `Spec ${project.label}-S${i + 1}.${s + 1}`, {
          version: `1.${s}.0`,
          status: 'approved',
        });
        specs.push(spec);
        link(feature.id, spec.id, 'FORMALIZED_BY');
        link(spec.id, feature.id, 'FORMALIZED_BY');

        const report = addNode('AnalysisReport', `Analysis ${spec.label}`, {
          risk_level: pick(['LOW', 'MEDIUM', 'HIGH']),
        });
        link(spec.id, report.id, 'HAS_REPORT');

        const storyCount = 2 + Math.floor(rand() * 2);
        for (let u = 0; u < storyCount; u++) {
          const story = addNode('UserStory', `Story ${spec.label}-U${u + 1}`, {
            as_a: 'developer',
            i_want: `capability ${u + 1}`,
            so_that: `business value ${u + 1}`,
          });
          link(spec.id, story.id, 'DEFINES_STORY');

          const scenarioCount = 2 + Math.floor(rand() * 2);
          for (let a = 0; a < scenarioCount; a++) {
            const scenario = addNode('AcceptanceScenario', `Scenario ${story.label}-A${a + 1}`, {
              given: `precondition ${a + 1}`,
              when: `action ${a + 1}`,
              then: `expected ${a + 1}`,
            });
            link(story.id, scenario.id, 'CONTAINS_SCENARIO');
          }
        }

        const planCount = 1;
        for (let p = 0; p < planCount; p++) {
          const plan = addNode('Plan', `Plan ${spec.label}-P${p + 1}`, {
            execution_strategy: pick(['vertical-slice', 'horizontal-layer', 'feature-flag']),
            status: 'active',
          });
          plans.push(plan);
          link(spec.id, plan.id, 'DECOMPOSES_TO');

          for (let c = 0; c < 1 + Math.floor(rand() * 2); c++) {
            const contract = addNode('Contract', `Contract ${plan.label}-C${c + 1}`, {
              protocol: pick(['REST', 'GraphQL', 'gRPC']),
              endpoint: `/api/v1/contract-${c}`,
            });
            link(plan.id, contract.id, 'ESTABLISHES_CONTRACT');
          }

          const dm = addNode('DataModel', `DataModel ${plan.label}`, {
            entity_name: `Entity_${plan.label.replace(/\W/g, '')}`,
          });
          link(plan.id, dm.id, 'DEFINES_SCHEMA');

          const adr = addNode('ADR', `ADR ${plan.label}`, {
            decision: pick(['embedded-kuzu', 'event-driven', 'modular-monolith']),
            status: 'accepted',
          });
          link(plan.id, adr.id, 'RECORDS_DECISION');

          const checklist = addNode('Checklist', `Checklist ${plan.label}`, { category: 'delivery' });
          link(plan.id, checklist.id, 'USES_CHECKLIST');
          for (let ci = 0; ci < 4; ci++) {
            const item = addNode('ChecklistItem', `CheckItem ${checklist.label}-${ci + 1}`, {
              checked: rand() > 0.4,
            });
            link(checklist.id, item.id, 'CONTAINS_ITEM');
          }

          const suite = addNode('TestSuite', `Suite ${plan.label}`, { scope: 'integration' });
          testSuites.push(suite);
          link(plan.id, suite.id, 'VALIDATES_PLAN');

          const taskCount = 3 + Math.floor(rand() * 4);
          for (let t = 0; t < taskCount; t++) {
            const task = addNode('Task', `Task ${plan.label}-T${t + 1}`, {
              action_type: pick(['implement', 'refactor', 'test', 'fix']),
              status: pick(['todo', 'doing', 'review', 'success']),
            });
            tasks.push(task);
            link(plan.id, task.id, 'BREAKS_DOWN_INTO');

            const steering = addNode('Steering', `Steering for ${task.label}`, {
              guideline: pick(['TDD required', 'no hard-coded secrets', 'keep contracts explicit']),
              level: pick(['MANDATORY_HARD', 'ADVISORY_SOFT']),
              active: true,
            });
            steerings.push(steering);
            link(task.id, steering.id, 'GOVERNED_BY');

            const exeLog = addNode('ExecutionLog', `Execution ${task.label}`, {
              step_name: `execute-${t + 1}`,
              agent_action: 'apply_patch',
            });
            link(task.id, exeLog.id, 'EMITS_LOG');

            if (rand() > 0.55) {
              const bug = addNode('Bug', `Bug ${task.label}-B1`, {
                severity: pick(['BLOCKER', 'CRITICAL', 'MAJOR', 'MINOR']),
                status: pick(['open', 'fixing', 'resolved']),
              });
              link(task.id, bug.id, 'PRODUCES_BUG');
              const reflection = addNode('Reflection', `Reflection on ${bug.label}`, {
                trigger_event: bug.label,
                root_cause: 'missing contract validation',
                lesson_learned: 'validate external contracts before implementation',
              });
              reflections.push(reflection);
              link(bug.id, reflection.id, 'CRITIQUED_BY');
            }

            const caseCount = 1 + Math.floor(rand() * 2);
            for (let c = 0; c < caseCount; c++) {
              const testCase = addNode('TestCase', `Case ${task.label}-C${c + 1}`, {
                steps: `1. arrange ${c}\n2. act\n3. assert`,
              });
              testCases.push(testCase);
              link(task.id, testCase.id, 'VALIDATED_BY');
              link(suite.id, testCase.id, 'CONTAINS_CASE');

              const runCount = 1 + Math.floor(rand() * 2);
              for (let r = 0; r < runCount; r++) {
                const run = addNode('TestRun', `Run ${testCase.label}-R${r + 1}`, {
                  outcome: pick(['PASS', 'FAIL', 'SKIP', 'ERROR']),
                  duration_ms: Math.floor(rand() * 30000),
                });
                link(testCase.id, run.id, 'EXECUTED_IN');
                const serviceLog = addNode('ServiceLog', `ServiceLog ${run.label}`, {
                  level: pick(['INFO', 'WARN', 'ERROR']),
                  message: `service log for ${run.label}`,
                });
                link(run.id, serviceLog.id, 'EMITS_LOG');
              }
            }
          }
        }
   
      }
    }
  }

  /* Global governance */
  for (let g = 0; g < 18; g++) {
    const gate = addNode('GateCheck', `GateCheck #${g + 1}`, {
      rule_name: pick(['GateCheck_Spec_Ready', 'GateCheck_Plan_Ready', 'GateCheck_Task_Verify']),
      passed: rand() > 0.3,
    });
    if (rand() > 0.6) {
      const violation = addNode('ComplianceViolation', `Violation ${gate.label}`, {
        policy_name: gate.properties.rule_name,
        severity: pick(['MAJOR', 'MINOR', 'CRITICAL']),
      });
      link(gate.id, violation.id, 'DETECTS_VIOLATION');
      if (steerings.length > 0) link(violation.id, pick(steerings).id, 'MITIGATED_BY');
    }
  }

  for (let i = 0; i < 8; i++) {
    const clarify = addNode('ClarifyQuestion', `Clarify #${i + 1}`, {
      question: `What is the expected behavior for edge case ${i + 1}?`,
      resolved: rand() > 0.5,
    });
    if (specs.length > 0) link(pick(specs).id, clarify.id, 'RAISES_QUESTION');
  }

  for (let i = 0; i < 6; i++) {
    const archive = addNode('ArchiveReport', `Archive Report #${i + 1}`, {
      summary: `archived iteration ${i + 1}`,
    });
    if (specs.length > 0) link(pick(specs).id, archive.id, 'HAS_REPORT');
  }

  for (let j = 0; j < 4; j++) {
    const job = addNode('JenkinsJob', `JenkinsJob ${String.fromCharCode(65 + j)}`, { branch: 'main' });
    for (let b = 0; b < 4; b++) {
      const build = addNode('JenkinsBuild', `${job.label} Build #${b + 1}`, {
        build_number: b + 1,
        result: pick(['SUCCESS', 'FAILURE', 'UNSTABLE']),
      });
      link(job.id, build.id, 'TRIGGERS_BUILD');
      const buildLog = addNode('JenkinsBuildLog', `Log ${build.label}`, {
        log_chunk: `[INFO] build ${b + 1} pipeline log`,
      });
      link(build.id, buildLog.id, 'PRODUCES_LOG');
    }
  }

  for (let m = 0; m < 18; m++) {
    const measurement = addNode('Measurement', `Measurement #${m + 1}`, { timestamp: Date.now() });
    const metric = addNode('Metric', `Metric ${pick(['latency', 'throughput', 'error_rate'])} #${m + 1}`, {
      value: Math.round(rand() * 10000) / 100,
      unit: pick(['ms', 'rps', '%']),
    });
    const dimension = addNode('Dimension', `Dimension ${metric.label}`, {
      dimension_key: pick(['service', 'env', 'region']),
      dimension_value: pick(['auth', 'billing', 'core']),
    });
    link(measurement.id, metric.id, 'MEASURES_METRIC');
    link(metric.id, dimension.id, 'HAS_DIMENSION');
  }

  for (let i = 0; i < 6; i++) {
    const reflection = addNode('Reflection', `Reflection from retrospective #${i + 1}`, {
      trigger_event: 'sprint-retrospective',
      root_cause: 'context window overflow',
      lesson_learned: 'persist architectural constraints as graph first-class citizens',
    });
    reflections.push(reflection);
    if (tasks.length > 0) link(pick(tasks).id, reflection.id, 'CRITIQUED_BY');
  }

  /* Degree computation */
  const degreeMap = new Map<string, number>();
  for (const node of nodes) degreeMap.set(node.id, 0);
  for (const l of links) {
    degreeMap.set(l.source, (degreeMap.get(l.source) ?? 0) + 1);
    degreeMap.set(l.target, (degreeMap.get(l.target) ?? 0) + 1);
  }
  for (const node of nodes) node.degree = degreeMap.get(node.id) ?? 0;

  return { nodes, links };
}

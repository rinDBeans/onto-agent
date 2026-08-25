"""Live Agent Workflow in OntoAgent Workspace.

This script demonstrates how an AI Coding Agent (Cursor, Claude, or Autonomous Worker)
interacts with the live SE-Ontology Knowledge Graph in this workspace:
1. Connects to the local Kùzu graph storage via OntoClient.
2. Ingests a new enterprise feature: "FIDO2 WebAuthn Biometric Authentication".
3. Generates the Specification, Architectural Contract, and Execution Plan.
4. Executes a quality GateCheck and registers hard Steering guidelines.
5. Live updates KùzuDB and triggers instant real-time telemetry updates in the Dashboard.
"""

import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from onto_agent.client import OntoClient


def get_graph_counts(client: OntoClient) -> tuple[int, int]:
    node_rows = client.execute_cypher("MATCH (n) RETURN count(n) AS cnt")
    node_cnt = int(node_rows[0]["cnt"]) if node_rows else 0
    rel_rows = client.execute_cypher("MATCH ()-[r]->() RETURN count(r) AS cnt")
    rel_cnt = int(rel_rows[0]["cnt"]) if rel_rows else 0
    return node_cnt, rel_cnt


def main():
    print("\n" + "=" * 70)
    print("[*] OntoAgent Live Workspace Agent Execution")
    print("Connecting to local Kùzu graph at .onto_data/kuzu.db ...")
    print("=" * 70)

    client = OntoClient()

    # 1. Inspect existing state
    init_nodes, init_rels = get_graph_counts(client)
    print(f"\n[i] Pre-Execution Graph State:")
    print(f"   • Nodes in Database : {init_nodes}")
    print(f"   • Edges in Database : {init_rels}")
    print(f"   • Storage Engine    : Kùzu Embedded Graph Engine")

    time.sleep(0.5)

    # Find existing project id if any
    proj_rows = client.execute_cypher("MATCH (p:Project) RETURN p.id AS pid LIMIT 1")
    proj_id = proj_rows[0]["pid"] if proj_rows else None

    # 2. Agent Step 1: Ingest Feature & Spec
    print("\n" + "-" * 70)
    print(">> Step 1: AI Agent receives Prompt & creates Feature Specification")
    print("-" * 70)
    feat = client.create_node(
        "Feature",
        {
            "title": "FIDO2 WebAuthn Biometric Authentication",
            "priority": "P0",
            "status": "implementing",
        },
    )
    print(f"  [+] Created Feature: {feat.id} ({feat.label})")

    if proj_id:
        try:
            client.link(proj_id, "HAS_FEATURE", feat.id)
            print(f"  [+] Linked Project: {proj_id} -[:HAS_FEATURE]-> {feat.id}")
        except Exception as e:
            print(f"  [~] Project link note: {e}")

    spec = client.create_node(
        "Spec",
        {
            "title": "FIDO2 / WebAuthn Challenge-Response Spec v2",
            "markdown_content": "All authenticators must provide cryptographically verified attestation certificates.",
            "version": "2.0.0",
            "status": "approved",
        },
    )
    print(f"  [+] Created Spec: {spec.id} ({spec.label})")
    client.link(feat.id, "FORMALIZED_BY", spec.id)

    # 3. Agent Step 2: Establish Architectural Contract & Execution Plan
    print("\n" + "-" * 70)
    print(">> Step 2: Synthesizing Architecture Contract & Execution Plan")
    print("-" * 70)
    plan = client.create_node(
        "Plan",
        {
            "goal": "Deliver FIDO2 Zero-Trust Cryptographic MFA pipeline",
            "execution_strategy": "TDD_WITH_COGNITIVE_GATES",
            "status": "in_progress",
        },
    )
    print(f"  [+] Created Plan: {plan.id} ({plan.label})")
    client.link(spec.id, "DECOMPOSES_TO", plan.id)

    contract = client.create_node(
        "Contract",
        {
            "protocol": "HTTP_REST",
            "endpoint": "/api/v2/auth/webauthn/verify",
            "request_schema": {"type": "object", "properties": {"challenge": "string", "clientDataJSON": "string"}},
            "response_schema": {"type": "object", "properties": {"authenticated": "boolean", "token": "string"}},
        },
    )
    print(f"  [+] Established Contract: {contract.id} (endpoint: {contract.to_dict().get('endpoint')})")
    client.link(plan.id, "ESTABLISHES_CONTRACT", contract.id)

    # 4. Agent Step 3: Create Implementation Task & Quality Gate
    print("\n" + "-" * 70)
    print(">> Step 3: Creating Task & Running Compliance GateCheck")
    print("-" * 70)
    task = client.create_node(
        "Task",
        {
            "title": "Implement PublicKeyCredential Handler & Replay Defense",
            "action_type": "code_generation",
            "target_files": ["src/auth/webauthn_verifier.py", "tests/test_webauthn.py"],
            "status": "running",
        },
    )
    print(f"  [+] Created Task: {task.id} ({task.label})")
    client.link(plan.id, "BREAKS_DOWN_INTO", task.id)

    # 5. Agent Step 4: Register Cognitive Steering Guideline
    print("\n" + "-" * 70)
    print(">> Step 4: Registering Cognitive Steering Directive into Graph")
    print("-" * 70)
    steer = client.create_node(
        "Steering",
        {
            "guideline": "Never bypass authenticator user-verification (UV) flag in financial transaction contexts",
            "level": "MANDATORY_HARD",
            "active": True,
        },
    )
    print(f"  [+] Registered Steering Guideline: {steer.id}")
    client.link(task.id, "GOVERNED_BY", steer.id)

    # 6. Post-execution Telemetry
    final_nodes, final_rels = get_graph_counts(client)
    print("\n" + "=" * 70)
    print("[*] Dynamic Knowledge Graph Growth Completed Successfully!")
    print("=" * 70)
    print(f"• Total Nodes in Graph: {init_nodes} -> {final_nodes} (+{final_nodes - init_nodes} new nodes)")
    print(f"• Total Edges in Graph: {init_rels} -> {final_rels} (+{final_rels - init_rels} new relations)")
    print(f"• Live Dashboard at http://127.0.0.1:8000 auto-syncs the new entities in real-time!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()

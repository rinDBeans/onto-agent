# OntoAgent Dashboard (Track 3)

Vite + React + TypeScript + Tailwind CSS frontend with:
- **Layered Schema View**: `@xyflow/react` + `@dagrejs/dagre`, 5 TB layers per SPEC 6.1.
- **3D Instance Galaxy**: `3d-force-graph` WebGL view with label threshold, link distance, repulsion and class filter controls.
- **FastAPI topology API**: `api_server.py` exposes demo topology (500-2000 nodes).
- **Mock fallback**: if `/api` is unavailable the frontend uses a built-in deterministic mock.

## Commands

```bash
# 1. Install frontend deps
npm install

# 2. Build (type-check + production build)
npm run build

# 3. Run FastAPI backend (http://127.0.0.1:8000)
python -m uvicorn api_server:app --host 127.0.0.1 --port 8000
# or: python api_server.py

# 4. Run Vite dev server (http://localhost:5173, /api proxied to :8000)
npm run dev
```

## API contract

### GET /api/health
```json
{"status":"ok","nodes":1732,"links":1873}
```

### GET /api/schema
```json
{
  "layers": [
    {"layer": 1, "name": "Project / Idea / Feature", "classes": ["Project", "Idea", "Feature"]}
  ],
  "classes": [
    {"className": "Project", "layer": 1, "instanceCount": 6}
  ],
  "relations": [
    {"source": "Project", "target": "Idea", "relation": "HAS_IDEA"}
  ]
}
```

### GET /api/topology
```json
{
  "nodes": [
    {"id": "task_...", "label": "Task ...", "class": "Task", "degree": 7, "properties": {"status": "todo"}}
  ],
  "links": [
    {"source": "plan_...", "target": "task_...", "relation": "BREAKS_DOWN_INTO"}
  ]
}
```

# Local Video Studio Web UI

This folder contains the standalone static frontend scaffold for Local Video Studio.

## What is included

- dashboard
- new project or channel form
- stage board with per-stage provider selection
- per-stage upload, skip, reuse, run, and reset controls
- local studio generate panel
- outputs panel

## How to run it locally

Serve this folder as static files, for example:

```powershell
cd D:\project3\local-video-studio\webui
python -m http.server 8080
```

Then open `http://localhost:8080/`.

## Backend contract used by the UI

The frontend currently talks to these endpoints:

- `GET /api/status`
- `GET /api/stages`
- `GET /api/providers`
- `GET /api/projects`
- `POST /api/projects`
- `GET /api/projects/{projectId}`
- `POST /api/projects/{projectId}/stage/{stageId}/provider`
- `POST /api/projects/{projectId}/stage/{stageId}/mode`
- `POST /api/projects/{projectId}/stage/{stageId}/run`
- `POST /api/projects/{projectId}/stage/{stageId}/claude-lead`
- `POST /api/projects/{projectId}/stage/{stageId}/upload`
- `GET /api/media?path=...`

The stage payloads are enriched by the backend with provider labels, provider options, contract inputs/outputs, available modes, and a short progress summary so the UI can render a clearer work surface.

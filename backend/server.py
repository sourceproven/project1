#!/usr/bin/env python3
import json
import os
import shutil
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from .database import database_ready, init_db
from .api_tools import router as tools_router

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
PROJECTS_DIR = DATA_DIR / "projects"
UPLOADS_DIR = DATA_DIR / "uploads"
WEBUI_DIR = ROOT / "webui"
LOCAL_MEDIA_BRIDGE = os.environ.get("LOCAL_MEDIA_BRIDGE", "http://127.0.0.1:8031").rstrip("/")
OPENCLAW_URL = os.environ.get("OPENCLAW_URL", "http://127.0.0.1:18789/v1").rstrip("/")
OPENCLAW_MODEL = os.environ.get("OPENCLAW_MODEL", "ollama/qwen2.5:7b-instruct-q4_K_M")
OPENCLAW_API_KEY = os.environ.get("OPENCLAW_API_KEY", "").strip()
LVS_API_TOKEN = os.environ.get("LVS_API_TOKEN", "").strip()
LVS_AUTO_INIT_DB = os.environ.get("LVS_AUTO_INIT_DB", "").strip().lower() in {"1", "true", "yes", "on"}
PORT = int(os.environ.get("PORT", "8041"))

PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_ALLOWED_ORIGINS = [
    f"http://127.0.0.1:{PORT}",
    f"http://localhost:{PORT}",
]
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("LVS_CORS_ALLOWED_ORIGINS", ",".join(DEFAULT_ALLOWED_ORIGINS)).split(",")
    if origin.strip()
]
MEDIA_ROOTS = [DATA_DIR.resolve()]

APP = FastAPI(title="Local Video Studio", version="1.0")
APP.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

def extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token.strip()


def require_api_access(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
) -> None:
    """
    Verify API access via LVS_API_TOKEN.

    Auth is always required—no loopback bypass.
    This prevents misconfiguration in reverse-proxy deployments where
    local requests from proxies (nginx, Caddy, etc) could be mistakenly
    treated as trusted. See: https://github.com/project/issues/XXX

    Accepts token via:
    - X-API-Key header
    - Authorization: Bearer <token> header
    """
    expected = LVS_API_TOKEN
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="API token not configured. Set LVS_API_TOKEN environment variable."
        )

    presented = x_api_key or extract_bearer_token(authorization)
    if presented != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")


@APP.on_event("startup")
async def startup_event() -> None:
    if LVS_AUTO_INIT_DB:
        init_db()
        return
    if not database_ready():
        raise RuntimeError(
            "Database schema is not initialized. Run `python -m backend.db_admin init` "
            "or set LVS_AUTO_INIT_DB=true for local development."
        )


# Include API routers
APP.include_router(tools_router, dependencies=[Depends(require_api_access)])


def read_json(path: Path, default: Any):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, payload: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def now() -> str:
    return datetime.now().isoformat()


def load_stages() -> List[Dict[str, Any]]:
    return read_json(CONFIG_DIR / "stages.json", {"stages": []}).get("stages", [])


def load_providers() -> List[Dict[str, Any]]:
    return read_json(CONFIG_DIR / "providers.json", {"providers": []}).get("providers", [])


def list_projects() -> List[Dict[str, Any]]:
    items = []
    for file in PROJECTS_DIR.glob("*.json"):
        project = read_json(file, None)
        if project:
            items.append(project)
    return sorted(items, key=lambda item: item.get("updated_at", ""), reverse=True)


def get_project(project_id: str) -> Dict[str, Any]:
    project = read_json(PROJECTS_DIR / f"{project_id}.json", None)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def save_project(project: Dict[str, Any]):
    project["updated_at"] = now()
    write_json(PROJECTS_DIR / f"{project['id']}.json", project)


def providers_for_stage(stage_id: str) -> List[Dict[str, Any]]:
    return [provider for provider in load_providers() if stage_id in provider.get("stages", [])]


def stage_defaults() -> List[Dict[str, Any]]:
    defaults = {
        "intake": "manual",
        "plan": "claude",
        "script": "claude",
        "visuals": "placeholder_visuals",
        "audio": "elevenlabs_tts",
        "render": "local_renderer",
    }
    items = []
    for stage in load_stages():
        items.append(
            {
                "id": stage["id"],
                "label": stage["label"],
                "description": stage["description"],
                "mode": "generate" if stage["id"] != "intake" else "review",
                "status": "pending" if stage["id"] != "intake" else "ready",
                "provider_id": defaults.get(stage["id"]),
                "uploads": [],
                "outputs": {},
                "error": "",
            }
        )
    return items


def create_project(payload: Dict[str, Any]) -> Dict[str, Any]:
    project_id = f"lvs-{int(datetime.now().timestamp())}"
    return {
        "id": project_id,
        "name": payload.get("name") or "Untitled Project",
        "prompt": payload.get("prompt", "").strip(),
        "language": payload.get("language", "english"),
        "tone": payload.get("tone", "clean, cinematic"),
        "format": payload.get("format", "short"),
        "created_at": now(),
        "updated_at": now(),
        "stages": stage_defaults(),
        "outputs": [],
    }


def get_stage(project: Dict[str, Any], stage_id: str) -> Dict[str, Any]:
    for stage in project["stages"]:
        if stage["id"] == stage_id:
            return stage
    raise HTTPException(status_code=404, detail="Stage not found")


def enrich_stage(stage: Dict[str, Any]) -> Dict[str, Any]:
    template = next(item for item in load_stages() if item["id"] == stage["id"])
    return {
        **stage,
        "family": template.get("family", ""),
        "accepted_uploads": template.get("accepted_uploads", []),
        "provider_options": [{"id": provider["id"], "label": provider["label"]} for provider in providers_for_stage(stage["id"])],
    }


def enrich_project(project: Dict[str, Any]) -> Dict[str, Any]:
    return {**project, "stages": [enrich_stage(stage) for stage in project.get("stages", [])]}


def post_json(url: str, payload: Dict[str, Any], timeout: int = 300) -> Dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if url.startswith(OPENCLAW_URL) and OPENCLAW_API_KEY:
        headers["Authorization"] = f"Bearer {OPENCLAW_API_KEY}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def openclaw_messages(project: Dict[str, Any], stage_id: str) -> List[Dict[str, str]]:
    if stage_id == "plan":
        system_prompt = (
            "You are the planning agent inside a video generation pipeline. "
            "Return strict JSON with keys: titles, hook, outline. "
            "titles must be an array of 3 strings. outline must be an array of short strings."
        )
        user_prompt = (
            f"Prompt: {project['prompt'] or 'A hidden process'}\n"
            f"Language: {project['language']}\n"
            f"Tone: {project['tone']}\n"
            f"Format: {project['format']}\n"
            "Create a director pack for a short video."
        )
    else:
        plan = get_stage(project, "plan")["outputs"]
        system_prompt = (
            "You are the scripting agent inside a video generation pipeline. "
            "Return strict JSON with keys: voice_script, scene_script. "
            "voice_script must be a string. scene_script must be an array of objects "
            "with keys scene_id and caption."
        )
        user_prompt = (
            f"Prompt: {project['prompt'] or 'A hidden process'}\n"
            f"Language: {project['language']}\n"
            f"Tone: {project['tone']}\n"
            f"Format: {project['format']}\n"
            f"Titles: {json.dumps(plan.get('titles', []), ensure_ascii=False)}\n"
            f"Hook: {plan.get('hook', '')}\n"
            f"Outline: {json.dumps(plan.get('outline', []), ensure_ascii=False)}\n"
            "Create a narrative pack for a short video."
        )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def parse_openclaw_response(response: Dict[str, Any]) -> Dict[str, Any]:
    content = None
    if isinstance(response.get("output_text"), str):
        content = response["output_text"]
    elif isinstance(response.get("content"), str):
        content = response["content"]
    elif isinstance(response.get("message"), dict):
        content = response["message"].get("content")
    elif isinstance(response.get("choices"), list) and response["choices"]:
        message = response["choices"][0].get("message", {})
        content = message.get("content")

    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                text_parts.append(item["text"])
        content = "\n".join(text_parts)

    if not isinstance(content, str) or not content.strip():
        raise ValueError("OpenClaw response did not include JSON text content")

    return json.loads(content)


def openclaw_outputs(project: Dict[str, Any], stage_id: str) -> Dict[str, Any]:
    payload = {
        "model": OPENCLAW_MODEL,
        "input": openclaw_messages(project, stage_id),
        "response_format": {"type": "json_object"},
    }
    response = post_json(f"{OPENCLAW_URL}/responses", payload, timeout=180)
    outputs = parse_openclaw_response(response)
    outputs["provider_used"] = "openclaw"
    outputs["model"] = response.get("model", OPENCLAW_MODEL)
    outputs["api_base"] = OPENCLAW_URL
    return outputs


def plan_outputs(project: Dict[str, Any]) -> Dict[str, Any]:
    prompt = project["prompt"] or "A hidden process"
    return {
        "titles": [
            f"The hidden process behind {prompt}",
            f"What really happens inside {prompt}",
            f"Why {prompt} works the way it does",
        ],
        "hook": f"{prompt} looks simple, but the real process is far more engineered than it seems.",
        "outline": [
            "Open with the surprising claim",
            "Reveal the first hidden stage",
            "Explain the chain reaction",
            "Show the visible result",
        ],
    }


def script_outputs(project: Dict[str, Any]) -> Dict[str, Any]:
    prompt = project["prompt"] or "A hidden process"
    if project["language"].lower() == "arabic":
        voice_script = f"دعنا نكشف ما يحدث فعلا داخل {prompt}. سنشرح المراحل الخفية خطوة بخطوة ونوضح كيف تظهر النتيجة في النهاية."
    else:
        voice_script = f"Let us reveal what actually happens inside {prompt}. We will walk through the hidden stages step by step and show how the final result appears."
    return {
        "voice_script": voice_script,
        "scene_script": [
            {"scene_id": "S1", "caption": "Open with the hidden claim"},
            {"scene_id": "S2", "caption": "Reveal the first mechanism"},
            {"scene_id": "S3", "caption": "Explain the chain reaction"},
            {"scene_id": "S4", "caption": "Show the visible result"},
        ],
    }


def visual_outputs(project: Dict[str, Any]) -> Dict[str, Any]:
    prompt = project["prompt"] or "A hidden process"
    return {
        "scenes": [
            {"scene_id": "S1", "caption": "Everything begins before you notice it", "visual_prompt": f"Hero opening card for {prompt}", "duration_seconds": 4},
            {"scene_id": "S2", "caption": "The first hidden stage prepares the chain", "visual_prompt": f"Cutaway explanation of the first inner stage of {prompt}", "duration_seconds": 5},
            {"scene_id": "S3", "caption": "The key mechanism takes over", "visual_prompt": f"Close-up of the core mechanism inside {prompt}", "duration_seconds": 5},
            {"scene_id": "S4", "caption": "The result reaches the surface", "visual_prompt": f"Final reveal connecting {prompt} back to daily life", "duration_seconds": 4}
        ]
    }


def audio_outputs(project: Dict[str, Any], stage: Dict[str, Any]) -> Dict[str, Any]:
    if stage["mode"] == "upload" and stage["uploads"]:
        return {"audio_file": stage["uploads"][0]["path"], "source": "upload"}
    text = get_stage(project, "script")["outputs"].get("voice_script", project["prompt"])
    response = post_json(
        f"{LOCAL_MEDIA_BRIDGE}/webhook/elevenlabs-tts",
        {"text": text, "model_id": "eleven_multilingual_v2", "voice_id": "21m00Tcm4TlvDq8ikWAM"},
        timeout=180,
    )
    return {"audio_file": response["audio_file"], "audio_url": response["audio_url"], "source": "elevenlabs"}


def render_outputs(project: Dict[str, Any], stage: Dict[str, Any]) -> Dict[str, Any]:
    if stage["mode"] == "upload" and stage["uploads"]:
        return {"final_video": stage["uploads"][0]["path"], "source": "upload"}
    plan = get_stage(project, "plan")["outputs"]
    visuals = get_stage(project, "visuals")["outputs"]
    audio = get_stage(project, "audio")["outputs"]
    response = post_json(
        f"{LOCAL_MEDIA_BRIDGE}/webhook/render-local",
        {
            "title": (plan.get("titles") or ["Untitled"])[0],
            "hook": plan.get("hook", ""),
            "audio_url": audio.get("audio_file") or audio.get("audio_url"),
            "width": 576,
            "height": 1024,
            "fps": 25,
            "scenes": visuals.get("scenes", []),
        },
        timeout=360,
    )
    return {"final_video": response["video_file"], "audio_file": response["audio_file"], "source": "local_renderer"}


def run_stage(project: Dict[str, Any], stage_id: str) -> Dict[str, Any]:
    stage = get_stage(project, stage_id)
    provider_id = stage.get("provider_id")
    stage["error"] = ""
    if stage["mode"] == "skip":
        stage["status"] = "skipped"
        stage["outputs"] = {"status": "skipped"}
        save_project(project)
        return stage
    if stage["mode"] == "reuse":
        stage["status"] = "complete"
        save_project(project)
        return stage
    if stage["mode"] == "upload" and stage_id not in {"audio", "render"}:
        stage["status"] = "complete"
        stage["outputs"] = {"uploaded_assets": stage["uploads"]}
        save_project(project)
        return stage

    try:
        stage["status"] = "running"
        save_project(project)
        if stage_id == "intake":
            outputs = {"prompt": project["prompt"], "language": project["language"], "tone": project["tone"], "format": project["format"]}
        elif stage_id == "plan":
            outputs = openclaw_outputs(project, stage_id) if provider_id == "openclaw" else plan_outputs(project)
        elif stage_id == "script":
            outputs = openclaw_outputs(project, stage_id) if provider_id == "openclaw" else script_outputs(project)
        elif stage_id == "visuals":
            outputs = visual_outputs(project)
        elif stage_id == "audio":
            outputs = audio_outputs(project, stage)
        elif stage_id == "render":
            outputs = render_outputs(project, stage)
            if outputs.get("final_video"):
                project["outputs"].append({"kind": "final_video", "path": outputs["final_video"], "timestamp": now()})
        else:
            outputs = {}
        stage["outputs"] = outputs
        stage["status"] = "complete"
        save_project(project)
        return stage
    except Exception as error:
        stage["status"] = "error"
        stage["error"] = str(error)
        save_project(project)
        raise HTTPException(status_code=500, detail=str(error))


@APP.get("/api/status")
async def api_status():
    return {"status": "ok", "product": "local-video-studio", "projects": len(list_projects())}


@APP.get("/api/projects")
async def api_projects():
    return {"projects": [enrich_project(project) for project in list_projects()]}


@APP.post("/api/projects")
async def api_create_project(payload: Dict[str, Any], _: None = Depends(require_api_access)):
    project = create_project(payload)
    save_project(project)
    return enrich_project(project)


@APP.get("/api/projects/{project_id}")
async def api_get_project(project_id: str):
    return enrich_project(get_project(project_id))


@APP.post("/api/projects/{project_id}/stage/{stage_id}/provider")
async def api_set_provider(project_id: str, stage_id: str, payload: Dict[str, Any], _: None = Depends(require_api_access)):
    project = get_project(project_id)
    stage = get_stage(project, stage_id)
    stage["provider_id"] = payload.get("provider_id")
    save_project(project)
    return enrich_stage(stage)


@APP.post("/api/projects/{project_id}/stage/{stage_id}/mode")
async def api_set_mode(project_id: str, stage_id: str, payload: Dict[str, Any], _: None = Depends(require_api_access)):
    project = get_project(project_id)
    stage = get_stage(project, stage_id)
    stage["mode"] = payload.get("mode", "generate")
    save_project(project)
    return enrich_stage(stage)


@APP.post("/api/projects/{project_id}/stage/{stage_id}/run")
async def api_run_stage(project_id: str, stage_id: str, _: None = Depends(require_api_access)):
    project = get_project(project_id)
    return enrich_stage(run_stage(project, stage_id))


@APP.post("/api/projects/{project_id}/run")
async def api_run_project(project_id: str, _: None = Depends(require_api_access)):
    project = get_project(project_id)
    for stage_id in ["plan", "script", "visuals", "audio", "render"]:
        run_stage(project, stage_id)
    return enrich_project(get_project(project_id))


@APP.post("/api/projects/{project_id}/stage/{stage_id}/upload")
async def api_upload_stage(
    project_id: str,
    stage_id: str,
    files: List[UploadFile] = File(default=[]),
    note: str = Form(default=""),
    _: None = Depends(require_api_access),
):
    project = get_project(project_id)
    stage = get_stage(project, stage_id)
    target_dir = UPLOADS_DIR / project_id / stage_id
    target_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for upload in files:
        filename = upload.filename or f"upload-{int(datetime.now().timestamp())}"
        destination = target_dir / filename
        with destination.open("wb") as handle:
            shutil.copyfileobj(upload.file, handle)
        saved.append({"filename": filename, "path": str(destination)})
    if note:
        saved.append({"filename": "note.txt", "path": note})
    stage["uploads"].extend(saved)
    stage["mode"] = "upload"
    save_project(project)
    return {"uploaded": saved, "stage": enrich_stage(stage)}


@APP.get("/api/media")
async def api_media(path: str, _: None = Depends(require_api_access)):
    requested = Path(path)
    file_path = (ROOT / requested).resolve() if not requested.is_absolute() else requested.resolve()
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    if not any(root == file_path or root in file_path.parents for root in MEDIA_ROOTS):
        raise HTTPException(status_code=403, detail="File path is outside allowed media roots")
    return FileResponse(file_path)


if WEBUI_DIR.exists():
    APP.mount("/", StaticFiles(directory=str(WEBUI_DIR), html=True), name="webui")


if __name__ == "__main__":
    uvicorn.run(APP, host="127.0.0.1", port=PORT, log_level="info")

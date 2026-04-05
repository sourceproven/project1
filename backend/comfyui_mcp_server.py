import os
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from fastmcp import FastMCP
from dotenv import load_dotenv


load_dotenv()

COMFYUI_BASE_URL = os.getenv("COMFYUI_BASE_URL", "http://127.0.0.1:8188").rstrip("/")
MCP_HOST = os.getenv("COMFYUI_MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("COMFYUI_MCP_PORT", "9090"))
REQUEST_TIMEOUT = 15


def _comfy_get(path: str) -> Any:
    response = requests.get(f"{COMFYUI_BASE_URL}{path}", timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()


def _comfy_post(path: str, payload: dict[str, Any]) -> Any:
    response = requests.post(f"{COMFYUI_BASE_URL}{path}", json=payload, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()


mcp = FastMCP(
    name="Local Video Studio ComfyUI MCP",
    instructions="Use this server to queue ComfyUI prompts and inspect local ComfyUI runtime state."
)


@mcp.tool
def queue_prompt(prompt: dict[str, Any], client_id: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"prompt": prompt}
    if client_id:
        payload["client_id"] = client_id
    return _comfy_post("/prompt", payload)


@mcp.tool
def get_history(prompt_id: str | None = None) -> dict[str, Any]:
    path = f"/history/{prompt_id}" if prompt_id else "/history"
    return _comfy_get(path)


@mcp.tool
def get_system_stats() -> dict[str, Any]:
    return _comfy_get("/system_stats")


app = FastAPI(title="Local Video Studio ComfyUI MCP Wrapper")
app.mount("/mcp", mcp.http_app(path="/"))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/system-stats")
def system_stats() -> Any:
    try:
        return get_system_stats()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/history")
def history(prompt_id: str | None = None) -> Any:
    try:
        return get_history(prompt_id)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/queue-prompt")
def queue_prompt_http(payload: dict[str, Any]) -> Any:
    prompt = payload.get("prompt")
    if not isinstance(prompt, dict):
        raise HTTPException(status_code=400, detail="payload.prompt must be an object")
    client_id = payload.get("client_id")
    try:
        return queue_prompt(prompt=prompt, client_id=client_id)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT, log_level="info")

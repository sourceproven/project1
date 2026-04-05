class App {
  constructor() {
    this.state = {
      projects: [],
      selectedProjectId: null
    };
  }

  async init() {
    document.getElementById("refresh-btn").addEventListener("click", () => this.refresh());
    document.getElementById("create-project-btn").addEventListener("click", () => this.createProject());
    document.getElementById("seed-btn").addEventListener("click", () => this.seed());
    document.getElementById("run-project-btn").addEventListener("click", () => this.runProject());
    await this.refresh();
  }

  async json(url, options = {}) {
    const response = await fetch(url, options);
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Request failed");
    return payload;
  }

  async refresh() {
    const [status, projects] = await Promise.all([
      this.json("/api/status"),
      this.json("/api/projects")
    ]);
    document.getElementById("status").textContent = `${status.status} | ${status.projects} projects`;
    this.state.projects = projects.projects || [];
    this.state.selectedProjectId = this.state.selectedProjectId || this.state.projects[0]?.id || null;
    this.renderProjects();
    this.renderSelected();
  }

  seed() {
    document.getElementById("project-name").value = "Washer Demo";
    document.getElementById("project-prompt").value = "What actually happens inside your washing machine when the spin cycle starts";
    document.getElementById("project-tone").value = "clean, cinematic";
    document.getElementById("project-language").value = "english";
    document.getElementById("project-format").value = "short";
    this.log("Demo prompt loaded.");
  }

  async createProject() {
    const payload = {
      name: document.getElementById("project-name").value.trim(),
      prompt: document.getElementById("project-prompt").value.trim(),
      tone: document.getElementById("project-tone").value.trim(),
      language: document.getElementById("project-language").value,
      format: document.getElementById("project-format").value
    };
    const project = await this.json("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    this.state.selectedProjectId = project.id;
    await this.refresh();
    this.log(`Created ${project.name}`);
  }

  renderProjects() {
    const root = document.getElementById("project-list");
    if (!this.state.projects.length) {
      root.innerHTML = `<div class="muted">No projects yet.</div>`;
      return;
    }
    root.innerHTML = this.state.projects.map((project) => `
      <div class="project-row">
        <strong>${this.escape(project.name)}</strong>
        <div class="muted">${this.escape(project.prompt)}</div>
        <div class="row-actions">
          <button class="btn ${project.id === this.state.selectedProjectId ? "primary" : ""}" onclick="window.app.selectProject('${project.id}')">Use</button>
        </div>
      </div>
    `).join("");
  }

  async selectProject(projectId) {
    this.state.selectedProjectId = projectId;
    this.renderSelected();
  }

  get selectedProject() {
    return this.state.projects.find((item) => item.id === this.state.selectedProjectId) || null;
  }

  renderSelected() {
    const project = this.selectedProject;
    const summary = document.getElementById("project-summary");
    const stages = document.getElementById("stage-list");
    if (!project) {
      summary.textContent = "No project selected.";
      stages.innerHTML = "";
      return;
    }
    summary.innerHTML = `
      <strong>${this.escape(project.name)}</strong><br>
      <span class="muted">${this.escape(project.prompt)}</span><br>
      Language: ${this.escape(project.language)} | Tone: ${this.escape(project.tone)} | Format: ${this.escape(project.format)}
    `;
    stages.innerHTML = project.stages.map((stage) => `
      <div class="stage-card">
        <div class="stage-head">
          <div>
            <strong>${this.escape(stage.label)}</strong>
            <div class="muted">${this.escape(stage.description)}</div>
          </div>
          <span class="chip">${this.escape(stage.status)}</span>
        </div>
        <div class="stage-controls">
          <select class="input" onchange="window.app.setProvider('${project.id}','${stage.id}',this.value)">
            ${(stage.provider_options || []).map((provider) => `<option value="${provider.id}" ${provider.id === stage.provider_id ? "selected" : ""}>${this.escape(provider.label)}</option>`).join("")}
          </select>
          <select class="input" onchange="window.app.setMode('${project.id}','${stage.id}',this.value)">
            ${["generate","upload","skip","reuse","review"].map((mode) => `<option value="${mode}" ${mode === stage.mode ? "selected" : ""}>${mode}</option>`).join("")}
          </select>
          <button class="btn primary" onclick="window.app.runStage('${project.id}','${stage.id}')">Run</button>
        </div>
        <div class="stage-controls">
          <input class="input" type="file" id="upload-${stage.id}">
          <button class="btn" onclick="window.app.uploadStage('${project.id}','${stage.id}')">Upload</button>
          <button class="btn" onclick="window.app.previewStage('${stage.id}')">Preview</button>
        </div>
        <div class="stage-meta">
          <div class="chips">${(stage.accepted_uploads || []).map((item) => `<span class="chip">${this.escape(item)}</span>`).join("")}</div>
          <pre class="log">${this.escape(JSON.stringify(stage.outputs || {}, null, 2))}</pre>
        </div>
      </div>
    `).join("");
  }

  async setProvider(projectId, stageId, providerId) {
    await this.json(`/api/projects/${projectId}/stage/${stageId}/provider`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider_id: providerId })
    });
    await this.reloadProject(projectId);
  }

  async setMode(projectId, stageId, mode) {
    await this.json(`/api/projects/${projectId}/stage/${stageId}/mode`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode })
    });
    await this.reloadProject(projectId);
  }

  async runStage(projectId, stageId) {
    this.log(`Running ${stageId}...`);
    const stage = await this.json(`/api/projects/${projectId}/stage/${stageId}/run`, { method: "POST" });
    await this.reloadProject(projectId);
    this.log(`${stage.label} finished: ${stage.status}`);
    this.previewStage(stageId);
  }

  async runProject() {
    const project = this.selectedProject;
    if (!project) {
      this.log("Create or select a project first.");
      return;
    }
    this.log("Running production...");
    await this.json(`/api/projects/${project.id}/run`, { method: "POST" });
    await this.reloadProject(project.id);
    this.log("Production complete.");
    this.previewStage("render");
  }

  async uploadStage(projectId, stageId) {
    const input = document.getElementById(`upload-${stageId}`);
    const data = new FormData();
    for (const file of input.files) data.append("files", file);
    const response = await fetch(`/api/projects/${projectId}/stage/${stageId}/upload`, { method: "POST", body: data });
    if (!response.ok) {
      this.log(`Upload failed for ${stageId}.`);
      return;
    }
    await this.reloadProject(projectId);
    this.log(`Uploaded assets to ${stageId}.`);
  }

  previewStage(stageId) {
    const stage = this.selectedProject?.stages?.find((item) => item.id === stageId);
    const outputs = stage?.outputs || {};
    const path = outputs.final_video || outputs.preview_video || outputs.audio_file || outputs.audio_url;
    const preview = document.getElementById("preview");
    if (!path) {
      preview.textContent = "No previewable output yet.";
      return;
    }
    const url = path.startsWith("http") ? path : `/api/media?path=${encodeURIComponent(path)}`;
    if (/\.(mp4|mov|webm)$/i.test(path)) {
      preview.innerHTML = `<video controls autoplay src="${url}"></video>`;
    } else {
      preview.innerHTML = `<audio controls autoplay src="${url}"></audio>`;
    }
  }

  async reloadProject(projectId) {
    const project = await this.json(`/api/projects/${projectId}`);
    this.state.projects = this.state.projects.map((item) => item.id === projectId ? project : item);
    this.renderSelected();
  }

  log(text) {
    document.getElementById("log").textContent = text;
  }

  escape(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }
}

window.app = new App();
document.addEventListener("DOMContentLoaded", () => window.app.init());

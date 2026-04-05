# Backend

Responsibilities:

- expose project APIs
- expose provider registry APIs
- trigger stage execution
- persist project state
- call n8n only for orchestration where it helps
- call provider adapters for actual work

Current contract note:

- stage and project responses are enriched with provider labels, provider options, contract inputs/outputs, available modes, and a short progress summary
- stage run, provider update, mode update, upload, and Claude handoff are all exposed as dedicated endpoints

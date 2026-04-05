# Prompt to Production

This product should feel like a prompt-native video system.

The user should be able to enter one strong prompt and then watch the worktree expand
that prompt into a full production run.

## Worktree

Prompt
-> Director Pack
-> Narrative Pack
-> Shot Blueprint
-> Visuals
-> Voice and Sound
-> Text and Captions
-> Assembly
-> Finishing

## Adaptation to Our Stack

Instead of assuming a single monolithic model backend, we map each phase to the tools
we actually have:

- Director Pack: Claude Lead, Claude Planner, OpenClaw, ChatGPT
- Narrative Pack: Claude Lead, ChatGPT Scripter, OpenClaw
- Shot Blueprint: Claude Lead, OpenClaw, Codex Builder
- Visuals: Flow, ComfyUI, InvokeAI, Chrome Operator, uploaded assets
- Voice and Sound: ElevenLabs, uploaded audio, future local voice options
- Text and Captions: Whisper, uploaded subtitles, skip
- Assembly: local renderer, Resolve, uploaded preview
- Finishing: local renderer, Resolve, manual review

## Stage Rules

Every phase must support:

- generate
- upload
- skip
- reuse
- Claude lead handoff

## Product Goal

The user should feel like they are steering one continuous production worktree, not
jumping between disconnected tools.

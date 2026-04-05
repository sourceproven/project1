# Local Video Studio Architecture

## Product Flow

1. Create channel or project
2. Enter topic, niche, tone, language
3. Pick workflow template
4. Pick providers for each stage
5. Generate concept, titles, scenes, narration, and prompts
6. Review and edit scenes
7. Generate assets
8. Compile preview
9. Produce final output

## Prompt-First Worktree

The system should also be understood as a prompt-first worktree:

1. Prompt Intake
2. Director Pack
3. Narrative Pack
4. Shot Blueprint
5. Visuals
6. Voice and Sound
7. Text and Captions
8. Assembly
9. Finishing

This is the closest internal shape to a VEO-style production flow, but adapted to the
actual local stack and provider choices available here.

## Stage Model

Each stage has:

- a stage id
- a user-facing label
- a contract for input and output
- one selected provider
- a set of valid provider options
- a stage mode: generate, upload, skip, or manual review

## Per-Stage Modularity

Every stage must support partial progress instead of forcing a full pipeline rerun.

For each stage, the user should be able to:

- run the stage normally
- skip the stage entirely
- upload files instead of generating them
- reuse outputs from an earlier run
- replace only one weak asset without touching the rest

Examples:

- upload a narration file and skip audio generation
- upload scene images and skip image generation
- upload a finished video segment and skip that scene's visual build
- skip captions entirely
- keep the current scene plan but regenerate only scene 4 visuals

## Asset Injection

The system should allow user-supplied assets at any reasonable stage:

- planning notes
- scripts
- scene JSON
- still images
- video clips
- narration audio
- music
- subtitles
- thumbnails

Once injected, the backend should normalize them into the same project contract
used by generated outputs.

## Why This Matters

This lets us do things like:

- use Claude for planning
- use ChatGPT for scripting
- use Flow or ComfyUI for image generation
- use ElevenLabs for voice
- use Chrome-driven automation for app control
- use local render or Resolve for final compile

It also gives us one clean mental model:

user prompt
-> production worktree
-> stage contracts
-> provider execution
-> final output

## Execution Pattern

Web UI
-> Local Video Studio backend
-> n8n orchestration where useful
-> provider adapter
-> output stored in project data

At each stage, the backend decides whether the selected mode is:

- generate
- upload
- skip
- review

and routes the stage accordingly.

## Human + Agent Support

Some providers are fully automatic.
Some are semi-automatic.
Some require assistive control.

Examples:

- `claude_planner` can automate planning through Claude/OpenClaw
- `chatgpt_scripter` can generate or revise scripts
- `chrome_operator` can drive browser-based tools with supervision
- `manual_review` can pause a stage for human approval

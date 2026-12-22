# NOW — claude-mcp-skills-server

## Start here
Start here: read programme `NOW.md` (Start here) and `CLAUDE.md`; this repo's own notes follow.

## Status
Step: tick-over · value: upkeep · next: retire the laptop's MCP server (#8) · size: S · by: Wayne · move: Waiting
Tick-over (as of 22 Dec): the publish step is built and the copies are compared (#8). story-spine is saved to Wayne's claude.ai account (new text, PR 13). The rugby skill here is ahead of the claude.ai copy (planning cue in, reflection mode out) until Wayne uploads it. Still in use on the laptop as `wayne-skills` until Wayne removes it.

## Goal
Set with Wayne, 20 Dec 2026.
- **Aim:** one copy of each skill, the same on the phone, the desktop app and Claude Code. This repo becomes the single source, and the MCP server retires: it only reaches the laptop.
- **Good enough:** editing a skill is one change plus one upload, with no second copies.
- **Plan:** about a week's work, picked up later in the week of 21 Dec; then tick-over.

## Next
Do a real `yt-research-pipeline` run to prove the reworked Phases 4-5 (exclusions from `metadata_scored.json`, `generate --wait`, `artifact retry`) against NotebookLM. Needs the PC (NotebookLM auth), so it is nitro work.

## Context
- Purpose: built for the YouTube to NotebookLM research cycle; also a shared skills layer between Claude Code and Claude Desktop
- Registered once, at user scope, as `wayne-skills`; 4 tools (notebooklm, rugby-session-coach, youtube-search, yt-research-pipeline); Stoic reflection is the reflection coach's now (`reflection-engine`, `skills/reflection-coach/`)
- Frontmatter: single-line `description:` only (line-based parser); `persona: true` opts a skill into the coaching wrapper
- `skills/notebooklm/` is gitignored, so a fresh clone registers 3 skills, not 4
- How it works: `Resources/Vault Maintenance/Wayne Skills Server Guide.html` in the vault
- a1cleanup's Stage 7.10b reviews the yt-research skill here; check a1cleanup's NOW.md before changing it
- Obsidian: none (no vault folder exists)

## Blocker
None

## Last session
2026-10-25 — NOW.md refreshed for a fresh start (no code change).
2026-10-10 — rugby-session-coach: reflection mode added, TREDS and habits gaps fixed, retros saved in the rugby Area season folder (`33534cf`, `23aa8f3`).
2026-09-29 — Curated all 5 tools with `curating-skills`: fixed dropped Phase 3 exclusions, coach descriptions, persona wrapper on every tool; tools now return their folder path.

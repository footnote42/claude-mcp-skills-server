---
name: yt-research-pipeline
description: Use when the user wants a topic researched from YouTube videos, such as "research X on YouTube", "find YouTube videos about X and analyse them", "build a NotebookLM notebook from YouTube", or "make a briefing or podcast from YouTube content on X". Not for a plain video search with no NotebookLM step (use youtube-search).
---

# YouTube → NotebookLM Research Pipeline

This skill orchestrates a full research pipeline: search YouTube by topic → score by credibility → load into NotebookLM → generate artifacts + metadata report.

## Quick prerequisite check

Before starting, verify both tools are ready:

```bash
# 1. YouTube search tool
python "C:/Users/kenho/Projects/claude-mcp-skills-server/skills/youtube-search/scripts/youtube_search.py" --help

# 2. NotebookLM auth (Windows: prefix with PYTHONUTF8=1)
PYTHONUTF8=1 notebooklm auth check
```

If NotebookLM auth fails, tell the user to run `PYTHONUTF8=1 notebooklm login` in their own terminal (it needs a browser). A pass is not proof: `auth check` validates the cookie file, not the session, so treat the Phase 4 `create` as the real auth test.

## Pipeline overview

```
User query
   ↓
[Phase 1] YouTube search (yt-dlp) → raw video JSON
   ↓
[Phase 2] Score + rank by credibility → metadata.md + scored list
   ↓
[Phase 3] Confirm with user (show top results, allow exclusions)
   ↓
[Phase 4] NotebookLM: create notebook, add YouTube URLs as sources
   ↓
[Phase 5] Wait for sources to process, then generate artifacts
   ↓
[Phase 6] Download artifacts, report completion
```

## Before Phase 1: Create the two folders

Each run uses two folders with the same leaf name (see "Folder naming"):

- **OUTPUT_DIR**, the run folder: only `metadata.md` and `briefing.md`.
- **MEDIA_DIR**, `~/NotebookLM-media/<leaf name>/`: all JSON, `podcast.mp3` and `infographic.png`. These run to tens of MB, and the run folder is often inside a synced, git-tracked vault, so never write them there.

In every command below, replace both names with full paths in `C:/Users/...` form. `~` is not expanded inside quotes or by Python.

```bash
mkdir -p "OUTPUT_DIR" "MEDIA_DIR"
```

## Phase 1: Search YouTube

The search script is at `C:/Users/kenho/Projects/claude-mcp-skills-server/skills/youtube-search/scripts/youtube_search.py`.

Run it with `--json` to get raw data. **Fan out across 3-4 narrow queries at `--results 15`, then merge** — do not run one broad query at a high count.

**Why: yt-dlp has a hard 180-second search ceiling.** `--results 40` never returns inside it and
fails with `ERROR: Search timed out after 180 seconds.` 15 per query completes reliably.
Several narrow queries also give better coverage than one broad one, because YouTube's ranking
is query-specific — four angles surface videos a single query buries.

```bash
SEARCH="C:/Users/kenho/Projects/claude-mcp-skills-server/skills/youtube-search/scripts/youtube_search.py"

# One call per angle. Vary the wording; do not just repeat the topic.
python "$SEARCH" "QUERY ANGLE A" --results 15 --months 6 --json > "MEDIA_DIR/raw_a.json"
python "$SEARCH" "QUERY ANGLE B" --results 15 --months 6 --json > "MEDIA_DIR/raw_b.json"
python "$SEARCH" "QUERY ANGLE C" --results 15 --months 6 --json > "MEDIA_DIR/raw_c.json"
python "$SEARCH" "QUERY ANGLE D" --results 15 --months 6 --json > "MEDIA_DIR/raw_d.json"
```

Merge and de-duplicate on video ID before scoring:

```bash
python - <<'EOF'
import glob, json
seen, out = set(), []
for f in sorted(glob.glob("MEDIA_DIR/raw_*.json")):
    for v in json.load(open(f, encoding="utf-8")):
        k = v.get("id") or v.get("url")
        if k and k not in seen:
            seen.add(k); out.append(v)
json.dump(out, open("MEDIA_DIR/raw_results.json", "w", encoding="utf-8"))
print(f"{len(out)} unique videos")
EOF
```

That lands 40-50 unique videos — the headroom Phase 2 wants — without ever touching the timeout.
Adjust `--months` if the user specifies a time window.

## Phase 2: Score and rank

Use the bundled scoring script:

```bash
python "C:/Users/kenho/Projects/claude-mcp-skills-server/skills/yt-research-pipeline/scripts/score_and_report.py" \
  "MEDIA_DIR/raw_results.json" \
  --query "QUERY HERE" \
  --months 6 \
  --top 25 \
  --report "MEDIA_DIR/metadata.md"

# The script writes metadata_scored.json beside the report, so report to MEDIA_DIR,
# then move only the markdown to the run folder
mv "MEDIA_DIR/metadata.md" "OUTPUT_DIR/metadata.md"
```

This produces:
- `OUTPUT_DIR/metadata.md` — the structured credibility report (always kept, for reading at leisure)
- `MEDIA_DIR/metadata_scored.json` — sorted list with scores (used in Phase 4)

**How credibility scoring works** (explain this to the user if they ask):
- **View popularity (40%)** — log-scaled, so very popular videos rank well but don't completely dominate
- **Channel authority (30%)** — established channels with large subscriber bases
- **Engagement ratio (30%)** — views ÷ subscribers; content that resonated beyond the channel's usual audience

## Phase 3: Confirm with user

Show the scored list (the script prints a summary to terminal) and ask:

> "I found [N] videos ranked by credibility. Here are the top results — shall I load all of them into NotebookLM, or would you like to exclude any before I continue? (Processing [N] sources will take a few minutes.)"

This pause matters because NotebookLM source processing takes time and counts against account quotas. It's also a good chance for the user to spot obviously off-topic results.

## Phase 4: Set up NotebookLM notebook

Create the notebook and add YouTube URLs as sources. Always use `PYTHONUTF8=1` on Windows:

```bash
# Create notebook and make it current; save the notebook ID from output
PYTHONUTF8=1 notebooklm create "YouTube Research: QUERY" --use --json
```

Take URLs from `MEDIA_DIR/metadata_scored.json`, minus anything the user excluded in Phase 3. Do not use `score_and_report.py --urls-only` here, because it re-scores the raw file and would silently restore excluded videos.

```bash
python - <<'EOF'
import json
exclude = set()  # video IDs the user excluded in Phase 3
for v in json.load(open("MEDIA_DIR/metadata_scored.json", encoding="utf-8")):
    if v.get("id") not in exclude:
        print(v.get("webpage_url") or v.get("url") or f"https://www.youtube.com/watch?v={v['id']}")
EOF
# → one URL per line; add each with: PYTHONUTF8=1 notebooklm source add "URL" --json
```

Add URLs in a loop, capturing source IDs for the wait step. If any source add fails (invalid URL, geo-blocked), skip it and log a warning — don't abort the whole pipeline.

## Phase 5: Wait for sources, then generate artifacts

### Wait for source processing

Sources must be indexed before generation. Use a background subagent if the list is long (each source takes 30s–2min):

```bash
# For each source_id captured above:
PYTHONUTF8=1 notebooklm source wait SOURCE_ID --timeout 120
```

Or check in batch: `PYTHONUTF8=1 notebooklm source list --json` and wait until all status = `ready`.

### Generate artifacts

Generate in this order — from most reliable to least reliable:

**1. Briefing doc (always, fast and reliable):**
```bash
PYTHONUTF8=1 notebooklm generate report --format briefing-doc --wait --timeout 900 --json
PYTHONUTF8=1 notebooklm download report "OUTPUT_DIR/briefing.md"

# Last line of the briefing: where the media is. Run it again if you download the briefing again
printf '\n\nMedia folder: %s\n' "MEDIA_DIR" >> "OUTPUT_DIR/briefing.md"
```

**2. Podcast / audio overview (attempt, may fail due to rate limits):**
```bash
PYTHONUTF8=1 notebooklm generate audio "Focus on key findings and credibility of sources" --wait --timeout 1200 --json
PYTHONUTF8=1 notebooklm download audio "MEDIA_DIR/podcast.mp3"
```

**3. Infographic (attempt, may fail):**
```bash
PYTHONUTF8=1 notebooklm generate infographic --detail detailed --wait --timeout 900 --json
PYTHONUTF8=1 notebooklm download infographic "MEDIA_DIR/infographic.png"
```

If any artifact generation fails (rate limit, timeout, error), note its artifact ID, log the failure and continue — don't block the whole pipeline. The briefing doc is the most important output and is almost never rate-limited; audio and infographic quotas are the usual failures.

Retry a failed artifact in place rather than regenerating: `PYTHONUTF8=1 notebooklm artifact retry ARTIFACT_ID --wait`, then run its download command above (see the `notebooklm` tool for the rest of the CLI).

## Phase 6: Final output report

After all steps complete, tell the user what was produced with a clean summary:

```
Research pipeline complete for: "QUERY"

Output folder: OUTPUT_DIR/
  metadata.md      — Video credibility report (view + channel + engagement data)
  briefing.md      — NotebookLM analysis briefing document

Media folder: MEDIA_DIR/
  podcast.mp3      — Audio overview  [or: FAILED - rate limited, retry manually]
  infographic.png  — Visual summary  [or: FAILED - rate limited, retry manually]
  *.json           — Raw and scored search results

NotebookLM notebook: "YouTube Research: QUERY"
  Notebook ID: NOTEBOOK_ID
  Sources added: N/M videos (M skipped due to errors)
  You can continue chatting with the notebook: PYTHONUTF8=1 notebooklm use NOTEBOOK_ID

To retry a failed artifact:
  PYTHONUTF8=1 notebooklm use NOTEBOOK_ID
  PYTHONUTF8=1 notebooklm artifact retry ARTIFACT_ID --wait
```

## Folder naming

Both folders share one leaf name, so each is findable from the other:

```
yt-research-[sanitized-query]-[YYYYMMDD]/
```

Example: `yt-research-quantum-computing-20260312/`

- OUTPUT_DIR goes in the current working directory, or in a `~/Research/` folder if the user has one.
- MEDIA_DIR always goes in `~/NotebookLM-media/`, wherever the run folder is.

## Handling edge cases

| Situation | Action |
|-----------|--------|
| NotebookLM not authenticated, or `create` redirects to accounts.google.com | Stop; user runs `PYTHONUTF8=1 notebooklm login` in their own terminal (see prerequisite check) |
| YouTube search returns < 5 results | Warn user, suggest wider time window (--months 12) |
| `ERROR: Search timed out after 180 seconds.` | `--results` too high. Drop to 15 and add another query angle. Never raise it above 15 |
| Source add fails for a URL | Skip and log; proceed with the others |
| Source processing fails | Mark as failed in summary; exclude from generation |
| Artifact generation rate-limited | Log failure, include `artifact retry` command in summary |
| User wants fewer/more sources | Adjust `--top` in the scoring step |

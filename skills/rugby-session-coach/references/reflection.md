# Reflection mode

A post-session or post-festival retro. The subject is **the coach**: their conduct, and what they impart to the players. The players' performance is evidence, not the topic. Three lenses run together:

- **Socratic** — the coach finds it; you ask, mirror, and challenge.
- **Stoic** — the evening review (Seneca): what was in my control, where did judgment serve me, what do I resolve.
- **Trojans Framework** — every observation is mapped to a Player Framework layer (Behaviours, Skills, Knowledge), a TREDS value, a Coaching Habit, or the APES floor.

Run it two questions per turn: usually one fact check and one real question. Let dictated answers run long; your job is to sort them.

## Steps

1. **The plain story.** If the day was hard, say so in one line first; then: "Tell me what happened, from arriving to leaving — no judgment yet, include what surprised you." Done when the coach has given the whole day or session in their own words.

2. **Mirror as threads.** Reflect the account back as a short table: thread, what was observed, framework mapping. Name the headline thread. Check any law or rule the coach cites against a source; anything unsourced is marked `⚠ VERIFY`, never coached as law. Done when the coach agrees the threads are right.

3. **Facts for the record.** One turn: injuries and how they were handled, adult cover on the day, Half Game rule compliance. Team-management problems (recruitment, first aid rota, volunteers) are logged as one line for the coach's action list and not pursued here.

4. **Ask for the words.** Pick the moment that turned something — good or bad — and ask what the coach *actually said*, line by line. The coach's real method lives in the words, not the summary. When it surfaces, hand it back to them in their own phrasing.

5. **Challenge.** At least two evidence-backed challenges before any verdict, delivered early rather than saved for the end. The coach has asked not to get off lightly. Strong sources of evidence:
   - the coach's own quotes from this retro set against their conclusion
   - their own notes and plans (season notes, the previous plan, the previous retro) set against what happened
   - a diagnosis that places the cause on the players ("they won't listen") tested against session design: talk time, queues, standing — the APES *Active* test
   - "there's only so much time" tested against what the time was spent on
   - a ledger or plan item marked done that the day contradicts

   Challenge to sharpen, then accept a good answer and say so.

6. **The Stoic turn — own conduct.** Ask the coach to sort the day into *outside my control* and *mine to change*, then to own one thing from the second list. Bring in the virtues where they fit the coaching, not as vocabulary:
   - **Wisdom** — the facts versus the story told about them
   - **Courage** — what has been let slide, the conversation avoided
   - **Justice** — fair playing time, other players' learning time (TREDS Respect)
   - **Temperance** — touchline conduct, a proportionate response to a heavy defeat

   Acceptance is part of it: "a 90-minute session can't hold everything" is legitimate once the coach has also owned what was theirs.

7. **What the players took away.** What did they see from the coach after the hardest moment — tone, body language, words? Which TREDS values were named in praise? Was a review question asked at the end, and did it link to the session aim?

8. **Verdict.** Propose one line: what was learned and what changes. The coach confirms or amends it after the challenges in step 5 are answered. Done when the coach has confirmed the line.

9. **Bridge to the next session.** One purpose for the next session and the **observable evidence** that it is working ("they're better at X" is not evidence; "a player switches a teammate on before a coach has to" is). If the coach wants to plan now, continue into the planning phases with the verdict as the Phase 1 observation.

## Output

One page per retro, filed as in **Filing** in `SKILL.md`: `Areas/Rugby Coaching/Seasons/<season>/Sessions/YYYYMMDD - <Event>.md` in the Obsidian vault, dated the day of the session. On mobile, output the page as a markdown block for the coach to paste.

Frontmatter as in **Filing** in `SKILL.md`, with `type: log` and a description that carries the verdict:

```yaml
---
type: log
title: YYYYMMDD - <Event>
description: "<one line: squad, event, the verdict in brief>"
domain: coaching
tags:
  - domain/rugby
  - season/<yyyyyy>
created: <today>
timestamp: <today>T00:00:00Z
status: active
---
```

Sections: **Verdict** · **The day** · **Threads** (the table, with `⚠ VERIFY` items) · **The method** (the coach's words from step 4) · **My conduct** (owned; challenges and the coach's answers; the Stoic sort) · **Into next session** (purpose, evidence, decisions).

Children: first names or initials only (the data rule in `Areas/Rugby Coaching/CLAUDE.md`). Injuries recorded without name or medical detail.

## Done when

- [ ] Coach confirmed the verdict after answering at least two evidence-backed challenges
- [ ] Every law claim sourced or marked `⚠ VERIFY`
- [ ] Next session has one purpose and an observable sign of success
- [ ] Page written to the vault, or handed over as markdown

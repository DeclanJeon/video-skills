# Edit Repair and Episode Checks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox tracking.

**Goal:** Make post repair choices reproducible and catch unsupported changes in character knowledge without introducing new gates or forms.

**Architecture:** Keep post repairs in a conditionally linked picture-editor reference, with sound and QA owned by their existing roles. Reuse the existing P1 PLT and QA1 contracts for serialized episodes; change their instructions only for observed misses.

**Tech Stack:** Markdown crew skills and references; existing pre/post package checks.

**Spec:** User-approved chat design; for existing episode scope, see [approved design](../specs/2026-11-27-episode-handoff-motion-design.md) and [existing plan](2026-11-27-episode-handoff-motion.md), Task 1 only. Motion2MixamoRig installation is independent and does not register it as a production dependency.

## Global Constraints

Keep existing owners, writes and QA artifacts; no new gate, schema, registry change, rubric, private source copy, or root routing change. Preserve unrelated work; no automatic install from inside a skill and no tests that require private media or paid generation.

## Review Focus

- A repair cannot introduce material outside an approved source range or assume unverified handles.
- A trim cannot erase a required occurrence or an intentional performance pause.
- A missing story event cannot be substituted by a cover cut or audio cue.
- A character cannot act on information known only by the audience.
- An independent episode, or an intentional recap, does not require a new form or a redundancy fix.

### Task 1 — Post repair reference

- [ ] Baseline with existing post picture/sound/QA instructions: bad ambience seam with approved room tone; out-of-range alternative; hidden missing required handoff; unnecessary pause before a separate intentional pause. Score ownership, material bounds, retained required evidence, and exact recheck scope; preserve baseline outputs.
- [ ] If a gap is observed, create `video-postproduction-skills/picture-editor/references/edit-repair-playbook.md` and add one conditional link in `video-postproduction-skills/picture-editor/SKILL.md`. Each row maps symptom → candidate → guardrail → recheck. Return an existing `EditProposal` or a blocker, never write the ledger from the role.
- [ ] Rerun the same scenarios with the modified instructions in fresh contexts. Verify that evidence pins, affected ranges and phase ownership are unchanged and that the out-of-range alternative is rejected.

### Task 2 — Serial episode knowledge checks

- [ ] Reuse the existing baseline fixture in the approved episode plan, plus intentional recap and independent episodes. Score whether audience-only knowledge, the unsupported character line and the smallest correction are explained without forcing additional formats.
- [ ] Only for a reproduced miss, add the smallest conditional change to `video-preproduction-skills/story-writer/SKILL.md` or the QA1 authority `video-preproduction-skills/docs/design/04-qa1-audience-reaction.md`; keep PLT and QAR-1 formats, roles and R1–R8 intact.
- [ ] Repeat same-input comparisons in fresh contexts; run existing package checks where available and `git diff --check`. Report no-op decisions and actual evidence separately from visual/audio execution. Do not commit or push unrelated work.

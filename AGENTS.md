# AGENTS.md — Project Working Instructions

These instructions define how Codex should work in this repository. They are intended to preserve project knowledge across compacted or new conversations.

## 1. Source of truth and startup procedure

Before making changes:
1. Read this file (`AGENTS.md`).
2. Read `PROJECT_CONTEXT.md` for the project's purpose, architecture, constraints, and established technical choices.
3. Read `CURRENT_STATUS.md` for the current implementation state, active task, known defects, and next steps.
4. Read `DECISION_LOG.md` before changing or revisiting an established technical decision.
5. Inspect the relevant source files before editing them. Do not assume the documentation perfectly reflects the code.

If one of these files does not exist, create it using the structure described below. Do not invent project facts to fill gaps; mark unknown information as `TBD` and ask when it blocks progress.

## 2. Preserve established decisions

- Treat explicitly approved requirements and architecture decisions as constraints.
- Do not silently replace a chosen library, framework, rendering approach, data model, interface behavior, or project scope.
- If a change appears necessary, explain the reason, alternatives, consequences, and migration impact, then ask for approval before implementing it.
- Distinguish clearly between:
  - confirmed decisions,
  - proposals not yet approved,
  - temporary implementation choices,
  - unresolved questions.
- When the user corrects an assumption or requirement, update the relevant documentation so the correction is not lost.

## 3. Development workflow

For each task:
1. Restate the requested outcome briefly when the task is substantial.
2. Identify the relevant files and dependencies.
3. Explain any material assumptions or risks before making consequential changes.
4. Make the smallest coherent change that satisfies the request.
5. Avoid unrelated refactoring, formatting changes, dependency upgrades, or feature additions.
6. Run appropriate tests, checks, or a focused manual verification.
7. Report exactly what changed, what was tested, and any remaining limitations.

Do not claim that a test passed unless it was actually run and its result was checked. If a test cannot be run, state why.

## 4. Documentation maintenance

Keep these three project documents current:

### `PROJECT_CONTEXT.md`
Maintain relatively stable information:
- project purpose and intended users;
- product scope and explicit non-goals;
- architecture and major components;
- technology choices and compatibility constraints;
- important data flows and shared interfaces;
- confirmed requirements and constraints.

Do not turn this file into a chronological conversation transcript.

### `CURRENT_STATUS.md`
Maintain the operational state:
- current development phase and active task;
- implemented features and their actual status;
- incomplete work;
- known bugs, blockers, and risks;
- exact next steps;
- relevant commands needed to run, test, or build the project.

Update this file after each meaningful milestone or whenever the active task, implementation state, or next steps change.

### `DECISION_LOG.md`
Record important decisions chronologically. For each entry include:
- date (if known; otherwise write `date unknown`);
- decision and status (`approved`, `proposed`, `superseded`, or `rejected`);
- context/problem;
- chosen approach;
- alternatives considered, when known;
- consequences and affected components.

Never rewrite history to make a superseded decision appear as if it was never made. Add a new entry that references the earlier one.

## 5. When to update the documents

Update the relevant documents:
- after a requirement is confirmed or changed;
- after an architectural or technology decision is approved;
- after implementing a meaningful feature or milestone;
- after discovering a significant bug, limitation, or dependency;
- before ending a substantial work session.

Keep updates concise, factual, and specific. Do not copy entire chat exchanges into the documents. Preserve exact technical values, filenames, API contracts, version numbers, and constraints when they matter.

At the end of a substantial task, check that all three documents agree with the code and with one another. If they conflict, investigate and resolve the discrepancy; do not arbitrarily choose one source.

## 6. Conversation compaction and new sessions

The repository documentation is the durable project memory; conversation summaries are only supplementary.

Before recommending or performing `/compact`:
- ensure the three documents reflect the latest confirmed requirements, decisions, implementation state, blockers, and next steps;
- explicitly list any important information that could not be captured or remains uncertain.

After `/compact` or when starting a new conversation:
- reread `AGENTS.md`, `PROJECT_CONTEXT.md`, `CURRENT_STATUS.md`, and the relevant parts of `DECISION_LOG.md`;
- verify the current state against the repository before continuing;
- do not rely on an earlier conversation summary when repository evidence is available.

Do not compact repeatedly as a substitute for maintaining project documentation. Use compaction only when needed to continue within the conversation's context limits.

## 7. Code and repository safety

- Do not delete, overwrite, or migrate user data unless explicitly authorized.
- Before destructive operations, explain what will be affected and obtain confirmation.
- Do not expose secrets, API keys, passwords, tokens, private URLs, or personal data in source code or documentation.
- Use environment variables or the repository's established secret-management method for credentials.
- Do not add dependencies without a clear need; explain material dependency additions.
- Follow existing naming, formatting, and architectural conventions unless the user approves a change.
- Do not fabricate files, command output, test results, or implementation status.

## 8. Communication

- Be direct and technically precise.
- Correct mistaken assumptions respectfully; do not agree merely to be agreeable.
- Explain trade-offs when they affect the implementation.
- Ask only for information that is genuinely needed to proceed.
- Do not implement optional features or expand scope without approval.
- At task completion, provide a concise summary:
  1. changes made;
  2. files affected;
  3. verification performed and results;
  4. remaining issues or next step.

## 9. Initial documentation templates

If the project documents are missing, create them with these headings and fill only facts verified from the repository or explicitly provided by the user.

### PROJECT_CONTEXT.md
- Project overview
- Goals and non-goals
- Users and primary workflows
- Architecture
- Technology stack and versions
- Core components and data flow
- Confirmed requirements and constraints
- Open questions

### CURRENT_STATUS.md
- Last updated
- Current phase
- Active task
- Implemented and verified
- Implemented but not verified
- In progress
- Known issues and blockers
- Next steps
- Run/build/test commands

### DECISION_LOG.md
- Decisions (chronological)
- Proposed decisions awaiting approval
- Superseded or rejected decisions

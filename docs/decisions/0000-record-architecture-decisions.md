# 0000 - Record architecture decisions

- **Status:** accepted
- **Date:** (set when adopted)

## Context

We want a lightweight, durable record of *why* significant choices were made,
so that future contributors (human or agent) do not re-litigate settled
questions or accidentally undo deliberate decisions.

## Decision

Record each significant decision as a numbered Markdown file in
`docs/decisions/`, using this template. Decisions are append-only: to change
one, add a new record that supersedes it rather than editing the old one.

## Consequences

- Cheap to write, easy to grep.
- History of reasoning survives even as code changes.

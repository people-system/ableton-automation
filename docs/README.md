# Docs

How documentation is organized here:

| Folder       | Holds                                                          |
| ------------ | -------------------------------------------------------------- |
| `specs/`     | **Current** specifications and design docs. Things that are    |
|              | still true and being acted on.                                 |
| `decisions/` | Architecture Decision Records (ADRs). One file per decision,   |
|              | named `NNNN-short-title.md`. These are append-only history —   |
|              | supersede, don't edit.                                         |
| `archive/`   | Stale, superseded, or historical material. Old specs, dumped   |
|              | agent memory, abandoned plans. Nothing here is authoritative.  |

Rule of thumb: if it is no longer true but might matter later, move it to
`archive/`. If it is no longer true and never will, delete it.

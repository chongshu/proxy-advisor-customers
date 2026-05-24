# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Pending Tasks

See `TODO.md` in the repo root for the current task list. Check it at the start of each session and remind the user of open items.

## Code Style

- Do not add try/except blocks or error handling unless explicitly asked. Write straightforward code without defensive wrapping.
- Do not pad assignment operators with extra spaces to align `=` signs. Use a single space on each side (`x = 1`, not `x   = 1`).
- Define helper functions as nested private functions (prefixed with `_`) inside the function that uses them, rather than as module-level functions. Only promote to module level if reused elsewhere. 
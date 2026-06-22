# Phase 0 Baseline

## Canonical source

The canonical parser implementation is this standalone repository:

`C:/Users/walki/projects/naga-url-state/naga-url-state`

Codex skill copies under `C:/Users/walki/.codex/skills/...` are compatibility consumers, not the long-term source of truth.

## Baseline verified before Phase 1

- Standalone branch: `fix/red-tile-notation-r5`
- Standalone tests before packaging: `31 passed`
- Codex `naga-url-state` skill tests observed by subagent: `63 OK`
- Codex `task-naga-explain` skill tests observed by subagent: `91 OK` via `uv run --with mahjong --with numpy --with openai ...`

## Important merge requirements

Features present in the Codex skill implementation and now promoted into the canonical package:

- `turn_number`, `incoming_tile`, and `hand_before_action` action context fields
- candidate clarification details for ambiguous natural-language NAGA queries
- `riichi_status` and `decision_context.opponents_riichi`
- red tile canonical output: `r5m`, `r5p`, `r5s`

## Verification commands

```bash
cd /c/Users/walki/projects/naga-url-state/naga-url-state
python -m pytest -q
python -m unittest discover -s scripts
python -m pip install -e .
python -m naga_url_state.cli --help
naga-url-state --help
```

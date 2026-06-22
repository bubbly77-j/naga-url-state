# Phase 3+ Design: Strong-LLM-First Explanation Harness

## 0. Design premise

The target explainer model is assumed to be strong enough that overly narrow prompt rails can reduce output quality.  The harness should therefore behave less like a rigid prompt template and more like a well-instrumented workbench:

- give the model a correctly reconstructed board state;
- give it safe tools for additional calculation, retrieval, and self-checking;
- allow it to choose its own explanatory route;
- validate factual claims after generation;
- only hard-block claims that are mechanically checkable or known-dangerous.

The program owns facts and verification.  The LLM owns pedagogy, synthesis, and natural language.

## 1. Proposed architecture

```text
NAGA URL / Tenhou URL
  -> canonical naga-url-state package
  -> StatePacket v1
  -> analysis tools
       - tile/ukeire/shanten calculators
       - NAGA candidate summarizer
       - theory search / examples retrieval
       - ambiguity resolver
  -> strong LLM agent with tool access
       - inspect_state_packet
       - calculate_discards
       - search_theory
       - draft_explanation
       - self_check_claims
  -> validation gate
       - fact extraction
       - forbidden/unsafe claim checks
       - numeric consistency checks
       - repair loop, max 2
  -> final beginner-friendly explanation
```

## 2. Hard boundaries: what Python must own

These should not be left to free-form model reasoning:

1. **URL/state reconstruction**
   - parsing NAGA report HTML / Tenhou logs;
   - resolving round, actor, action index;
   - returning `ambiguous` when multiple actions match.

2. **Mechanical tile facts**
   - hand before/after action;
   - incoming tile;
   - visible discards/melds;
   - dora;
   - riichi declarations visible from the log;
   - red tile normalization (`r5m/r5p/r5s`).

3. **Numeric calculations**
   - shanten;
   - ukeire / remaining tiles;
   - candidate discard comparison;
   - furiten and visible-tile counts where supported.

4. **NAGA output interpretation guardrails**
   - NAGA bars/scores may be compared as model preference scores, not treated as EV-point gaps unless upstream proves that semantics;
   - NAGA candidate order/relative preference can be used, but the explanation must avoid inventing hidden metrics.

5. **Unknown information**
   - other players' concealed hands are unknown;
   - opponent tenpai / wait / yaku must not be asserted unless explicitly present in the log/result.

## 3. Soft boundaries: what the LLM should be free to do

The LLM should be allowed to:

- decide the order of explanation;
- choose beginner-friendly metaphors;
- compare multiple plausible strategic concepts;
- inspect additional tool outputs when it wants confidence;
- cite retrieved theory only when useful;
- decide whether to emphasize shape, speed, value, safety, or NAGA contrast;
- produce a concise or detailed answer based on user need.

The prompt should not force a fixed paragraph template unless the product surface specifically requires it.

## 4. Tool environment for the LLM

Recommended tools are intentionally high-level and read-only except for draft/validate operations:

### `inspect_state_packet(packet_id | json)`
Returns normalized board, target action, candidate actions, and ambiguity status.

### `calculate_candidate_discards(packet, candidates=None)`
Returns shanten/ukeire/shape features for candidate discards.  It should include provenance: exact hand used, visible tiles considered, and unsupported assumptions.

### `search_theory(query, context)`
Retrieves relevant theory snippets.  It should return source metadata and short excerpts, not force them into the final explanation.

### `validate_explanation(packet, explanation)`
Returns machine-checkable violations:

- mentions tile not in hand/visible context;
- unsupported numeric claim;
- unsupported hidden-hand/opponent-tenpai claim;
- NAGA-score-as-EV wording;
- ambiguous target treated as resolved;
- red tile notation mismatch.

### `repair_explanation(packet, explanation, violations)`
Optional helper; the LLM can repair in its own style, but the validator provides precise violation locations.

## 5. Minimal prompt contract

The system prompt should be short and permissive:

> You are explaining one mahjong decision to a beginner. Use the supplied tools whenever you need factual or numeric confidence. Do not invent hidden information. Do not treat NAGA preference scores as exact expected-value differences. If the target state is ambiguous, ask the user to choose from candidates. Prefer clear natural Japanese over rigid templates.

Then provide:

- the `StatePacket v1`;
- available tool descriptions;
- product tone guidance;
- validation consequences: factual violations will be checked and repaired.

Avoid long lists of mandatory sections unless evaluation proves they improve output.

## 6. Validation gate philosophy

Use validation as a safety net, not a creative straightjacket.

### Hard fail / repair

- target state is ambiguous but the answer proceeds as if resolved;
- numerical claims do not match tool output;
- claims about hidden opponent hands, waits, or tenpai are unsupported;
- NAGA bar/score is described as an EV-point gap;
- hand/tile facts contradict `StatePacket`.

### Warning only

- explanation lacks theory citation;
- explanation chooses a different pedagogical order;
- explanation is concise rather than exhaustive;
- model says “likely” for a strategic interpretation that is supported by visible facts but not mechanically provable.

### Pass-through

- style choices;
- analogies;
- high-level strategic framing;
- choosing not to discuss every candidate.

## 7. Repair loop

1. Generate draft with tools available.
2. Run validator.
3. If hard violations exist, send only the violations and relevant packet slices back to the model.
4. Allow at most 2 repairs.
5. If still failing, return a conservative explanation generated from structured facts only, and surface the failure internally.

The repair prompt should not re-specify the entire writing style; it should say what fact is wrong and ask the model to preserve the good parts.

## 8. Evaluation axes

Evaluate with a small golden set of NAGA URLs / Tenhou URLs:

1. **Target resolution**: correct action, or correct ambiguity question.
2. **Factuality**: no invalid hand/tile/hidden-info claims.
3. **Numeric integrity**: ukeire/shanten claims match calculators.
4. **NAGA semantics**: preference described without EV hallucination.
5. **Beginner usefulness**: user can understand why the discard is attractive.
6. **Strategic nuance**: avoids overconfident push/fold or tenpai assertions.
7. **Style freedom**: does not become sterile because of validation.

The last axis is important: a validator that improves factuality but destroys explanatory quality should be redesigned.

## 9. Implementation sequence after Phase 2

### Phase 3a: Validator prototype

- Add `validate_explanation(packet, text)` as a pure Python module.
- Start with regex + packet-derived checks.
- Include tests for known-dangerous phrases and numeric mismatch.

### Phase 3b: Tool-call sandbox

- Expose canonical state extraction, tile calculation, and theory search as a small CLI/tool layer.
- Make every tool return JSON with provenance.
- Keep tools read-only.

### Phase 3c: Agent harness

- Add a runner that gives the LLM the packet and tools.
- Let it decide which tools to call.
- Run validator after draft.

### Phase 3d: Evaluation set

- Store representative cases:
  - unambiguous discard;
  - ambiguous “南1局の4p切り” style query;
  - red-five hand;
  - opponent riichi visible;
  - NAGA candidate disagrees with actual discard;
  - Tenhou-only URL without NAGA candidates.

### Phase 3e: Product integration

- Add a CLI/API entrypoint that accepts URL + query + user level.
- Return final explanation plus optional debug bundle.

## 10. Open questions

- Should the model see full legacy output under `raw.legacy_output`, or only curated packet slices by default?
- How much theory retrieval should be automatic vs model-initiated?
- Should validation inspect only final prose, or require the model to emit an internal claim list first?
- Where should user-facing tone/preferences live: prompt, config, or separate product layer?
- Should failed validations be visible to the user or only logged?

## 11. Recommended stance

For the intended strong LLM, choose **free tool use + strict fact validation**.

Do not overfit the prompt into a fixed explanation template.  Give the model enough structured state and tools to reason well, then use the validator to catch the small set of claims that would be harmful if wrong.

# -*- coding: utf-8 -*-
"""Stable state packet contract for downstream explanation harnesses."""

from __future__ import annotations

from .naga_url_state import extract_url_state

STATE_PACKET_VERSION = "state_packet.v1"


def _status_for_output(output: dict) -> str:
    if output.get("error"):
        resolution = output.get("query_resolution") or {}
        if resolution.get("candidate_count", 0) or resolution.get("candidates"):
            return "ambiguous"
        return "error"
    return "ok"


def build_state_packet(output: dict) -> dict:
    """Wrap legacy extract_url_state output in a stable v1 packet.

    The packet intentionally preserves the full legacy payload under
    raw.legacy_output so callers can migrate gradually while the canonical
    parser remains the only source of truth.
    """
    game_state = output.get("game_state") or {}
    decision_context = output.get("decision_context") or {}
    query_resolution = output.get("query_resolution") or {}
    target = {
        "round": decision_context.get("round") or query_resolution.get("round") or game_state.get("round"),
        "player_code": decision_context.get("actor_code") or game_state.get("player_code"),
        "player_name": decision_context.get("actor_name") or game_state.get("player_name"),
        "player_ref": decision_context.get("actor_ref") or game_state.get("player_ref"),
        "action_index": decision_context.get("action_index") or query_resolution.get("action_index"),
        "raw_index": decision_context.get("raw_index"),
        "type": decision_context.get("type"),
        "tile": decision_context.get("tile") or game_state.get("incoming_tile"),
    }
    board = {
        "round": game_state.get("round"),
        "scores": game_state.get("scores"),
        "dora": game_state.get("dora"),
        "hand": game_state.get("hand"),
        "hand_tiles": game_state.get("hand_tiles"),
        "has_draws": game_state.get("has_draws"),
        "turn_number": game_state.get("turn_number"),
        "incoming_tile": game_state.get("incoming_tile"),
        "hand_before_action": game_state.get("hand_before_action"),
        "melds_display": game_state.get("melds_display"),
        "discards_display": game_state.get("discards_display"),
        "all_discards_display": game_state.get("all_discards_display"),
        "all_melds_display": game_state.get("all_melds_display"),
        "riichi_status": game_state.get("riichi_status"),
        "result": game_state.get("result"),
    }
    decision = {
        "actual_discard": decision_context.get("actual_discard"),
        "naga_candidates": decision_context.get("naga_candidates"),
        "naga_summary": decision_context.get("naga_summary"),
        "actual_reach": decision_context.get("actual_reach"),
        "reach_recommendation": decision_context.get("reach_recommendation"),
        "call_recommendation": decision_context.get("call_recommendation"),
        "call_recommendations": decision_context.get("call_recommendations"),
        "opponents_riichi": decision_context.get("opponents_riichi"),
    }
    packet = {
        "schema_version": STATE_PACKET_VERSION,
        "source": output.get("source"),
        "status": _status_for_output(output),
        "players": output.get("players"),
        "target": {k: v for k, v in target.items() if v is not None},
        "board": {k: v for k, v in board.items() if v is not None},
        "decision": {k: v for k, v in decision.items() if v is not None},
        "query_resolution": query_resolution or None,
        "replay": output.get("replay"),
        "raw": {"legacy_output": output},
    }
    return {k: v for k, v in packet.items() if v is not None}


def extract_state_packet(**kwargs) -> dict:
    return build_state_packet(extract_url_state(**kwargs))

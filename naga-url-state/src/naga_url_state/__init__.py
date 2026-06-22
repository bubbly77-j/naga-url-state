# -*- coding: utf-8 -*-
from . import naga_url_state as _impl
from . import naga_report_parser as _report
from .naga_url_state import build_parser, main
from .state_packet import STATE_PACKET_VERSION, build_state_packet, extract_state_packet
from .naga_report_parser import (
    is_naga_report_url,
    fetch_naga_report_bundle,
    parse_naga_report_bundle,
    parse_naga_report_html,
    list_rounds,
    list_naga_events,
    resolve_round_index,
    resolve_naga_query,
    extract_naga_decision_state,
    build_custom_haihu_url,
)
from .tenhou_parser import parse_tenhou_url, extract_game_state
from .tile_notation import format_tile_list, format_tile_text, format_meld_label, parse_tile_token


def extract_url_state(**kwargs):
    """Compatibility facade whose patchable fetch hook matches old tests.

    Historical tests patch ``naga_url_state.fetch_naga_report_bundle``.  The
    real implementation lives in ``naga_url_state.naga_url_state`` now, so copy
    the package-level hook into that module immediately before delegation.
    """
    _impl.fetch_naga_report_bundle = fetch_naga_report_bundle
    return _impl.extract_url_state(**kwargs)


__all__ = [
    "build_parser", "extract_url_state", "main",
    "STATE_PACKET_VERSION", "build_state_packet", "extract_state_packet",
    "is_naga_report_url", "fetch_naga_report_bundle", "parse_naga_report_bundle",
    "parse_naga_report_html", "list_rounds", "list_naga_events",
    "resolve_round_index", "resolve_naga_query", "extract_naga_decision_state",
    "build_custom_haihu_url", "parse_tenhou_url", "extract_game_state",
    "format_tile_list", "format_tile_text", "format_meld_label", "parse_tile_token",
]

# -*- coding: utf-8 -*-
import argparse
import json
import sys

from .naga_report_parser import (
    PLAYER_CODES,
    build_custom_haihu_url,
    build_player_directory,
    extract_naga_decision_state,
    fetch_naga_report_bundle,
    is_naga_report_url,
    list_naga_events,
    list_rounds,
    resolve_naga_query,
    resolve_round_index,
)
from .tenhou_parser import extract_game_state, parse_tenhou_url
from .tile_notation import format_meld_label, format_tile_list, parse_tile_token


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--player", type=int, default=0)
    parser.add_argument("--kyoku", type=int, default=0)
    parser.add_argument("--round", dest="round_spec")
    parser.add_argument("--action", type=int)
    parser.add_argument("--query")
    parser.add_argument("--list-events", action="store_true")
    return parser


def _extract_player_names(bundle: dict | None) -> list[str] | None:
    if not bundle:
        return None
    player_info = bundle.get("player_info")
    if not isinstance(player_info, dict):
        return None
    names = player_info.get("name")
    if not isinstance(names, list) or len(names) != 4:
        return None
    if not all(isinstance(name, str) for name in names):
        return None
    return list(names)


def _format_melds_for_display(melds: list[dict]) -> list[str]:
    labels = []
    for meld in melds:
        label = format_meld_label(meld.get("type", ""), meld.get("tiles_text", []))
        if label:
            labels.append(label)
    return labels


def _format_discards_for_display(discards: list[dict]) -> list[str]:
    labels = []
    for discard in discards:
        name = discard.get("name")
        if not name:
            continue
        suffix = "*" if discard.get("riichi") else ("'" if discard.get("tsumogiri") else "")
        labels.append(f"{name}{suffix}")
    return labels


def _same_tile_name(left: str, right: str) -> bool:
    left_token = parse_tile_token(left)
    right_token = parse_tile_token(right)
    if left_token is None or right_token is None:
        return left == right
    return (
        left_token.suit == right_token.suit
        and left_token.rank == right_token.rank
        and left_token.honor == right_token.honor
        and left_token.red == right_token.red
        and left_token.facedown == right_token.facedown
    )


def _remove_one_tile_name(hand_names: list[str], tile_name: str | None) -> list[str]:
    if not tile_name:
        return list(hand_names)

    removed = False
    remaining: list[str] = []
    for name in hand_names:
        if not removed and _same_tile_name(name, tile_name):
            removed = True
            continue
        remaining.append(name)
    return remaining if removed else list(hand_names)


def _build_action_hand_fields(state: dict, decision_context: dict | None) -> dict:
    if not decision_context:
        return {}

    hand_names = list(state.get("hand_names", []))
    incoming_tile = decision_context.get("tile")
    fields: dict[str, object] = {
        "turn_number": len(state.get("player_discards", [])) + 1,
        "incoming_tile": incoming_tile,
    }
    if decision_context.get("type") == "tsumo" and incoming_tile and hand_names:
        fields["hand_before_action"] = format_tile_list(
            _remove_one_tile_name(hand_names, incoming_tile)
        )
    return fields


def _build_list_events_output(
    pred: list[list[dict]],
    *,
    round_spec: str | None,
    player_names: list[str] | None,
    player_directory: list[dict] | None,
) -> dict:
    notable_types = {
        "chi",
        "pon",
        "daiminkan",
        "ankan",
        "kakan",
        "reach",
        "reach_accepted",
        "dora",
    }
    rounds = list_rounds(pred)
    if round_spec:
        target_index = resolve_round_index(pred, round_spec)
        rounds = [rounds[target_index]]

    output = {"source": "naga_report", "rounds": []}
    for round_info in rounds:
        kyoku = pred[round_info["kyoku_index"]]
        events = [
            event
            for event in list_naga_events(kyoku, player_names=player_names)
            if event["can_analyze"] or event["type"] in notable_types
        ]
        event_items = []
        for event in events:
            event_items.append(
                {
                    "summary": event["summary"],
                    "action_index": event["action_index"],
                    "raw_index": event["raw_index"],
                    "type": event["type"],
                    "actor": event.get("actor_ref") or event["actor_label"],
                    "actor_code": event.get("actor_code"),
                    "actor_name": event.get("actor_name"),
                    "actor_ref": event.get("actor_ref"),
                    "tile": event.get("tile"),
                    "actual_discard": event.get("actual_discard"),
                    "naga_summary": event.get("naga_summary"),
                    "naga_candidates": event.get("naga_candidates"),
                    "actual_reach": event.get("actual_reach"),
                    "reach_recommendation": event.get("reach_recommendation"),
                    "call_kind": event.get("call_kind"),
                    "call_label": event.get("call_label"),
                    "call_recommendation": event.get("call_recommendation"),
                    "call_recommendations": event.get("call_recommendations"),
                }
            )
        output["rounds"].append(
            {
                **round_info,
                "event_count": len(event_items),
                "how_to_read": "summary を見て候補を選び、必要なら action_index を使って盤面を復元する",
                "events": event_items,
            }
        )
    if player_directory is not None:
        output["players"] = player_directory
    return output


def _format_game_state(
    state: dict,
    *,
    fallback_player_index: int,
    decision_context: dict | None = None,
) -> dict:
    hand_count = sum(state["hand_34"])
    round_info = state["round_info"]
    round_str = f"{round_info['wind']}{round_info['round_number']}局{round_info['honba']}本場"
    player_names = state["player_names"]

    player_index = decision_context["actor"] if decision_context else fallback_player_index

    # 全プレイヤーの河・鳴きをプレイヤー参照をキーにして整形する
    all_discards: dict[str, list[str]] = {}
    all_melds: dict[str, list[str]] = {}
    for seat, code in enumerate(PLAYER_CODES):
        ref = f"{code}({player_names[seat]})"
        all_discards[ref] = list(state["all_player_discards"].get(str(seat), []))
        all_melds[ref] = _format_melds_for_display(state["all_player_melds"].get(str(seat), []))

    return {
        "round": round_str,
        "scores": state["scores"],
        "dora": format_tile_list(state["dora_tiles"]),
        "player_code": decision_context.get("actor_code") if decision_context else None,
        "player_name": player_names[player_index],
        "player_ref": decision_context.get("actor_ref") if decision_context else None,
        "hand": format_tile_list(state["hand_names"]),
        "hand_tiles": hand_count,
        "has_draws": state["has_draws"],
        "melds": state["player_melds"],
        "melds_display": _format_melds_for_display(state["player_melds"]),
        "discards": state["player_discards"],
        "discards_display": _format_discards_for_display(state["player_discards"]),
        "all_discards_display": all_discards,
        "all_melds_display": all_melds,
        "display_legend": {
            "discard_suffix": "' = ツモ切り / * = リーチ宣言牌",
            "scores_order": "seat0(東家起算)〜seat3 の順。局が進むと親が変わる",
            "all_discards_display": "このターン時点での各プレイヤーの捨て牌。左が古い",
            "all_melds_display": "このターン時点での各プレイヤーの副露。空リストは鳴きなし",
        },
        "result": state["result"],
        "riichi_status": state.get("riichi_status", {
            str(seat): {"declared": False, "declared_turn": None, "declared_tile": None}
            for seat in range(4)
        }),
        **_build_action_hand_fields(state, decision_context),
    }


def extract_url_state(
    *,
    url: str,
    player: int = 0,
    kyoku: int = 0,
    round_spec: str | None = None,
    action: int | None = None,
    query: str | None = None,
    list_events: bool = False,
) -> dict:
    bundle = None
    decision_context = None
    player_names = None
    player_directory = None
    query_resolution = None

    if is_naga_report_url(url):
        bundle = fetch_naga_report_bundle(url)
        pred = bundle["pred"]
        player_names = _extract_player_names(bundle)
        player_directory = build_player_directory(player_names)

        if list_events:
            return _build_list_events_output(
                pred,
                round_spec=round_spec,
                player_names=player_names,
                player_directory=player_directory,
            )

        if query:
            query_resolution = resolve_naga_query(pred, query, player_names=player_names)
            if not query_resolution["resolved"]:
                error = {
                    "error": query_resolution["message"],
                    "query_resolution": query_resolution,
                }
                if player_directory is not None:
                    error["players"] = player_directory
                return error
            round_spec = query_resolution["round"]
            action = query_resolution["action_index"]

        if not round_spec:
            available = [round_info["round"] for round_info in list_rounds(pred)]
            raise ValueError("NAGA URL では --round が必要です。候補: " + ", ".join(available))
        if action is None:
            event_summary = list_naga_events(
                pred[resolve_round_index(pred, round_spec)],
                player_names=player_names,
            )
            raise ValueError(
                "NAGA URL では --action が必要です。--list-events で候補を確認できます。"
                f" 対象ラウンド: {event_summary}"
            )

        state, decision_context = extract_naga_decision_state(
            pred,
            round_spec,
            action,
            player_names=player_names,
        )
        if player_names is not None:
            state["player_names"] = list(player_names)
        if decision_context is not None and player_directory is not None:
            actor = decision_context["actor"]
            decision_context["actor_code"] = player_directory[actor]["code"]
            decision_context["actor_name"] = player_directory[actor]["name"]
            decision_context["actor_ref"] = player_directory[actor]["label"]
            decision_context["actor_alias"] = player_directory[actor]["alias"]
        source = "naga_report"
        fallback_player = decision_context["actor"] if decision_context else player
    else:
        state = extract_game_state(parse_tenhou_url(url), kyoku_index=kyoku, player_index=player)
        source = "tenhou_url"
        fallback_player = player

    output = {
        "source": source,
        "game_state": _format_game_state(
            state,
            fallback_player_index=fallback_player,
            decision_context=decision_context,
        ),
    }
    if player_directory is not None:
        output["players"] = player_directory
    if decision_context is not None:
        output["decision_context"] = decision_context
        if query_resolution is not None:
            output["query_resolution"] = query_resolution
        if bundle is not None:
            focus_seat = decision_context["actor"]
            replay_mode = "target_only" if player_names is not None else "masked"
            try:
                output["replay"] = {
                    "source": "custom_haihu",
                    "scope": "round",
                    "display_name_mode": replay_mode,
                    "focus_player": (
                        player_directory[focus_seat]
                        if player_directory is not None
                        else None
                    ),
                    "tenhou_url": build_custom_haihu_url(
                        bundle.get("custom_haihu", []),
                        player_names=player_names,
                        focus_seat=focus_seat,
                        display_mode=replay_mode,
                        round_index=decision_context["kyoku_index"],
                        title=f"NAGA {decision_context['round']}",
                    ),
                }
            except ValueError:
                pass
    return output


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        output = extract_url_state(
            url=args.url,
            player=args.player,
            kyoku=args.kyoku,
            round_spec=args.round_spec,
            action=args.action,
            query=args.query,
            list_events=args.list_events,
        )
        exit_code = 1 if output.get("error") else 0
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return exit_code
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())

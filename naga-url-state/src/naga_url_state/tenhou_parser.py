# -*- coding: utf-8 -*-
import json
from urllib.parse import unquote, urlparse

from .tile_constants import TILE_NAMES


AKA_TILE_IDS = {16: "r5m", 52: "r5p", 88: "r5s"}
_NAGA_AKA_IDS = {51: "r5m", 52: "r5p", 53: "r5s"}
_NAGA_AKA_TYPES = {51: 4, 52: 13, 53: 22}
_NAGA_VALID_IDS = (
    frozenset(range(11, 20))
    | frozenset(range(21, 30))
    | frozenset(range(31, 40))
    | frozenset(range(41, 48))
    | frozenset({51, 52, 53})
)
HONOR_NAMES = ["東", "南", "西", "北", "白", "發", "中"]
ROUND_WINDS = {0: "東", 1: "南", 2: "西", 3: "北"}


def _detect_tile_format(kyoku: list) -> str:
    """Detect tile ID format from a log entry.

    NAGA's tenhou.net/6 export uses: 11-19 man, 21-29 pin, 31-39 sou,
    41-47 honors, 51-53 red fives.  Standard 136-format uses 0-135.
    Since NAGA valid IDs total 37 unique values but starting hands need
    52 unique tiles in 136-format, checking hands is sufficient.
    """
    for seat in range(4):
        for tile_id in kyoku[4 + seat * 3]:
            if tile_id not in _NAGA_VALID_IDS:
                return "136"
    return "naga"


def _naga_tile_id_to_type(tile_id: int) -> int:
    if tile_id in _NAGA_AKA_TYPES:
        return _NAGA_AKA_TYPES[tile_id]
    if 11 <= tile_id <= 19:
        return tile_id - 11
    if 21 <= tile_id <= 29:
        return tile_id - 12
    if 31 <= tile_id <= 39:
        return tile_id - 13
    if 41 <= tile_id <= 47:
        return tile_id - 14
    raise ValueError(f"Invalid NAGA tile id: {tile_id}")


def parse_tenhou_url(url: str) -> dict:
    parsed = urlparse(url)
    fragment = parsed.fragment
    if "json=" not in fragment:
        raise ValueError("URL fragment does not contain json= payload")
    encoded_json = fragment.split("json=", 1)[1].split("&", 1)[0]
    payload = json.loads(unquote(encoded_json))
    return {
        "title": payload.get("title"),
        "name": payload.get("name"),
        "rule": payload.get("rule"),
        "log": payload.get("log"),
    }


def _resolve_player_names(names: object) -> list[str]:
    if isinstance(names, list) and len(names) == 4 and all(isinstance(name, str) for name in names):
        return list(names)
    return [f"seat{seat}" for seat in range(4)]


def tile_id_to_type(tile_id: int, tile_format: str) -> int:
    if tile_format == "naga":
        return _naga_tile_id_to_type(tile_id)
    return tile_id // 4


def tile_id_to_name(tile_id: int, tile_format: str, aka: bool = True) -> str:
    aka_map = _NAGA_AKA_IDS if tile_format == "naga" else AKA_TILE_IDS
    if aka and tile_id in aka_map:
        return aka_map[tile_id]

    tile_type = tile_id_to_type(tile_id, tile_format)
    if 0 <= tile_type <= 26:
        number = (tile_type % 9) + 1
        suit = ("m", "p", "s")[tile_type // 9]
        return f"{number}{suit}"
    if 27 <= tile_type <= 33:
        return HONOR_NAMES[tile_type - 27]
    raise ValueError(f"Invalid tile id: {tile_id}")


def tile_ids_to_34_array(tile_ids: list, tile_format: str) -> list:
    counts = [0] * 34
    for tile_id in tile_ids:
        counts[tile_id_to_type(tile_id, tile_format)] += 1
    return counts


def _indicator_type_to_dora_type(indicator_type: int) -> int:
    if 0 <= indicator_type <= 26:
        return ((indicator_type % 9) + 1) % 9 + (indicator_type // 9) * 9
    if 27 <= indicator_type <= 30:
        return (indicator_type - 27 + 1) % 4 + 27
    if 31 <= indicator_type <= 33:
        return (indicator_type - 31 + 1) % 3 + 31
    raise ValueError(f"Invalid indicator tile type: {indicator_type}")


def _sort_tile_ids(tile_ids: list[int], tile_format: str) -> list[int]:
    return sorted(tile_ids, key=lambda tile_id: (tile_id_to_type(tile_id, tile_format), tile_id))


def _add_visible_tiles(visible_tiles_34: list[int], tile_ids: list[int], tile_format: str) -> None:
    for tile_id in tile_ids:
        visible_tiles_34[tile_id_to_type(tile_id, tile_format)] += 1


def _remove_tiles_from_hand(hand: list[int], tile_ids: list[int], tile_format: str) -> list[int]:
    remaining = list(hand)
    for tile_id in tile_ids:
        try:
            remaining.remove(tile_id)
            continue
        except ValueError:
            pass

        for index, current_tile in enumerate(remaining):
            if tile_id_to_type(current_tile, tile_format) == tile_id_to_type(tile_id, tile_format):
                remaining.pop(index)
                break
        else:
            raise ValueError(
                f"Tile {tile_id_to_name(tile_id, tile_format)}({tile_id}) is not in hand {remaining}"
            )
    return remaining


def _call_operator_index(call: str) -> int:
    for index, char in enumerate(call):
        if char.isalpha():
            return index
    raise ValueError(f"Call string does not contain an operator: {call}")


def _call_operator(call: str) -> str:
    return call[_call_operator_index(call)]


def _call_type(call: str) -> str:
    operator = _call_operator(call)
    mapping = {
        "c": "chi",
        "p": "pon",
        "m": "minkan",
        "a": "ankan",
        "k": "kakan",
        "f": "kita",
    }
    if operator not in mapping:
        raise ValueError(f"Unsupported call operator '{operator}' in {call}")
    return mapping[operator]


def _extract_call_tiles(call: str) -> list[int]:
    operator_index = _call_operator_index(call)
    ordered_digits = f"{call[operator_index + 1:]}{call[:operator_index]}"
    if len(ordered_digits) % 2 != 0:
        raise ValueError(f"Invalid call string: {call}")
    return [int(ordered_digits[index : index + 2]) for index in range(0, len(ordered_digits), 2)]


def _call_source_seat(caller: int, call: str) -> int | None:
    call_type = _call_type(call)
    if call_type in {"ankan", "kakan", "kita"}:
        return None

    operator_index = _call_operator_index(call)
    if operator_index == 0:
        return (caller - 1) % 4
    if operator_index == 2:
        return (caller + 2) % 4
    if operator_index in {4, 6}:
        return (caller + 1) % 4
    raise ValueError(f"Unsupported call direction in {call}")


def _called_tile_id(call: str) -> int:
    return _extract_call_tiles(call)[0]


def _build_meld_entry(seat: int, call: str, tile_format: str) -> dict:
    call_tiles = _extract_call_tiles(call)
    source_seat = _call_source_seat(seat, call)
    return {
        "type": _call_type(call),
        "tiles": call_tiles,
        "tiles_text": [tile_id_to_name(tile_id, tile_format) for tile_id in call_tiles],
        "called_tile": call_tiles[0],
        "called_tile_text": tile_id_to_name(call_tiles[0], tile_format),
        "source_seat": source_seat,
        "raw": call,
    }


def _mark_called_discard(
    player_states: list[dict],
    source_seat: int | None,
    caller: int,
    call: str,
    tile_format: str,
) -> None:
    if source_seat is None or not player_states[source_seat]["discards"]:
        return

    called_tile = _called_tile_id(call)
    discard_entry = player_states[source_seat]["discards"][-1]
    if discard_entry["tile_type"] != tile_id_to_type(called_tile, tile_format):
        return
    discard_entry["called_by"] = caller
    discard_entry["called_with"] = call


def _discard_label(entry: dict) -> str:
    label = entry["name"]
    if entry["riichi"]:
        label += "*"
    elif entry["tsumogiri"]:
        label += "'"
    return label


def _apply_draw(
    player_states: list[dict],
    seat: int,
    tile_id: int,
    player_index: int,
    visible_tiles_34: list[int],
    tile_format: str,
) -> None:
    player_states[seat]["concealed_hand"].append(tile_id)
    player_states[seat]["last_draw"] = tile_id
    if seat == player_index:
        _add_visible_tiles(visible_tiles_34, [tile_id], tile_format)


def _apply_open_call(
    player_states: list[dict],
    seat: int,
    call: str,
    player_index: int,
    visible_tiles_34: list[int],
    tile_format: str,
) -> str:
    meld_entry = _build_meld_entry(seat, call, tile_format)
    own_tiles = meld_entry["tiles"][1:]
    player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
        player_states[seat]["concealed_hand"], own_tiles, tile_format
    )
    player_states[seat]["melds"].append(meld_entry)
    player_states[seat]["last_draw"] = None

    if seat != player_index:
        _add_visible_tiles(visible_tiles_34, own_tiles, tile_format)

    _mark_called_discard(player_states, meld_entry["source_seat"], seat, call, tile_format)
    return meld_entry["type"]


def _upgrade_kakan(player_states: list[dict], seat: int, meld_entry: dict, tile_format: str) -> None:
    meld_type = tile_id_to_type(meld_entry["called_tile"], tile_format)
    for meld in reversed(player_states[seat]["melds"]):
        if meld["type"] != "pon":
            continue
        if all(tile_id_to_type(tile_id, tile_format) == meld_type for tile_id in meld["tiles"]):
            meld.update(meld_entry)
            return
    player_states[seat]["melds"].append(meld_entry)


def _apply_closed_call(
    player_states: list[dict],
    seat: int,
    call: str,
    player_index: int,
    visible_tiles_34: list[int],
    tile_format: str,
) -> str:
    meld_entry = _build_meld_entry(seat, call, tile_format)
    call_type = meld_entry["type"]

    if call_type == "ankan":
        remove_tiles = meld_entry["tiles"]
        player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
            player_states[seat]["concealed_hand"], remove_tiles, tile_format
        )
        player_states[seat]["melds"].append(meld_entry)
        if seat != player_index:
            _add_visible_tiles(visible_tiles_34, remove_tiles, tile_format)
    elif call_type == "kakan":
        added_tile = meld_entry["called_tile"]
        player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
            player_states[seat]["concealed_hand"], [added_tile], tile_format
        )
        _upgrade_kakan(player_states, seat, meld_entry, tile_format)
        if seat != player_index:
            _add_visible_tiles(visible_tiles_34, [added_tile], tile_format)
    elif call_type == "kita":
        added_tile = meld_entry["called_tile"]
        player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
            player_states[seat]["concealed_hand"], [added_tile], tile_format
        )
        player_states[seat]["melds"].append(meld_entry)
        if seat != player_index:
            _add_visible_tiles(visible_tiles_34, [added_tile], tile_format)
    else:
        raise ValueError(f"Unsupported closed call type: {call_type}")

    player_states[seat]["last_draw"] = None
    return call_type


def _resolve_discard_tile(player_state: dict, discard_entry: int) -> tuple[int, bool]:
    if discard_entry == 60:
        if player_state["last_draw"] is None:
            raise ValueError("Found tsumogiri marker without a stored draw")
        return player_state["last_draw"], True
    return discard_entry, False


def _apply_discard(
    player_states: list[dict],
    seat: int,
    discard_entry: int,
    player_index: int,
    visible_tiles_34: list[int],
    tile_format: str,
    riichi: bool = False,
) -> int:
    tile_id, tsumogiri = _resolve_discard_tile(player_states[seat], discard_entry)
    player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
        player_states[seat]["concealed_hand"], [tile_id], tile_format
    )

    discard_info = {
        "tile": tile_id,
        "tile_type": tile_id_to_type(tile_id, tile_format),
        "name": tile_id_to_name(tile_id, tile_format),
        "tsumogiri": tsumogiri,
        "riichi": riichi,
        "called_by": None,
        "called_with": None,
    }
    discard_info["label"] = _discard_label(discard_info)
    player_states[seat]["discards"].append(discard_info)
    player_states[seat]["last_draw"] = None

    if seat != player_index:
        _add_visible_tiles(visible_tiles_34, [tile_id], tile_format)
    return tile_id


def _extract_result(kyoku: list) -> list | None:
    result_index = 4 + 4 * 3
    if len(kyoku) <= result_index:
        return None
    result = kyoku[result_index]
    if isinstance(result, list) and result and isinstance(result[0], str):
        return result
    return None


def _find_interrupting_caller(
    current_seat: int,
    discarded_tile: int,
    draws_by_seat: list[list],
    indices: list[int],
    tile_format: str,
) -> int | None:
    discarded_type = tile_id_to_type(discarded_tile, tile_format)
    for seat in range(4):
        if seat == current_seat or indices[seat] >= len(draws_by_seat[seat]):
            continue
        draw_entry = draws_by_seat[seat][indices[seat]]
        if not isinstance(draw_entry, str):
            continue
        if _call_type(draw_entry) not in {"pon", "minkan"}:
            continue
        if tile_id_to_type(_called_tile_id(draw_entry), tile_format) != discarded_type:
            continue
        if _call_source_seat(seat, draw_entry) == current_seat:
            return seat
    return None


def _simulate_round(kyoku: list, player_index: int, tile_format: str) -> tuple[list[dict], list[int], dict[int, dict]]:
    player_states = []
    for seat in range(4):
        hand_index = 4 + seat * 3
        player_states.append(
            {
                "concealed_hand": list(kyoku[hand_index]),
                "melds": [],
                "discards": [],
                "last_draw": None,
            }
        )
    # リーチ状態を seat ごとに追跡する
    riichi_status: dict[int, dict] = {
        seat: {"declared": False, "declared_turn": None, "declared_tile": None}
        for seat in range(4)
    }

    visible_tiles_34 = [0] * 34
    _add_visible_tiles(visible_tiles_34, list(kyoku[2]), tile_format)
    _add_visible_tiles(visible_tiles_34, player_states[player_index]["concealed_hand"], tile_format)

    draws_by_seat = [kyoku[5 + seat * 3] for seat in range(4)]
    discards_by_seat = [kyoku[6 + seat * 3] for seat in range(4)]
    indices = [0, 0, 0, 0]
    current_seat = kyoku[0][0] % 4

    while True:
        keep_current_seat = False
        if indices[current_seat] >= len(draws_by_seat[current_seat]):
            break

        draw_entry = draws_by_seat[current_seat][indices[current_seat]]
        if isinstance(draw_entry, str):
            call_type = _apply_open_call(
                player_states, current_seat, draw_entry, player_index, visible_tiles_34, tile_format
            )
            keep_current_seat = call_type == "minkan"
        elif draw_entry == 0:
            indices[current_seat] += 1
            continue
        else:
            _apply_draw(
                player_states, current_seat, draw_entry, player_index, visible_tiles_34, tile_format
            )

        if indices[current_seat] >= len(discards_by_seat[current_seat]):
            indices[current_seat] += 1
            if indices[current_seat] >= len(draws_by_seat[current_seat]):
                break
            continue

        discard_entry = discards_by_seat[current_seat][indices[current_seat]]
        discarded_tile = None
        if isinstance(discard_entry, str):
            if discard_entry.startswith("r"):
                discard_value = int(discard_entry[1:])
                discarded_tile = _apply_discard(
                    player_states,
                    current_seat,
                    discard_value,
                    player_index,
                    visible_tiles_34,
                    tile_format,
                    riichi=True,
                )
                # リーチ宣言牌を記録する（まだ declared_turn は discards 追加後の長さ）
                if not riichi_status[current_seat]["declared"]:
                    riichi_tile_entry = player_states[current_seat]["discards"][-1] if player_states[current_seat]["discards"] else None
                    riichi_status[current_seat] = {
                        "declared": True,
                        "declared_turn": len(player_states[current_seat]["discards"]),
                        "declared_tile": riichi_tile_entry["name"] if riichi_tile_entry else None,
                    }
            else:
                call_type = _apply_closed_call(
                    player_states, current_seat, discard_entry, player_index, visible_tiles_34, tile_format
                )
                keep_current_seat = call_type in {"ankan", "kakan", "kita"}
        elif discard_entry == 0:
            keep_current_seat = True
        else:
            discarded_tile = _apply_discard(
                player_states,
                current_seat,
                discard_entry,
                player_index,
                visible_tiles_34,
                tile_format,
            )

        indices[current_seat] += 1

        if discarded_tile is not None:
            interrupting_caller = _find_interrupting_caller(
                current_seat, discarded_tile, draws_by_seat, indices, tile_format
            )
            if interrupting_caller is not None:
                current_seat = interrupting_caller
                keep_current_seat = True

        if not keep_current_seat:
            current_seat = (current_seat + 1) % 4

    return player_states, visible_tiles_34, riichi_status


def extract_game_state(data: dict, kyoku_index: int = 0, player_index: int = 0) -> dict:
    kyoku = data["log"][kyoku_index]
    tile_format = _detect_tile_format(kyoku)
    round_wind_raw, honba, riichi_sticks = kyoku[0]
    wind_index = round_wind_raw // 4
    round_number = round_wind_raw % 4 + 1
    scores = kyoku[1]
    dora_indicators = kyoku[2]

    player_states, visible_tiles_34, riichi_status = _simulate_round(kyoku, player_index, tile_format)
    player_state = player_states[player_index]
    concealed_hand = _sort_tile_ids(player_state["concealed_hand"], tile_format)
    hand_34 = tile_ids_to_34_array(concealed_hand, tile_format)
    hand_names = [tile_id_to_name(tile_id, tile_format) for tile_id in concealed_hand]

    dora_tiles = []
    for indicator_id in dora_indicators:
        indicator_type = tile_id_to_type(indicator_id, tile_format)
        dora_type = _indicator_type_to_dora_type(indicator_type)
        dora_tiles.append(TILE_NAMES[dora_type])

    current_hand_count = sum(hand_34)
    result = _extract_result(kyoku)

    return {
        "hand": concealed_hand,
        "hand_34": hand_34,
        "hand_names": hand_names,
        "dora_indicators": list(dora_indicators),
        "dora_tiles": dora_tiles,
        "player_melds": player_state["melds"],
        "player_discards": player_state["discards"],
        "all_player_discards": {
            str(seat): [entry["label"] for entry in state["discards"]]
            for seat, state in enumerate(player_states)
        },
        "all_player_melds": {
            str(seat): state["melds"] for seat, state in enumerate(player_states)
        },
        "all_players_hands": {
            str(seat): _sort_tile_ids(state["concealed_hand"], tile_format)
            for seat, state in enumerate(player_states)
        },
        "visible_tiles_34": visible_tiles_34,
        "round_info": {
            "wind": ROUND_WINDS.get(wind_index, str(wind_index)),
            "round_number": round_number,
            "honba": honba,
            "riichi_sticks": riichi_sticks,
        },
        "scores": list(scores),
        "player_names": _resolve_player_names(data.get("name")),
        "has_draws": current_hand_count % 3 == 2,
        "result": result,
        "riichi_status": {str(seat): info for seat, info in riichi_status.items()},
    }

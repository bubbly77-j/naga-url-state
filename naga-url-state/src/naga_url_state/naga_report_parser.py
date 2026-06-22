# -*- coding: utf-8 -*-
import ast
import json
import re
import socket
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from .tile_constants import TILE_NAMES
from .tile_notation import format_tile_list, parse_tile_token


HONOR_CODE_TO_ID = {
    "E": 41,
    "S": 42,
    "W": 43,
    "N": 44,
    "P": 45,
    "F": 46,
    "C": 47,
}
HONOR_ID_TO_NAME = {
    41: "東",
    42: "南",
    43: "西",
    44: "北",
    45: "白",
    46: "發",
    47: "中",
}
ROUND_WIND_TEXT = {"E": "東", "S": "南", "W": "西", "N": "北"}
ROUND_WIND_BASE = {"E": 0, "S": 4, "W": 8, "N": 12}
ACTIONABLE_TYPES = {"tsumo", "chi", "pon"}
PLAYER_CODES = ["A", "B", "C", "D"]
PLAYER_DISPLAY_MODES = {"real", "target_only", "masked"}
HURO_ACTIONS = {
    0: ("pass", "スルー"),
    1: ("chi", "チー(1)"),
    2: ("chi", "チー(2)"),
    3: ("chi", "チー(3)"),
    4: ("pon", "ポン"),
    5: ("daiminkan", "大明槓"),
}
DEFAULT_REQUEST_TIMEOUT = 10.0


def is_naga_report_url(url: str) -> bool:
    return "naga.dmv.nico/htmls/" in url


def _fetch_url_text(url: str, *, timeout: float = DEFAULT_REQUEST_TIMEOUT) -> str:
    try:
        with urlopen(url, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        raise ValueError(
            f"NAGAレポートを取得できませんでした (HTTP {exc.code})。URL を確認してください。"
        ) from exc
    except URLError as exc:
        reason = exc.reason
        if isinstance(reason, socket.timeout):
            raise ValueError(
                f"NAGAレポートの取得がタイムアウトしました ({timeout:.0f}秒)。時間をおいて再試行してください。"
            ) from exc
        raise ValueError(
            f"NAGAレポートに接続できませんでした: {reason}"
        ) from exc
    except TimeoutError as exc:
        raise ValueError(
            f"NAGAレポートの取得がタイムアウトしました ({timeout:.0f}秒)。時間をおいて再試行してください。"
        ) from exc


def fetch_naga_report(url: str) -> list[list[dict]]:
    html = _fetch_url_text(url)
    return parse_naga_report_html(html)


def fetch_naga_report_bundle(url: str) -> dict:
    html = _fetch_url_text(url)
    return parse_naga_report_bundle(html)


def _extract_js_expression(html: str, marker: str) -> str:
    start = html.find(marker)
    if start < 0:
        raise ValueError(f"NAGA report HTML does not contain {marker.strip()}")

    pos = start + len(marker)
    while pos < len(html) and html[pos].isspace():
        pos += 1
    if pos >= len(html):
        raise ValueError(f"NAGA assignment for {marker.strip()} is empty")

    opener = html[pos]
    if opener in {"'", '"'}:
        quote = opener
        escape = False
        for index in range(pos + 1, len(html)):
            char = html[index]
            if escape:
                escape = False
                continue
            if char == "\\":
                escape = True
            elif char == quote:
                return html[pos : index + 1]
        raise ValueError(f"NAGA string payload end was not found for {marker.strip()}")

    if opener not in "[{(":
        raise ValueError(f"NAGA assignment for {marker.strip()} does not start with a literal")

    depth = 0
    in_str = False
    str_quote = ""
    escape = False
    for index in range(pos, len(html)):
        char = html[index]
        if in_str:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == str_quote:
                in_str = False
            continue

        if char in {"'", '"'}:
            in_str = True
            str_quote = char
        elif char in "[{(":
            depth += 1
        elif char in "]})":
            depth -= 1
            if depth == 0:
                return html[pos : index + 1]

    raise ValueError(f"NAGA payload end was not found for {marker.strip()}")


def _parse_js_literal(text: str):
    chunks = []
    in_str = False
    str_quote = ""
    escape = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_str:
            chunks.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == str_quote:
                in_str = False
            index += 1
            continue

        if char in {"'", '"'}:
            in_str = True
            str_quote = char
            chunks.append(char)
            index += 1
            continue

        for js_token, py_token in (("true", "True"), ("false", "False"), ("null", "None")):
            end = index + len(js_token)
            if text.startswith(js_token, index) and (
                index == 0 or not (text[index - 1].isalnum() or text[index - 1] == "_")
            ) and (
                end >= len(text) or not (text[end].isalnum() or text[end] == "_")
            ):
                chunks.append(py_token)
                index = end
                break
        else:
            chunks.append(char)
            index += 1

    return ast.literal_eval("".join(chunks))


def _extract_first_js_expression(html: str, markers: list[str]) -> str:
    for marker in markers:
        try:
            return _extract_js_expression(html, marker)
        except ValueError:
            continue
    joined = ", ".join(marker.strip() for marker in markers)
    raise ValueError(f"NAGA report HTML does not contain any of: {joined}")


def parse_naga_report_bundle(html: str) -> dict:
    pred = json.loads(_extract_js_expression(html, "const pred = "))
    player_info = _parse_js_literal(_extract_js_expression(html, "const playerInfo = "))
    haihu_id = _parse_js_literal(_extract_js_expression(html, "const haihuId = "))
    report_info = _parse_js_literal(_extract_js_expression(html, "const reportInfo = "))
    try:
        custom_haihu_raw = _parse_js_literal(
            _extract_first_js_expression(html, ["const customHaihu = ", "customHaihu = "])
        )
    except ValueError:
        custom_haihu_raw = []
    custom_haihu = [json.loads(item) for item in custom_haihu_raw]
    return {
        "pred": pred,
        "player_info": player_info,
        "haihu_id": haihu_id,
        "report_info": report_info,
        "custom_haihu": custom_haihu,
    }


def _normalize_player_names(player_names: list[str] | None) -> list[str] | None:
    if not isinstance(player_names, list) or len(player_names) != 4:
        return None
    if not all(isinstance(name, str) for name in player_names):
        return None
    return list(player_names)


def build_player_directory(player_names: list[str] | None = None) -> list[dict]:
    names = _normalize_player_names(player_names)
    players = []
    for seat, code in enumerate(PLAYER_CODES):
        name = names[seat] if names is not None else None
        alias = _player_alias(code)
        label = f"{code}({name})" if name else code
        players.append(
            {
                "seat": seat,
                "code": code,
                "seat_label": f"seat{seat}",
                "name": name,
                "alias": alias,
                "label": label,
            }
        )
    return players


def _looks_like_tenhou_round_log(value: object) -> bool:
    return (
        isinstance(value, list)
        and len(value) >= 4
        and isinstance(value[0], list)
        and len(value[0]) >= 3
        and all(isinstance(item, int) for item in value[0][:3])
    )


def _flatten_custom_haihu_logs(custom_haihu: list) -> list[list]:
    if not isinstance(custom_haihu, list) or not custom_haihu:
        raise ValueError("customHaihu is empty")

    rounds: list[list] = []
    for item in custom_haihu:
        if _looks_like_tenhou_round_log(item):
            rounds.append(item)
            continue
        if isinstance(item, list) and item and all(
            _looks_like_tenhou_round_log(round_log) for round_log in item
        ):
            rounds.extend(item)
            continue
        raise ValueError("customHaihu does not contain reusable tenhou log data")
    return rounds


def _player_alias(code: str) -> str:
    return f"{code}さん"


def build_viewer_name_list(
    player_names: list[str] | None = None,
    *,
    focus_seat: int | None = None,
    mode: str = "target_only",
) -> list[str]:
    if mode not in PLAYER_DISPLAY_MODES:
        raise ValueError(f"Unsupported player display mode: {mode}")

    names = _normalize_player_names(player_names)
    display_names = []
    for seat, code in enumerate(PLAYER_CODES):
        name = names[seat] if names is not None else None
        alias = _player_alias(code)
        if mode == "real" and name:
            display_names.append(name)
        elif mode == "target_only" and focus_seat == seat and name:
            display_names.append(name)
        else:
            display_names.append(alias)
    return display_names


def build_custom_haihu_payload(
    custom_haihu: list,
    *,
    player_names: list[str] | None = None,
    focus_seat: int | None = None,
    display_mode: str = "target_only",
    round_index: int | None = None,
    title: str | None = None,
    rule_disp: str = "NAGA customHaihu",
) -> dict:
    rounds = _flatten_custom_haihu_logs(custom_haihu)
    if round_index is not None:
        if round_index < 0 or round_index >= len(rounds):
            raise ValueError(f"round_index is out of range: {round_index}")
        rounds = [rounds[round_index]]

    return {
        "title": [title or "NAGA customHaihu", ""],
        "name": build_viewer_name_list(
            player_names, focus_seat=focus_seat, mode=display_mode
        ),
        "rule": {"disp": rule_disp, "aka": 1},
        "log": rounds,
    }


def build_custom_haihu_url(
    custom_haihu: list,
    *,
    player_names: list[str] | None = None,
    focus_seat: int | None = None,
    display_mode: str = "target_only",
    round_index: int | None = None,
    title: str | None = None,
    rule_disp: str = "NAGA customHaihu",
) -> str:
    payload = build_custom_haihu_payload(
        custom_haihu,
        player_names=player_names,
        focus_seat=focus_seat,
        display_mode=display_mode,
        round_index=round_index,
        title=title,
        rule_disp=rule_disp,
    )
    encoded = quote(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        safe="",
    )
    return f"https://tenhou.net/6/#json={encoded}"


def parse_naga_report_html(html: str) -> list[list[dict]]:
    return parse_naga_report_bundle(html)["pred"]


def _tile_code_to_id(tile_code: str) -> int:
    normalized = tile_code.lower()
    if tile_code in HONOR_CODE_TO_ID:
        return HONOR_CODE_TO_ID[tile_code]
    if normalized in {"5mr", "0m", "r5m"}:
        return 51
    if normalized in {"5pr", "0p", "r5p"}:
        return 52
    if normalized in {"5sr", "0s", "r5s"}:
        return 53

    match = re.fullmatch(r"([1-9])([mps])", normalized)
    if not match:
        raise ValueError(f"Unsupported tile code: {tile_code}")

    number = int(match.group(1))
    suit = match.group(2)
    if suit == "m":
        return 10 + number
    if suit == "p":
        return 20 + number
    if suit == "s":
        return 30 + number
    raise ValueError(f"Unsupported tile suit: {tile_code}")


def _tile_code_to_text(tile_code: str | None) -> str | None:
    if tile_code is None or tile_code == "?":
        return None
    return _tile_id_to_name(_tile_code_to_id(tile_code))


def _tile_codes_to_texts(tile_codes: list[str]) -> list[str]:
    return [_tile_code_to_text(tile_code) for tile_code in tile_codes]


def _extract_naga_candidates(entry: dict, topn: int = 3) -> list[dict]:
    rows = entry.get("dahai_pred") or []
    if not rows:
        return []

    primary = rows[0]
    candidates = []
    for tile_type, score in enumerate(primary):
        if score <= 0:
            continue
        candidates.append(
            {
                "discard": TILE_NAMES[tile_type],
                "score": score,
                "share": round(score / 100.0, 2),
            }
        )

    candidates.sort(key=lambda item: (-item["score"], item["discard"]))
    return candidates[:topn]


def _score_to_share(score: int | float) -> float:
    return round(float(score) / 100.0, 2)


def _parse_suited_tile_text(tile_text: str | None) -> tuple[int, str] | None:
    if not isinstance(tile_text, str):
        return None
    compact = tile_text.strip().lower().replace(" ", "")
    if not compact:
        return None
    if re.fullmatch(r"r5[mps]", compact):
        return 5, compact[-1]
    match = re.fullmatch(r"([0-9])([mps])r?", compact)
    if not match:
        return None
    number = 5 if match.group(1) == "0" else int(match.group(1))
    return number, match.group(2)


def _chi_consumed_label(called_tile_text: str | None, kind: int) -> str | None:
    parsed = _parse_suited_tile_text(called_tile_text)
    if parsed is None:
        return None

    number, suit = parsed
    offsets = {
        1: (1, 2),
        2: (-1, 1),
        3: (-2, -1),
    }.get(kind)
    if offsets is None:
        return None

    consumed = [number + offset for offset in offsets]
    if not all(1 <= value <= 9 for value in consumed):
        return None
    digits = "".join(str(value) for value in sorted(consumed))
    return f"{digits}{suit}チー"


def format_huro_choice_label(
    kind: int | None,
    called_tile_text: str | None = None,
    consumed_texts: list[str] | None = None,
) -> str:
    if kind == 0:
        return "スルー"

    if kind in {1, 2, 3}:
        if consumed_texts:
            tokens = sorted(consumed_texts)
            if tokens:
                return f"{''.join(tokens)}チー"
        consumed_label = _chi_consumed_label(called_tile_text, kind)
        if consumed_label:
            return consumed_label

    if kind == 4 and called_tile_text:
        return f"ポン{called_tile_text}"
    if kind == 5 and called_tile_text:
        return f"大明槓{called_tile_text}"
    if kind == 6 and called_tile_text:
        return f"加槓{called_tile_text}"
    if kind == 7 and called_tile_text:
        return f"暗槓{called_tile_text}"

    return HURO_ACTIONS.get(kind, ("unknown", f"副露({kind})"))[1]


def _huro_action_dict(kind: int, score: int | float, called_tile_text: str | None = None) -> dict:
    action, label = HURO_ACTIONS.get(kind, ("unknown", f"副露({kind})"))
    return {
        "action": action,
        "kind": kind,
        "label": label,
        "display_label": format_huro_choice_label(kind, called_tile_text=called_tile_text),
        "score": score,
        "share": _score_to_share(score),
    }


def _extract_reach_recommendation(entry: dict) -> dict | None:
    raw_scores = entry.get("reach")
    if not isinstance(raw_scores, list) or not raw_scores:
        return None

    primary_score = raw_scores[0]
    recommended = primary_score > 5000
    return {
        "recommended": recommended,
        "recommended_action": "reach" if recommended else "dama",
        "recommended_label": "リーチ" if recommended else "ダマ",
        "score": primary_score,
        "share": _score_to_share(primary_score),
        "model_scores": list(raw_scores),
        "model_shares": [_score_to_share(score) for score in raw_scores],
    }


def _best_huro_action(weights: dict, called_tile_text: str | None = None) -> dict | None:
    if not isinstance(weights, dict) or not weights:
        return None
    best_kind = max(weights, key=lambda key: weights[key])
    return _huro_action_dict(int(best_kind), weights[best_kind], called_tile_text=called_tile_text)


def _sorted_huro_options(weights: dict, called_tile_text: str | None = None) -> list[dict]:
    if not isinstance(weights, dict):
        return []

    items = sorted(
        ((int(kind), score) for kind, score in weights.items()),
        key=lambda item: (-item[1], item[0]),
    )
    if not items:
        return []

    primary_kind = items[0][0]
    options = []
    for kind, score in items:
        if score <= 0 and kind != primary_kind:
            continue
        options.append(_huro_action_dict(kind, score, called_tile_text=called_tile_text))
    return options


def _extract_huro_recommendations(entry: dict) -> dict[str, dict] | None:
    raw_huro = entry.get("huro")
    if not isinstance(raw_huro, dict) or not raw_huro:
        return None

    msg = entry["info"]["msg"]
    called_tile_text = _tile_code_to_text(msg.get("pai") or (msg.get("consumed") or [None])[0])
    recommendations = {}
    for seat_key, per_model in raw_huro.items():
        if not isinstance(per_model, list) or not per_model:
            continue

        primary = _best_huro_action(per_model[0], called_tile_text=called_tile_text)
        if primary is None:
            continue

        model_actions = []
        for model_index, weights in enumerate(per_model):
            best = _best_huro_action(weights, called_tile_text=called_tile_text)
            if best is None:
                continue
            model_actions.append({"model_index": model_index, **best})

        recommendations[seat_key] = {
            "recommended_action": primary["action"],
            "recommended_kind": primary["kind"],
            "recommended_label": primary["display_label"],
            "score": primary["score"],
            "share": primary["share"],
            "options": _sorted_huro_options(per_model[0], called_tile_text=called_tile_text),
            "model_actions": model_actions,
        }

    return recommendations or None


def _format_naga_summary(candidates: list[dict]) -> str | None:
    if not candidates:
        return None
    return ", ".join(
        f"{candidate['discard']}({candidate['share']:.2f}%)"
        for candidate in candidates
    )


def _format_reach_summary(reach_recommendation: dict | None) -> str | None:
    if not reach_recommendation:
        return None
    return (
        f"{reach_recommendation['recommended_label']}"
        f"({reach_recommendation['share']:.2f}%)"
    )


def _format_call_summary(call_recommendation: dict | None) -> str | None:
    if not call_recommendation:
        return None
    return (
        f"{call_recommendation.get('recommended_label') or call_recommendation.get('display_label')}"
        f"({call_recommendation['share']:.2f}%)"
    )


def _format_call_recommendations_summary(
    call_recommendations: dict[str, dict] | None,
    player_names: list[str] | None = None,
) -> str | None:
    if not call_recommendations:
        return None

    parts = []
    for seat_key, recommendation in sorted(call_recommendations.items(), key=lambda item: int(item[0])):
        seat = int(seat_key)
        actor = (
            _player_reference(seat, player_names)
            if player_names is not None
            else f"seat{seat}"
        )
        options = recommendation.get("options") or []
        options_text = ", ".join(
            f"{option.get('display_label') or option.get('label')}({option['share']:.2f}%)"
            for option in options[:3]
        )
        if options_text:
            parts.append(f"{actor} {options_text}")
        else:
            parts.append(f"{actor} {_format_call_summary(recommendation) or '?'}")
    return " / ".join(parts) if parts else None


def _tile_id_to_type(tile_id: int) -> int:
    if tile_id == 51:
        return 4
    if tile_id == 52:
        return 13
    if tile_id == 53:
        return 22
    if 11 <= tile_id <= 19:
        return tile_id - 11
    if 21 <= tile_id <= 29:
        return tile_id - 12
    if 31 <= tile_id <= 39:
        return tile_id - 13
    if 41 <= tile_id <= 47:
        return tile_id - 14
    raise ValueError(f"Unsupported tile id: {tile_id}")


def _tile_id_to_name(tile_id: int) -> str:
    if tile_id == 51:
        return "r5m"
    if tile_id == 52:
        return "r5p"
    if tile_id == 53:
        return "r5s"
    if tile_id in HONOR_ID_TO_NAME:
        return HONOR_ID_TO_NAME[tile_id]
    tile_type = _tile_id_to_type(tile_id)
    number = (tile_type % 9) + 1
    suit = ("m", "p", "s")[tile_type // 9]
    return f"{number}{suit}"


def _tile_ids_to_34_array(tile_ids: list[int]) -> list[int]:
    counts = [0] * 34
    for tile_id in tile_ids:
        counts[_tile_id_to_type(tile_id)] += 1
    return counts


def _add_visible_tiles(visible_tiles_34: list[int], tile_ids: list[int]) -> None:
    for tile_id in tile_ids:
        visible_tiles_34[_tile_id_to_type(tile_id)] += 1


def _sort_tile_ids(tile_ids: list[int]) -> list[int]:
    return sorted(tile_ids, key=lambda tile_id: (_tile_id_to_type(tile_id), tile_id))


def _remove_tiles_from_hand(hand: list[int], tile_ids: list[int]) -> list[int]:
    remaining = list(hand)
    for tile_id in tile_ids:
        try:
            remaining.remove(tile_id)
            continue
        except ValueError:
            pass

        tile_type = _tile_id_to_type(tile_id)
        for index, current_tile in enumerate(remaining):
            if _tile_id_to_type(current_tile) == tile_type:
                remaining.pop(index)
                break
        else:
            raise ValueError(
                f"Tile {_tile_id_to_name(tile_id)}({tile_id}) is not in hand {remaining}"
            )
    return remaining


def _indicator_type_to_dora_type(indicator_type: int) -> int:
    if 0 <= indicator_type <= 26:
        return ((indicator_type % 9) + 1) % 9 + (indicator_type // 9) * 9
    if 27 <= indicator_type <= 30:
        return (indicator_type - 27 + 1) % 4 + 27
    if 31 <= indicator_type <= 33:
        return (indicator_type - 31 + 1) % 3 + 31
    raise ValueError(f"Invalid indicator tile type: {indicator_type}")


def _discard_label(entry: dict) -> str:
    label = entry["name"]
    if entry["riichi"]:
        return f"{label}*"
    if entry["tsumogiri"]:
        return f"{label}'"
    return label


def _round_label(start_msg: dict) -> str:
    wind = ROUND_WIND_TEXT[start_msg["bakaze"]]
    return f"{wind}{start_msg['kyoku']}局{start_msg['honba']}本場"


def _normalize_query_text(query: str) -> str:
    return (
        query.strip()
        .replace("　", " ")
        .replace("萬", "万")
        .replace("ピンズ", "筒")
        .replace("ピン", "筒")
        .replace("ソーズ", "索")
        .replace("ソウズ", "索")
        .replace("ソー", "索")
        .replace("マンズ", "万")
        .replace("マン", "万")
    )


def _player_name(player_names: list[str] | None, seat: int | None) -> str | None:
    names = _normalize_player_names(player_names)
    if names is None or seat is None:
        return None
    return names[seat]


def _player_reference(seat: int | None, player_names: list[str] | None = None) -> str:
    if seat is None:
        return "?"
    code = PLAYER_CODES[seat]
    name = _player_name(player_names, seat)
    if name:
        return f"{code}({name})"
    return code


def _extract_player_filters(query: str, player_names: list[str] | None = None) -> list[int]:
    text = _normalize_query_text(query)
    normalized_codes = text.translate(str.maketrans("ＡＢＣＤａｂｃｄ", "ABCDabcd"))
    matches: list[int] = []

    names = _normalize_player_names(player_names)
    if names is not None:
        for seat, name in enumerate(names):
            if name and name in text and seat not in matches:
                matches.append(seat)

    for seat, code in enumerate(PLAYER_CODES):
        pattern = rf"(?<![A-Za-z0-9_]){code}(?:さん|氏|ちゃん|くん)?(?=[^A-Za-z0-9_]|$)"
        if re.search(pattern, normalized_codes, flags=re.IGNORECASE) and seat not in matches:
            matches.append(seat)

        if re.search(rf"seat\s*{seat}", normalized_codes, flags=re.IGNORECASE) and seat not in matches:
            matches.append(seat)

    return matches


def _normalize_tile_fragment(fragment: str) -> str | None:
    raw = _normalize_query_text(fragment).strip()
    if not raw:
        return None

    compact_raw = raw.replace(" ", "").lower()
    prefixed = re.fullmatch(r"r5([mps])", compact_raw)
    if prefixed:
        return f"r5{prefixed.group(1)}"

    compact = re.fullmatch(r"(0|[1-9])([mps])(r?)", compact_raw, re.IGNORECASE)
    if compact:
        digit = compact.group(1)
        suit = compact.group(2).lower()
        if digit == "0" or compact.group(3).lower() == "r":
            return f"r5{suit}"
        return f"{digit}{suit}"

    kanji = re.fullmatch(r"(0|[1-9])\s*([万筒索])", raw)
    if kanji:
        suit = {"万": "m", "筒": "p", "索": "s"}[kanji.group(2)]
        if kanji.group(1) == "0":
            return f"r5{suit}"
        return f"{kanji.group(1)}{suit}"

    if raw in ["東", "南", "西", "北", "白", "發", "中"]:
        return raw
    return None


def _extract_tile_mentions(query: str) -> list[str]:
    text = _normalize_query_text(query)
    text = re.sub(r"[東南西北ESWN]\s*\d局?(?:\s*\d+本場)?", " ", text, flags=re.IGNORECASE)
    results: list[str] = []

    for match in re.finditer(r"5[mps]r|(?:r5|0|[1-9])[mps]", text, re.IGNORECASE):
        tile = _normalize_tile_fragment(match.group(0))
        if tile not in results:
            results.append(tile)

    for match in re.finditer(r"(0|[1-9])\s*([万筒索])", text):
        tile = _normalize_tile_fragment(match.group(0))
        if tile not in results:
            results.append(tile)

    for honor in ["東", "南", "西", "北", "白", "發", "中"]:
        if honor in text and honor not in results:
            results.append(honor)

    return results


def _extract_draw_discard_constraints(query: str) -> tuple[list[str], list[str]]:
    text = _normalize_query_text(query)
    tile_expr = r"(5[mps]r|(?:r5|0|[1-9])(?:[mps])|(?:0|[1-9])\s*[万筒索]|[東南西北白發中])"
    patterns = [
        rf"(?P<draw>{tile_expr})\s*(?:を)?\s*(?:ツモ|引き?|引いて|引いた)\s*(?:後|あと)?\s*(?:に|で|して|って)?\s*(?P<discard>{tile_expr})\s*(?:を)?\s*(?:切り|切った|打)",
        rf"(?P<discard>{tile_expr})\s*(?:を)?\s*(?:切り|切った|打).*?(?P<draw>{tile_expr})\s*(?:を)?\s*(?:ツモ|引き?|引いて|引いた)",
    ]
    draw_tiles: list[str] = []
    discard_tiles: list[str] = []

    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            draw_tile = _normalize_tile_fragment(match.group("draw"))
            discard_tile = _normalize_tile_fragment(match.group("discard"))
            if draw_tile and draw_tile not in draw_tiles:
                draw_tiles.append(draw_tile)
            if discard_tile and discard_tile not in discard_tiles:
                discard_tiles.append(discard_tile)

    return draw_tiles, discard_tiles


def _extract_event_type_filters(query: str) -> list[str]:
    text = _normalize_query_text(query)
    filters = []
    if "大明槓" in text or "明槓" in text:
        filters.append("daiminkan")
    if "暗槓" in text:
        filters.append("ankan")
    if "加槓" in text:
        filters.append("kakan")
    if "ポン" in text:
        filters.append("pon")
    if "チー" in text:
        filters.append("chi")
    if "リーチ" in text:
        filters.append("reach")
    if "ツモ" in text and "ツモ切" not in text:
        filters.append("tsumo")
    return filters


def _event_type_text(event_type: str) -> str:
    return {
        "chi": "チー",
        "pon": "ポン",
        "daiminkan": "大明槓",
        "ankan": "暗槓",
        "kakan": "加槓",
        "reach": "リーチ",
        "reach_accepted": "リーチ成立",
        "dora": "ドラ表示",
        "tsumo": "ツモ",
    }.get(event_type, event_type)


def _event_brief(round_label: str, event: dict, player_names: list[str] | None = None) -> str:
    actor = event.get("actor_ref")
    if actor is None:
        actor = (
            _player_reference(event["actor"], player_names)
            if player_names is not None
            else (f"seat{event['actor']}" if event["actor"] is not None else "?")
        )
    detail_parts = []
    if event.get("naga_summary"):
        detail_parts.append(f"NAGA {event['naga_summary']}")
    if event.get("reach_recommendation"):
        detail_parts.append(f"リーチ { _format_reach_summary(event['reach_recommendation']) }")
    if event.get("call_recommendation"):
        detail_parts.append(f"副露 { _format_call_summary(event['call_recommendation']) }")
    elif event.get("call_recommendations"):
        call_summary = _format_call_recommendations_summary(
            event["call_recommendations"], player_names=player_names
        )
        if call_summary:
            detail_parts.append(f"副露候補 {call_summary}")
    suffix = f" / {' / '.join(detail_parts)}" if detail_parts else ""
    if event["type"] == "tsumo":
        return (
            f"{round_label}: "
            f"{actor} が {event['tile']} ツモ後に {event.get('actual_discard') or '?'} 切り"
            f"{suffix}"
        )
    if event["type"] in {"chi", "pon"}:
        return (
            f"{round_label}: "
            f"{actor} が {event['tile']} {_event_type_text(event['type'])}後に {event.get('actual_discard') or '?'} 切り"
            f"{suffix}"
        )
    if event["type"] == "dora":
        detail = event.get("tile") or "?"
        return f"{round_label}: {_event_type_text(event['type'])}が {detail}"
    if event["type"] in {"daiminkan", "ankan", "kakan", "reach", "reach_accepted"}:
        detail = event.get("tile") or ""
        suffix = f" {detail}" if detail else ""
        return f"{round_label}: {actor} が {_event_type_text(event['type'])}{suffix}"
    if event["type"] == "dahai":
        tile = event.get("tile") or "?"
        return f"{round_label}: {actor} が {tile} 切り{suffix}"
    return f"{round_label}: {actor} が {_event_type_text(event['type'])}"


def list_rounds(pred: list[list[dict]]) -> list[dict]:
    rounds = []
    for index, kyoku in enumerate(pred):
        start_msg = kyoku[0]["info"]["msg"]
        rounds.append(
            {
                "kyoku_index": index,
                "round": _round_label(start_msg),
                "bakaze": start_msg["bakaze"],
                "kyoku": start_msg["kyoku"],
                "honba": start_msg["honba"],
                "oya": start_msg["oya"],
                "scores": list(start_msg["scores"]),
            }
        )
    return rounds


def _normalize_round_spec(round_spec: str) -> tuple[str, int, int | None]:
    text = round_spec.strip().upper().replace("局", "").replace("本場", "")
    text = text.replace("東", "E").replace("南", "S").replace("西", "W").replace("北", "N")
    match = re.fullmatch(r"([ESWN])\s*(\d)(?:\s*[-_/]?\s*(\d+))?", text)
    if not match:
        raise ValueError(f"Unsupported round spec: {round_spec}")
    wind = match.group(1)
    kyoku = int(match.group(2))
    honba = int(match.group(3)) if match.group(3) is not None else None
    return wind, kyoku, honba


def resolve_round_index(pred: list[list[dict]], round_spec: str) -> int:
    wind, kyoku, honba = _normalize_round_spec(round_spec)
    matches = []
    for index, round_info in enumerate(list_rounds(pred)):
        if round_info["bakaze"] != wind or round_info["kyoku"] != kyoku:
            continue
        if honba is not None and round_info["honba"] != honba:
            continue
        matches.append(index)

    if not matches:
        raise ValueError(f"Round '{round_spec}' was not found in NAGA report")
    if len(matches) > 1 and honba is None:
        labels = ", ".join(list_rounds(pred)[index]["round"] for index in matches)
        raise ValueError(f"Round '{round_spec}' is ambiguous: {labels}")
    return matches[0]


def _actual_reach_after(kyoku: list[dict], raw_index: int) -> bool:
    next_index = raw_index + 1
    if next_index >= len(kyoku):
        return False
    next_type = kyoku[next_index]["info"]["msg"]["type"]
    return next_type == "reach"


def _call_recommendation_from_previous_discard(
    kyoku: list[dict],
    raw_index: int,
    actor: int | None,
) -> dict | None:
    if actor is None:
        return None

    for offset in (1, 2):
        source_index = raw_index - offset
        if source_index < 0:
            continue
        source_entry = kyoku[source_index]
        source_msg = source_entry["info"]["msg"]
        if source_msg["type"] != "dahai":
            continue
        recommendations = _extract_huro_recommendations(source_entry)
        if not recommendations:
            continue
        recommendation = recommendations.get(str(actor))
        if recommendation:
            return recommendation
    return None


def list_naga_events(kyoku: list[dict], player_names: list[str] | None = None) -> list[dict]:
    events = []
    action_index = 0
    for raw_index, entry in enumerate(kyoku):
        msg = entry["info"]["msg"]
        event = {
            "raw_index": raw_index,
            "type": msg["type"],
            "actor": msg.get("actor"),
            "can_analyze": msg["type"] in ACTIONABLE_TYPES,
        }

        if msg["type"] == "tsumo":
            event["tile"] = _tile_code_to_text(msg["pai"])
            event["actual_discard"] = _tile_code_to_text(msg.get("real_dahai"))
            event["predicted_discards"] = _tile_codes_to_texts(list(msg.get("pred_dahai", [])))
            event["actual_reach"] = _actual_reach_after(kyoku, raw_index)
            event["reach_recommendation"] = _extract_reach_recommendation(entry)
            if event["actual_discard"] is None:
                event["can_analyze"] = False
        elif msg["type"] in {"chi", "pon", "daiminkan", "ankan", "kakan"}:
            event["tile"] = _tile_code_to_text(msg.get("pai") or (msg.get("consumed") or [None])[0])
            event["target"] = msg.get("target")
            event["consumed"] = _tile_codes_to_texts(list(msg.get("consumed", [])))
            event["actual_discard"] = _tile_code_to_text(msg.get("real_dahai"))
            event["predicted_discards"] = _tile_codes_to_texts(list(msg.get("pred_dahai", [])))
            event["call_kind"] = msg.get("kind")
            event["call_label"] = format_huro_choice_label(
                msg.get("kind"),
                called_tile_text=event["tile"],
                consumed_texts=event["consumed"],
            )
            event["call_recommendation"] = _call_recommendation_from_previous_discard(
                kyoku, raw_index, msg.get("actor")
            )
        elif msg["type"] == "reach":
            event["tile"] = None
        elif msg["type"] == "dora":
            event["tile"] = _tile_code_to_text(msg["dora_marker"])
        else:
            event["tile"] = _tile_code_to_text(msg.get("pai"))
            event["call_recommendations"] = _extract_huro_recommendations(entry)

        event["actor_label"] = f"seat{event['actor']}" if event["actor"] is not None else None
        event["actor_code"] = PLAYER_CODES[event["actor"]] if event["actor"] is not None else None
        event["actor_name"] = _player_name(player_names, event["actor"])
        event["actor_ref"] = (
            _player_reference(event["actor"], player_names)
            if player_names is not None
            else None
        )
        event["naga_candidates"] = _extract_naga_candidates(entry)
        event["naga_summary"] = _format_naga_summary(event["naga_candidates"])

        if event["can_analyze"]:
            event["action_index"] = action_index
            action_index += 1
        else:
            event["action_index"] = None
        event["summary"] = _event_brief("この局", event, player_names).replace("この局 ", "", 1)
        events.append(event)
    return events


def _actionable_events_for_query(
    pred: list[list[dict]],
    round_index: int | None,
    player_names: list[str] | None = None,
) -> list[tuple[str, dict, list[dict]]]:
    rounds = list_rounds(pred)
    targets = []
    for round_info in rounds:
        if round_index is not None and round_info["kyoku_index"] != round_index:
            continue
        events = list_naga_events(pred[round_info["kyoku_index"]], player_names=player_names)
        for event in events:
            if event["can_analyze"]:
                targets.append((round_info["round"], event, events))
    return targets


def _resolve_optional_round_index(pred: list[list[dict]], query: str) -> int | None:
    try:
        return resolve_round_index(pred, query)
    except ValueError:
        pass

    round_match = re.search(r"([東南西北ESWN])\s*(\d)局?(?:\s*(\d+)本場)?", _normalize_query_text(query), re.IGNORECASE)
    if not round_match:
        return None

    wind = round_match.group(1)
    if wind in "東南西北":
        wind = {"東": "E", "南": "S", "西": "W", "北": "N"}[wind]
    honba = round_match.group(3)
    spec = f"{wind.upper()}{round_match.group(2)}"
    if honba is not None:
        spec += f"-{honba}"
    try:
        return resolve_round_index(pred, spec)
    except ValueError:
        return None


def _next_action_after(events: list[dict], raw_index: int) -> dict | None:
    for event in events:
        if event["can_analyze"] and event["raw_index"] > raw_index:
            return event
    return None


def _previous_action_before(events: list[dict], raw_index: int) -> dict | None:
    previous = None
    for event in events:
        if not event["can_analyze"]:
            continue
        if event["raw_index"] >= raw_index:
            break
        previous = event
    return previous


def _is_reach_declaration_action(events: list[dict], event: dict) -> bool:
    for later in events:
        if later["raw_index"] <= event["raw_index"]:
            continue
        if later["raw_index"] > event["raw_index"] + 3:
            break
        if later["type"] == "reach" and later["actor"] == event["actor"]:
            return True
    return False


def _candidate_summaries(
    candidates: list[tuple[str, dict]],
    player_names: list[str] | None = None,
) -> list[str]:
    return [_event_brief(round_label, event, player_names) for round_label, event in candidates]


def _candidate_reply_examples(option_id: int, event: dict) -> list[str]:
    examples = [str(option_id)]
    actor_code = event.get("actor_code")
    actor_name = event.get("actor_name")
    tile = event.get("tile")
    actual_discard = event.get("actual_discard")

    if actor_code and actual_discard:
        examples.append(f"{actor_code}の{actual_discard}切り")
    if actor_name and actual_discard:
        examples.append(f"{actor_name}の{actual_discard}切り")
    if actor_code and tile and event["type"] in {"chi", "pon"}:
        examples.append(f"{actor_code}の{tile}{_event_type_text(event['type'])}")

    unique_examples = []
    for example in examples:
        if example not in unique_examples:
            unique_examples.append(example)
    return unique_examples


def _same_named_tile(left: str, right: str) -> bool:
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


def _remove_one_named_tile(hand_names: list[str], tile_name: str | None) -> list[str]:
    if not tile_name:
        return list(hand_names)

    removed = False
    remaining: list[str] = []
    for name in hand_names:
        if not removed and _same_named_tile(name, tile_name):
            removed = True
            continue
        remaining.append(name)
    return remaining if removed else list(hand_names)


def _candidate_detail(
    pred: list[list[dict]],
    round_label: str,
    event: dict,
    player_names: list[str] | None = None,
) -> dict:
    try:
        state, decision = extract_naga_decision_state(
            pred,
            round_label,
            event["action_index"],
            player_names=player_names,
        )
    except Exception:
        return {}

    hand_names = list(state.get("hand_names", []))
    hand_after_action = format_tile_list(hand_names) if hand_names else None
    turn_number = len(state.get("player_discards", [])) + 1
    incoming_tile = decision.get("tile")
    actual_discard = event.get("actual_discard") or "?"
    actor_label = event.get("actor_ref") or event.get("actor_label") or "?"

    detail: dict[str, object] = {
        "turn_number": turn_number,
        "incoming_tile": incoming_tile,
        "hand_after_action": hand_after_action,
    }

    if decision.get("type") == "tsumo" and incoming_tile and hand_names:
        hand_before_action = format_tile_list(
            _remove_one_named_tile(hand_names, incoming_tile)
        )
        detail["hand_before_action"] = hand_before_action
        detail["clarification_hint"] = (
            f"{actor_label} / {turn_number}巡目 / 手牌 {hand_before_action} に "
            f"{incoming_tile} を引いて {actual_discard} 切り"
        )
        return detail

    if incoming_tile and hand_after_action:
        detail["clarification_hint"] = (
            f"{actor_label} / {turn_number}巡目 / {incoming_tile}"
            f"{_event_type_text(decision['type'])}後 / 手牌 {hand_after_action} / "
            f"{actual_discard} 切り"
        )
    elif hand_after_action:
        detail["clarification_hint"] = (
            f"{actor_label} / {turn_number}巡目 / 手牌 {hand_after_action} / "
            f"{actual_discard} 切り"
        )
    return detail


def _candidate_items(
    candidates: list[tuple[str, dict]],
    pred: list[list[dict]],
    player_names: list[str] | None = None,
) -> list[dict]:
    items = []
    for option_id, (round_label, event) in enumerate(candidates, start=1):
        item = {
            "option_id": option_id,
            "round": round_label,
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
            "summary": _event_brief(round_label, event, player_names),
            "reply_examples": _candidate_reply_examples(option_id, event),
        }
        item.update(_candidate_detail(pred, round_label, event, player_names))
        items.append(item)
    return items


def _assistant_guidance_for_candidates(candidate_count: int) -> dict:
    if candidate_count <= 0:
        return {
            "kind": "ask_for_more_detail",
            "candidate_label_style": "code_name",
            "preferred_reply": "add_more_detail",
            "accepted_replies": ["round", "tile", "call timing", "player code or name"],
            "hide_internal_indices_in_prose": True,
        }
    return {
        "kind": "select_candidate",
        "candidate_label_style": "code_name",
        "preferred_reply": "option_id",
        "accepted_replies": ["option_id", "player_code + tile", "player_name + tile"],
        "max_candidates_to_show": min(candidate_count, 4),
        "hide_internal_indices_in_prose": True,
    }


def resolve_naga_query(
    pred: list[list[dict]],
    query: str,
    player_names: list[str] | None = None,
) -> dict:
    text = _normalize_query_text(query)
    round_index = _resolve_optional_round_index(pred, text)
    event_type_filters = _extract_event_type_filters(text)
    tile_mentions = _extract_tile_mentions(text)
    draw_tile_filters, discard_tile_filters = _extract_draw_discard_constraints(text)
    player_filters = _extract_player_filters(text, player_names)
    has_after = "直後" in text or "あと" in text
    has_before = "直前" in text or "手前" in text or "前" in text
    wants_discard = any(token in text for token in ["切り", "切った", "打"])
    wants_reach_before = "リーチ前" in text

    if has_after or has_before:
        marker_types = [event_type for event_type in event_type_filters if event_type in {"daiminkan", "ankan", "kakan", "reach"}]
        if not marker_types:
            return {
                "resolved": False,
                "message": "『直後 / 直前』は、いまは大明槓・暗槓・加槓・リーチの前後指定に対応しています。",
                "candidates": [],
                "candidate_items": [],
                "assistant_guidance": _assistant_guidance_for_candidates(0),
            }

        candidates: list[tuple[str, dict]] = []
        rounds = list_rounds(pred)
        for round_info in rounds:
            if round_index is not None and round_info["kyoku_index"] != round_index:
                continue
            events = list_naga_events(pred[round_info["kyoku_index"]], player_names=player_names)
            for marker in events:
                if marker["type"] not in marker_types:
                    continue
                target = _next_action_after(events, marker["raw_index"]) if has_after else _previous_action_before(events, marker["raw_index"])
                if target is None:
                    continue
                if player_filters and target["actor"] not in player_filters:
                    continue
                if tile_mentions:
                    values = [marker.get("tile"), target.get("tile"), target.get("actual_discard")] + list(target.get("predicted_discards", []))
                    if not any(tile in values for tile in tile_mentions):
                        continue
                candidates.append((round_info["round"], target))

        if len(candidates) == 1:
            round_label, event = candidates[0]
            return {
                "resolved": True,
                "round": round_label,
                "action_index": event["action_index"],
                "message": _event_brief(round_label, event, player_names),
            }
        if not candidates:
            return {
                "resolved": False,
                "message": f"query に合う前後イベントが見つかりませんでした: {query}",
                "candidates": [],
                "candidate_items": [],
                "assistant_guidance": _assistant_guidance_for_candidates(0),
            }
        candidate_items = _candidate_items(candidates, pred, player_names)
        return {
            "resolved": False,
            "message": f"query に合う候補が複数あります: {query}",
            "candidates": [item["summary"] for item in candidate_items],
            "candidate_items": candidate_items,
            "assistant_guidance": _assistant_guidance_for_candidates(len(candidate_items)),
        }

    candidates = _actionable_events_for_query(pred, round_index, player_names=player_names)

    if event_type_filters:
        candidates = [
            (round_label, event)
            for round_label, event, _ in candidates
            if event["type"] in event_type_filters
        ]
    else:
        candidates = [(round_label, event) for round_label, event, _ in candidates]

    if player_filters:
        candidates = [
            (round_label, event)
            for round_label, event in candidates
            if event["actor"] in player_filters
        ]

    if draw_tile_filters:
        candidates = [
            (round_label, event)
            for round_label, event in candidates
            if event.get("tile") in draw_tile_filters
        ]

    if discard_tile_filters:
        candidates = [
            (round_label, event)
            for round_label, event in candidates
            if event.get("actual_discard") in discard_tile_filters
        ]

    if tile_mentions:
        filtered = []
        for round_label, event in candidates:
            values = [event.get("tile"), event.get("actual_discard")] + list(event.get("predicted_discards", []))
            if any(tile in values for tile in tile_mentions):
                filtered.append((round_label, event))
        candidates = filtered

    if wants_discard and discard_tile_filters:
        candidates = [
            (round_label, event)
            for round_label, event in candidates
            if event.get("actual_discard") in discard_tile_filters
        ]
    elif wants_discard:
        candidates = [
            (round_label, event)
            for round_label, event in candidates
            if event.get("actual_discard") in tile_mentions or not tile_mentions
        ]

    if wants_reach_before:
        actionable_with_events = _actionable_events_for_query(pred, round_index, player_names=player_names)
        reach_filtered = []
        for round_label, event, events in actionable_with_events:
            if any(
                event["action_index"] == candidate_event["action_index"] and round_label == candidate_round
                for candidate_round, candidate_event in candidates
            ) and _is_reach_declaration_action(events, event):
                reach_filtered.append((round_label, event))
        candidates = reach_filtered

    if not event_type_filters and not tile_mentions and round_index is not None:
        events = list_naga_events(pred[round_index], player_names=player_names)
        round_label = list_rounds(pred)[round_index]["round"]
        summaries = [
            _event_brief(round_label, event, player_names)
            for event in events
            if event["can_analyze"] or event["type"] in {"daiminkan", "ankan", "kakan", "reach", "dora"}
        ]
        return {
            "resolved": False,
            "message": f"round は特定できましたが、action がまだ曖昧です: {round_label}",
            "candidates": summaries,
            "candidate_items": _candidate_items(
                [
                    (round_label, event)
                    for event in events
                    if event["can_analyze"]
                    or event["type"] in {"daiminkan", "ankan", "kakan", "reach", "dora"}
                ],
                pred,
                player_names,
            ),
            "assistant_guidance": _assistant_guidance_for_candidates(len(summaries)),
        }

    if len(candidates) == 1:
        round_label, event = candidates[0]
        return {
            "resolved": True,
            "round": round_label,
            "action_index": event["action_index"],
            "message": _event_brief(round_label, event, player_names),
        }
    if not candidates:
        return {
            "resolved": False,
            "message": f"query に合う action が見つかりませんでした: {query}",
            "candidates": [],
            "candidate_items": [],
            "assistant_guidance": _assistant_guidance_for_candidates(0),
        }
    candidate_items = _candidate_items(candidates, pred, player_names)
    return {
        "resolved": False,
        "message": f"query に合う候補が複数あります: {query}",
        "candidates": [item["summary"] for item in candidate_items],
        "candidate_items": candidate_items,
        "assistant_guidance": _assistant_guidance_for_candidates(len(candidate_items)),
    }


def _init_player_states(start_msg: dict) -> list[dict]:
    states = []
    for seat in range(4):
        states.append(
            {
                "concealed_hand": [_tile_code_to_id(tile) for tile in start_msg["tehais"][seat]],
                "melds": [],
                "discards": [],
                "last_draw": None,
            }
        )
    return states


def _build_meld_entry(msg: dict) -> dict:
    if msg["type"] == "ankan":
        call_tiles = [_tile_code_to_id(tile) for tile in msg.get("consumed", [])]
        source_seat = None
    else:
        called_tile_code = msg.get("pai") or (msg.get("consumed") or [None])[0]
        if called_tile_code is None:
            raise ValueError(f"Meld message does not contain a tile: {msg}")
        call_tiles = [_tile_code_to_id(called_tile_code)] + [
            _tile_code_to_id(tile) for tile in msg.get("consumed", [])
        ]
        source_seat = msg.get("target")
    return {
        "type": {
            "chi": "chi",
            "pon": "pon",
            "daiminkan": "minkan",
            "ankan": "ankan",
            "kakan": "kakan",
        }[msg["type"]],
        "tiles": call_tiles,
        "tiles_text": [_tile_id_to_name(tile_id) for tile_id in call_tiles],
        "called_tile": call_tiles[0],
        "called_tile_text": _tile_id_to_name(call_tiles[0]),
        "source_seat": source_seat,
        "raw": msg["type"],
    }


def _mark_called_discard(player_states: list[dict], source_seat: int | None, caller: int, call_type: str) -> None:
    if source_seat is None or not player_states[source_seat]["discards"]:
        return
    discard_entry = player_states[source_seat]["discards"][-1]
    discard_entry["called_by"] = caller
    discard_entry["called_with"] = call_type


def _upgrade_kakan(player_states: list[dict], seat: int, meld_entry: dict) -> None:
    meld_type = _tile_id_to_type(meld_entry["called_tile"])
    for meld in reversed(player_states[seat]["melds"]):
        if meld["type"] != "pon":
            continue
        if all(_tile_id_to_type(tile_id) == meld_type for tile_id in meld["tiles"]):
            meld.update(meld_entry)
            return
    player_states[seat]["melds"].append(meld_entry)


def _apply_draw(
    player_states: list[dict],
    seat: int,
    tile_id: int,
    player_index: int,
    visible_tiles_34: list[int],
) -> None:
    player_states[seat]["concealed_hand"].append(tile_id)
    player_states[seat]["last_draw"] = tile_id
    if seat == player_index:
        _add_visible_tiles(visible_tiles_34, [tile_id])


def _apply_discard(
    player_states: list[dict],
    seat: int,
    tile_id: int,
    tsumogiri: bool,
    player_index: int,
    visible_tiles_34: list[int],
    riichi: bool = False,
) -> None:
    player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
        player_states[seat]["concealed_hand"], [tile_id]
    )
    entry = {
        "tile": tile_id,
        "tile_type": _tile_id_to_type(tile_id),
        "name": _tile_id_to_name(tile_id),
        "tsumogiri": tsumogiri,
        "riichi": riichi,
        "called_by": None,
        "called_with": None,
    }
    entry["label"] = _discard_label(entry)
    player_states[seat]["discards"].append(entry)
    player_states[seat]["last_draw"] = None
    if seat != player_index:
        _add_visible_tiles(visible_tiles_34, [tile_id])


def _apply_open_call(
    player_states: list[dict],
    msg: dict,
    player_index: int,
    visible_tiles_34: list[int],
) -> None:
    seat = msg["actor"]
    meld_entry = _build_meld_entry(msg)
    own_tiles = meld_entry["tiles"][1:]
    player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
        player_states[seat]["concealed_hand"], own_tiles
    )
    player_states[seat]["melds"].append(meld_entry)
    player_states[seat]["last_draw"] = None
    if seat != player_index:
        _add_visible_tiles(visible_tiles_34, own_tiles)
    _mark_called_discard(player_states, meld_entry["source_seat"], seat, meld_entry["type"])


def _apply_closed_call(
    player_states: list[dict],
    msg: dict,
    player_index: int,
    visible_tiles_34: list[int],
) -> None:
    seat = msg["actor"]
    meld_entry = _build_meld_entry(msg)
    if msg["type"] == "ankan":
        remove_tiles = meld_entry["tiles"]
        player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
            player_states[seat]["concealed_hand"], remove_tiles
        )
        player_states[seat]["melds"].append(meld_entry)
        if seat != player_index:
            _add_visible_tiles(visible_tiles_34, remove_tiles)
    elif msg["type"] == "kakan":
        added_tile = meld_entry["called_tile"]
        player_states[seat]["concealed_hand"] = _remove_tiles_from_hand(
            player_states[seat]["concealed_hand"], [added_tile]
        )
        _upgrade_kakan(player_states, seat, meld_entry)
        if seat != player_index:
            _add_visible_tiles(visible_tiles_34, [added_tile])
    else:
        raise ValueError(f"Unsupported closed call type: {msg['type']}")
    player_states[seat]["last_draw"] = None


def _extract_result(start_msg: dict) -> list | None:
    end_msgs = start_msg.get("end_msgs", [])
    if not end_msgs:
        return None
    end_msg = end_msgs[0]
    result_type = "和了" if end_msg["type"] == "hora" else end_msg["type"]
    return [result_type, list(end_msg.get("deltas", [])), list(end_msg.get("yakus_detail", []))]


def extract_naga_decision_state(
    pred: list[list[dict]],
    round_spec: str,
    action_index: int,
    player_names: list[str] | None = None,
) -> tuple[dict, dict]:
    kyoku_index = resolve_round_index(pred, round_spec)
    kyoku = pred[kyoku_index]
    events = list_naga_events(kyoku, player_names=player_names)
    action_event = None
    for event in events:
        if event["action_index"] == action_index:
            action_event = event
            break
    if action_event is None:
        raise ValueError(f"Action index {action_index} was not found in round {round_spec}")

    msg = kyoku[action_event["raw_index"]]["info"]["msg"]
    player_index = msg["actor"]
    start_msg = kyoku[0]["info"]["msg"]
    player_states = _init_player_states(start_msg)
    current_scores = list(start_msg["scores"])
    dora_indicators = [_tile_code_to_id(start_msg["dora_marker"])]

    visible_tiles_34 = [0] * 34
    _add_visible_tiles(visible_tiles_34, dora_indicators)
    _add_visible_tiles(visible_tiles_34, player_states[player_index]["concealed_hand"])

    # リーチ状態を seat ごとに追跡する
    riichi_status: dict[int, dict] = {
        seat: {"declared": False, "declared_turn": None, "declared_tile": None}
        for seat in range(4)
    }

    for raw_index in range(1, action_event["raw_index"]):
        current_msg = kyoku[raw_index]["info"]["msg"]
        current_type = current_msg["type"]
        if current_type == "tsumo":
            _apply_draw(
                player_states,
                current_msg["actor"],
                _tile_code_to_id(current_msg["pai"]),
                player_index,
                visible_tiles_34,
            )
        elif current_type == "dahai":
            _apply_discard(
                player_states,
                current_msg["actor"],
                _tile_code_to_id(current_msg["pai"]),
                current_msg["tsumogiri"],
                player_index,
                visible_tiles_34,
            )
        elif current_type in {"chi", "pon", "daiminkan"}:
            _apply_open_call(player_states, current_msg, player_index, visible_tiles_34)
        elif current_type in {"ankan", "kakan"}:
            _apply_closed_call(player_states, current_msg, player_index, visible_tiles_34)
        elif current_type == "dora":
            indicator_id = _tile_code_to_id(current_msg["dora_marker"])
            dora_indicators.append(indicator_id)
            _add_visible_tiles(visible_tiles_34, [indicator_id])
        elif current_type == "reach_accepted":
            current_scores = list(current_msg["scores"])
            actor = current_msg["actor"]
            if player_states[actor]["discards"]:
                player_states[actor]["discards"][-1]["riichi"] = True
                player_states[actor]["discards"][-1]["label"] = _discard_label(
                    player_states[actor]["discards"][-1]
                )
            # リーチ成立時点でステータスを更新する
            riichi_tile_entry = player_states[actor]["discards"][-1] if player_states[actor]["discards"] else None
            riichi_status[actor] = {
                "declared": True,
                "declared_turn": len(player_states[actor]["discards"]),
                "declared_tile": riichi_tile_entry["name"] if riichi_tile_entry else None,
            }

    if msg["type"] == "tsumo":
        _apply_draw(
            player_states,
            msg["actor"],
            _tile_code_to_id(msg["pai"]),
            player_index,
            visible_tiles_34,
        )
    elif msg["type"] in {"chi", "pon"}:
        _apply_open_call(player_states, msg, player_index, visible_tiles_34)
    else:
        raise ValueError(f"Unsupported actionable event type: {msg['type']}")

    player_state = player_states[player_index]
    concealed_hand = _sort_tile_ids(player_state["concealed_hand"])
    hand_34 = _tile_ids_to_34_array(concealed_hand)
    dora_tiles = []
    for indicator_id in dora_indicators:
        dora_type = _indicator_type_to_dora_type(_tile_id_to_type(indicator_id))
        dora_tiles.append(TILE_NAMES[dora_type])

    state = {
        "hand": concealed_hand,
        "hand_34": hand_34,
        "hand_names": [_tile_id_to_name(tile_id) for tile_id in concealed_hand],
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
            str(seat): _sort_tile_ids(state["concealed_hand"])
            for seat, state in enumerate(player_states)
        },
        "visible_tiles_34": visible_tiles_34,
        "round_info": {
            "wind": ROUND_WIND_TEXT[start_msg["bakaze"]],
            "round_number": start_msg["kyoku"],
            "honba": start_msg["honba"],
            "riichi_sticks": start_msg["kyotaku"],
        },
        "scores": current_scores,
        "player_names": (
            list(player_names)
            if _normalize_player_names(player_names) is not None
            else [f"seat{seat}" for seat in range(4)]
        ),
        "has_draws": sum(hand_34) % 3 == 2,
        "result": _extract_result(start_msg),
        "riichi_status": {str(seat): info for seat, info in riichi_status.items()},
    }

    # この打牌時点で actor 以外がリーチ済みの場合のみ抜粋する
    resolved_player_names: list[str] = (
        list(player_names)
        if _normalize_player_names(player_names) is not None
        else [f"seat{seat}" for seat in range(4)]
    )
    opponents_riichi = [
        {
            "seat": seat,
            "player_ref": resolved_player_names[seat],
            "declared_turn": info["declared_turn"],
            "declared_tile": info["declared_tile"],
        }
        for seat, info in riichi_status.items()
        if info["declared"] and seat != player_index
    ]

    decision = {
        "round": _round_label(start_msg),
        "kyoku_index": kyoku_index,
        "raw_index": action_event["raw_index"],
        "action_index": action_index,
        "type": msg["type"],
        "actor": player_index,
        "actual_discard": _tile_code_to_text(msg.get("real_dahai")),
        "predicted_discards": _tile_codes_to_texts(list(msg.get("pred_dahai", []))),
        "tile": _tile_code_to_text(msg.get("pai")),
        "naga_candidates": action_event.get("naga_candidates", []),
        "naga_summary": action_event.get("naga_summary"),
        "actual_reach": action_event.get("actual_reach"),
        "reach_recommendation": action_event.get("reach_recommendation"),
        "call_kind": action_event.get("call_kind"),
        "call_label": action_event.get("call_label"),
        "call_recommendation": action_event.get("call_recommendation"),
        "summary": _event_brief(_round_label(start_msg), action_event, player_names),
        "opponents_riichi": opponents_riichi,
    }
    return state, decision

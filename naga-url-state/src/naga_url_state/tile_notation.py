# -*- coding: utf-8 -*-
from __future__ import annotations

import re
from dataclasses import dataclass


HONOR_TILES = {"東", "南", "西", "北", "白", "發", "中"}


@dataclass(frozen=True)
class TileToken:
    raw: str
    sideways: bool
    suit: str | None
    rank: str | None
    honor: str | None
    red: bool
    facedown: bool


def parse_tile_token(token: str) -> TileToken | None:
    raw = token.strip()
    if not raw:
        return None

    raw_lower = raw.lower()
    sideways = raw.endswith("(横)")
    if sideways:
        raw = raw[:-3]
        raw_lower = raw.lower()

    if raw == "伏せ牌":
        return TileToken(
            raw=token.strip(),
            sideways=sideways,
            suit=None,
            rank=None,
            honor=None,
            red=False,
            facedown=True,
        )

    if raw in HONOR_TILES:
        return TileToken(
            raw=token.strip(),
            sideways=sideways,
            suit=None,
            rank=None,
            honor=raw,
            red=False,
            facedown=False,
        )

    prefixed_match = re.fullmatch(r"r5([mps])", raw_lower)
    if prefixed_match:
        rank = "5"
        suit = prefixed_match.group(1)
        red = True
    else:
        match = re.fullmatch(r"([1-9]|0)([mps])(r?)", raw_lower)
        if not match:
            return None

        rank = match.group(1)
        suit = match.group(2)
        red = match.group(3) == "r" or rank == "0"
        if rank == "0":
            rank = "5"

    return TileToken(
        raw=token.strip(),
        sideways=sideways,
        suit=suit,
        rank=rank,
        honor=None,
        red=red,
        facedown=False,
    )


def format_tile_text(text: str) -> str:
    parts = text.split(" ")
    result: list[str] = []
    tile_buffer: list[TileToken] = []

    def flush_tiles() -> None:
        nonlocal tile_buffer
        if tile_buffer:
            formatted = format_tile_sequence(tile_buffer)
            if formatted:
                result.append(formatted)
            tile_buffer = []

    for part in parts:
        token = parse_tile_token(part)
        if token is not None:
            tile_buffer.append(token)
            continue

        flush_tiles()
        cleaned = part.strip()
        if cleaned:
            result.append(cleaned)

    flush_tiles()
    return _normalize_output_spacing(" ".join(result))


def format_tile_list(tokens: list[str]) -> str:
    parsed_tokens: list[TileToken] = []
    for token in tokens:
        parsed = parse_tile_token(token)
        if parsed is None:
            cleaned = [part.strip() for part in tokens if part and part.strip()]
            return " ".join(cleaned)
        parsed_tokens.append(parsed)
    return format_tile_sequence(parsed_tokens)


def format_meld_label(meld_type: str, tiles_text: list[str]) -> str:
    cleaned_tiles = [tile for tile in tiles_text if tile]
    if not cleaned_tiles:
        return ""

    if meld_type == "chi":
        called = parse_tile_token(cleaned_tiles[0])
        others = [parse_tile_token(tile) for tile in cleaned_tiles[1:]]
        if called is not None and all(token is not None for token in others):
            others_sorted = sorted(
                others,
                key=lambda token: (
                    token.suit or "",
                    int(token.rank or "0"),
                    token.honor or "",
                ),
            )
            digits = "".join(_rank_text(token) for token in [called, *others_sorted])
            if called.suit:
                return f"チー{digits}{called.suit}"

    first_tile = parse_tile_token(cleaned_tiles[0])
    normalized_first = _tile_label(first_tile) if first_tile is not None else cleaned_tiles[0]

    if meld_type == "pon":
        return f"ポン{normalized_first}"
    if meld_type == "ankan":
        return f"暗カン{normalized_first}"
    if meld_type == "minkan":
        return f"カン{normalized_first}"
    if meld_type == "kakan":
        return f"加カン{normalized_first}"
    if meld_type == "kita":
        return f"北抜き{normalized_first}"
    return format_tile_list(cleaned_tiles)


def format_tile_sequence(tokens: list[TileToken]) -> str:
    groups: list[str] = []
    concealed: list[TileToken] = []
    index = 0
    while index < len(tokens):
        meld = _match_meld(tokens, index)
        if meld is not None:
            if concealed:
                groups.append(_format_concealed_group(concealed))
                concealed = []
            label, length = meld
            groups.append(label)
            index += length
            continue

        concealed.append(tokens[index])
        index += 1

    if concealed:
        groups.append(_format_concealed_group(concealed))
    return " ".join(group for group in groups if group)


def _match_meld(tokens: list[TileToken], index: int) -> tuple[str, int] | None:
    if index + 4 <= len(tokens):
        four = tokens[index : index + 4]
        closed_kan = _format_closed_kan(four)
        if closed_kan is not None:
            return closed_kan, 4

        kan = _format_open_kan(four)
        if kan is not None:
            return kan, 4

    if index + 3 <= len(tokens):
        three = tokens[index : index + 3]
        pon = _format_pon(three)
        if pon is not None:
            return pon, 3

        chi = _format_chi(three)
        if chi is not None:
            return chi, 3

    return None


def _format_closed_kan(tokens: list[TileToken]) -> str | None:
    if len(tokens) != 4:
        return None
    if not (tokens[0].facedown and tokens[3].facedown):
        return None
    middle = tokens[1:3]
    if not all(_same_tile(middle[0], item) for item in middle[1:]):
        return None
    return f"暗カン{_tile_label(middle[0])}"


def _format_open_kan(tokens: list[TileToken]) -> str | None:
    if len(tokens) != 4:
        return None
    if sum(1 for token in tokens if token.sideways) != 1:
        return None
    if any(token.facedown for token in tokens):
        return None
    if not all(_same_tile(tokens[0], item) for item in tokens[1:]):
        return None
    return f"カン{_tile_label(tokens[0])}"


def _format_pon(tokens: list[TileToken]) -> str | None:
    if len(tokens) != 3:
        return None
    if sum(1 for token in tokens if token.sideways) != 1:
        return None
    if any(token.facedown for token in tokens):
        return None
    if not all(_same_tile(tokens[0], item) for item in tokens[1:]):
        return None
    return f"ポン{_tile_label(tokens[0])}"


def _format_chi(tokens: list[TileToken]) -> str | None:
    if len(tokens) != 3:
        return None
    if sum(1 for token in tokens if token.sideways) != 1:
        return None
    if any(token.facedown or token.honor for token in tokens):
        return None

    suits = {token.suit for token in tokens}
    if len(suits) != 1:
        return None

    numbers = sorted(int(token.rank) for token in tokens if token.rank is not None)
    if numbers != list(range(numbers[0], numbers[0] + 3)):
        return None

    called = next(token for token in tokens if token.sideways)
    others = sorted(
        (token for token in tokens if not token.sideways),
        key=lambda token: int(token.rank),
    )
    digits = "".join(_rank_text(token) for token in [called, *others])
    return f"チー{digits}{called.suit}"


def _format_concealed_group(tokens: list[TileToken]) -> str:
    chunks: list[str] = []
    suit = None
    suit_tokens: list[TileToken] = []

    def flush_digits() -> None:
        nonlocal suit, suit_tokens
        if suit is not None and suit_tokens:
            ordered = sorted(
                suit_tokens,
                key=lambda item: (int(item.rank or "0"), 0 if item.red else 1),
            )
            digits = "".join(_rank_text(token) for token in ordered)
            chunks.append(f"{digits}{suit}")
        suit = None
        suit_tokens = []

    for token in tokens:
        if token.facedown:
            flush_digits()
            chunks.append("伏せ牌")
            continue

        if token.honor:
            flush_digits()
            chunks.append(token.honor)
            continue

        if suit != token.suit:
            flush_digits()
            suit = token.suit

        suit_tokens.append(token)

    flush_digits()
    return "".join(chunks)


def _rank_text(token: TileToken) -> str:
    if token.red:
        return f"r{token.rank or '5'}"
    return token.rank or ""


def _tile_label(token: TileToken) -> str:
    if token.honor:
        return token.honor
    return f"{_rank_text(token)}{token.suit}"


def _same_tile(left: TileToken, right: TileToken) -> bool:
    return (
        left.facedown == right.facedown
        and left.honor == right.honor
        and left.suit == right.suit
        and left.rank == right.rank
        and left.red == right.red
    )


def _normalize_output_spacing(text: str) -> str:
    normalized = re.sub(r"\s+([･、。，．)\]])", r"\1", text)
    normalized = re.sub(r"([･、。，．])\s+", r"\1", normalized)
    normalized = re.sub(r"([([（])\s+", r"\1", normalized)
    normalized = re.sub(r"\s+([＋+])\s+", r" \1 ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip()

# -*- coding: utf-8 -*-
"""
riichi_status / opponents_riichi フィールドのテスト。

テスト用 pred データ (RIICHI_PRED_JSON):
  action_index=0: seat0 のツモ（リーチ前）
  seat1 が tsumo → reach → dahai("3p") → reach_accepted の順でリーチ成立
  action_index=1: seat0 のツモ（seat1 リーチ成立後）
    → riichi_status["1"].declared=True, declared_tile="3p"
    → opponents_riichi に seat1

tenhou URL ベーステスト:
  "r" プレフィックス付き捨て牌によるリーチ検出を確認する。
"""
import json
import urllib.parse
import unittest
from unittest.mock import patch

from naga_report_parser import (
    extract_naga_decision_state,
    parse_naga_report_bundle,
)
from naga_url_state import extract_url_state
from test_naga_report_parser import SAMPLE_HTML


# ------------------------------------------------------------------
# NAGA 形式のリーチ局面テスト用 pred データ
# seat0: 1m〜9m + 1p2p3p4p（13枚）
# seat1: 1s〜9s + 東南西北（13枚）
# seat2: 白白5p6p7p + 1m〜8m（13枚）
# seat3: 白9p9p9p + 1s〜5s + 1s2s3s4s（13枚）
# seat1 が 1s ツモ後にリーチ → 3p（存在しない牌だが tileCode は文字列で管理）
# ------------------------------------------------------------------

# リーチありのシンプルな pred データ
# reach → dahai → reach_accepted のシーケンスを含む
RIICHI_PRED_JSON = """[[
  {"info":{"msg":{"type":"start_kyoku","bakaze":"E","kyoku":1,"honba":0,"kyotaku":0,"oya":0,
    "scores":[25000,25000,25000,25000],"dora_marker":"9s",
    "tehais":[
      ["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","2p","3p","4p"],
      ["2p","3p","4p","5p","6p","7p","8p","9p","1s","2s","3s","4s","5s"],
      ["1m","2m","3m","4m","5m","6m","7m","8m","9m","E","S","W","N"],
      ["1m","2m","3m","4m","5m","6m","7m","8m","9m","E","S","W","N"]
    ]}}},
  {"info":{"msg":{"type":"tsumo","actor":0,"pai":"5p","real_dahai":"9m","pred_dahai":["9m"],"left_hai_num":69,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":0,"pai":"9m","tsumogiri":false,"left_hai_num":69,"reached":false}}},
  {"info":{"msg":{"type":"reach","actor":1,"left_hai_num":68,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":1,"pai":"9p","tsumogiri":false,"left_hai_num":68,"reached":false}}},
  {"info":{"msg":{"type":"reach_accepted","actor":1,"scores":[25000,24000,25000,25000],"deltas":[0,-1000,0,0],"left_hai_num":68,"reached":false}}},
  {"info":{"msg":{"type":"tsumo","actor":2,"pai":"5p","real_dahai":"N","pred_dahai":["N"],"left_hai_num":67,"reached":false}}}
]]
"""

RIICHI_HTML = f"""<html><body><script>
const pred = {RIICHI_PRED_JSON};
const playerInfo = {{"name":["A","B","C","D"],"dan":["1段","2段","3段","4段"],"rate":[1500,1500,1500,1500],"umaoka":[0,0,0,0]}};
const haihuId = "test-riichi";
const reportInfo = {{"hanchan":true,"custom_haihu":false}};
</script></body></html>"""


# ------------------------------------------------------------------
# tenhou URL ヘルパー
# ------------------------------------------------------------------
def _make_tenhou_url(log: list) -> str:
    payload = {
        "title": ["", ""],
        "name": ["A", "B", "C", "D"],
        "rule": {"disp": "鳳南喰赤", "aka": 1},
        "log": log,
    }
    return "https://tenhou.net/6/#json=" + urllib.parse.quote(
        json.dumps(payload, ensure_ascii=False), safe=""
    )


# リーチなし局面（全 seat がシンプルに捨てるだけ）
_NO_RIICHI_KYOKU = [
    [0, 0, 0],
    [25000, 25000, 25000, 25000],
    [26],
    [],
    # seat0 手牌 (13枚) — 136形式
    [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48],
    [52],       # draws
    [52],       # discards (通常捨て)
    # seat1
    [1, 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49],
    [53],
    [53],
    # seat2
    [2, 6, 10, 14, 18, 22, 26, 30, 34, 38, 42, 46, 50],
    [54],
    [54],
    # seat3
    [3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 43, 47, 51],
    [55],
    [55],
]

# seat0 がリーチする tenhou 局面（"r" プレフィックス捨て牌）
# hand: 1〜9m + 東南西北 (13枚) → 純チャン一気通貫想定外でも rXX の確認用
_RIICHI_TENHOU_KYOKU = [
    [0, 0, 0],
    [25000, 25000, 25000, 25000],
    [26],
    [],
    # seat0: 1m1m1m + 2m3m4m + 5m6m7m + 8m9m9m = 12枚 → draws で1枚追加 → 13枚手牌に9m追加
    [0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 32, 32],
    [36, 56],           # draws: 一枚ツモ後にリーチ捨て
    ["r36", 56],        # discards: r36 = リーチで 4m を切る（tile_id=36 → "4m"）, その後 56
    # seat1
    [1, 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49],
    [53],
    [53],
    # seat2
    [2, 6, 10, 14, 18, 22, 26, 30, 34, 38, 42, 46, 50],
    [54],
    [54],
    # seat3
    [3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 43, 47, 51],
    [55],
    [55],
]


# ==================================================================
# テスト: tenhou URL — リーチなし
# ==================================================================
class TenhouNoRiichiStatusTest(unittest.TestCase):
    """リーチなし局面: 全 seat が declared=False"""

    def setUp(self):
        url = _make_tenhou_url([_NO_RIICHI_KYOKU])
        output = extract_url_state(url=url)
        self.riichi_status = output["game_state"]["riichi_status"]

    def test_riichi_status_key_exists(self):
        url = _make_tenhou_url([_NO_RIICHI_KYOKU])
        out = extract_url_state(url=url)
        self.assertIn("riichi_status", out["game_state"])

    def test_all_seats_not_declared(self):
        for seat_str in ["0", "1", "2", "3"]:
            with self.subTest(seat=seat_str):
                self.assertFalse(
                    self.riichi_status[seat_str]["declared"],
                    f"seat {seat_str} should not be declared",
                )

    def test_all_declared_turn_is_null(self):
        for seat_str in ["0", "1", "2", "3"]:
            with self.subTest(seat=seat_str):
                self.assertIsNone(self.riichi_status[seat_str]["declared_turn"])

    def test_all_declared_tile_is_null(self):
        for seat_str in ["0", "1", "2", "3"]:
            with self.subTest(seat=seat_str):
                self.assertIsNone(self.riichi_status[seat_str]["declared_tile"])


# ==================================================================
# テスト: tenhou URL — リーチあり
# ==================================================================
class TenhouRiichiStatusTest(unittest.TestCase):
    """tenhou URL: seat0 が "r" プレフィックス牌でリーチ宣言する局面"""

    def setUp(self):
        url = _make_tenhou_url([_RIICHI_TENHOU_KYOKU])
        output = extract_url_state(url=url)
        self.riichi_status = output["game_state"]["riichi_status"]

    def test_seat0_declared(self):
        self.assertTrue(self.riichi_status["0"]["declared"])

    def test_seat0_declared_tile_is_not_null(self):
        self.assertIsNotNone(self.riichi_status["0"]["declared_tile"])

    def test_seat0_declared_turn_is_positive(self):
        self.assertIsNotNone(self.riichi_status["0"]["declared_turn"])
        self.assertGreater(self.riichi_status["0"]["declared_turn"], 0)

    def test_other_seats_not_declared(self):
        for seat_str in ["1", "2", "3"]:
            with self.subTest(seat=seat_str):
                self.assertFalse(self.riichi_status[seat_str]["declared"])


# ==================================================================
# テスト: NAGA pred — リーチなし（action_index=0、reach_accepted前）
# ==================================================================
class NagaNoRiichiStatusTest(unittest.TestCase):
    """NAGA局面 action_index=0: リーチ前なので全 seat が declared=False"""

    def setUp(self):
        bundle = parse_naga_report_bundle(SAMPLE_HTML)
        with patch("naga_url_state.fetch_naga_report_bundle", return_value=bundle):
            output = extract_url_state(
                url="https://naga.dmv.nico/htmls/sample.html",
                round_spec="南1局",
                action=0,
            )
        self.game_state = output["game_state"]
        self.decision_context = output["decision_context"]
        self.riichi_status = self.game_state["riichi_status"]

    def test_riichi_status_field_exists(self):
        self.assertIn("riichi_status", self.game_state)

    def test_riichi_status_has_all_four_seats(self):
        self.assertEqual(set(self.riichi_status.keys()), {"0", "1", "2", "3"})

    def test_all_seats_not_declared(self):
        for seat_str in ["0", "1", "2", "3"]:
            with self.subTest(seat=seat_str):
                self.assertFalse(self.riichi_status[seat_str]["declared"])

    def test_opponents_riichi_field_exists(self):
        self.assertIn("opponents_riichi", self.decision_context)

    def test_opponents_riichi_is_empty_before_reach(self):
        self.assertEqual(self.decision_context["opponents_riichi"], [])


# ==================================================================
# テスト: NAGA pred — リーチあり（専用 HTML）
# ==================================================================
class NagaRiichiStatusTest(unittest.TestCase):
    """NAGA専用 pred: seat1 が 9p でリーチ → action_index=1（seat2 ツモ）時点で確認"""

    def setUp(self):
        bundle = parse_naga_report_bundle(RIICHI_HTML)
        with patch("naga_url_state.fetch_naga_report_bundle", return_value=bundle):
            output = extract_url_state(
                url="https://naga.dmv.nico/htmls/riichi-test.html",
                round_spec="東1局",
                action=1,
            )
        self.game_state = output["game_state"]
        self.decision_context = output["decision_context"]
        self.riichi_status = self.game_state["riichi_status"]

    def test_riichi_status_field_exists(self):
        self.assertIn("riichi_status", self.game_state)

    def test_riichi_status_has_all_four_seats(self):
        self.assertEqual(set(self.riichi_status.keys()), {"0", "1", "2", "3"})

    def test_seat1_declared(self):
        self.assertTrue(self.riichi_status["1"]["declared"])

    def test_seat1_declared_tile_is_9p(self):
        self.assertEqual(self.riichi_status["1"]["declared_tile"], "9p")

    def test_seat1_declared_turn_is_positive(self):
        self.assertIsNotNone(self.riichi_status["1"]["declared_turn"])
        self.assertGreater(self.riichi_status["1"]["declared_turn"], 0)

    def test_other_seats_not_declared(self):
        for seat_str in ["0", "2", "3"]:
            with self.subTest(seat=seat_str):
                self.assertFalse(self.riichi_status[seat_str]["declared"])


# ==================================================================
# テスト: opponents_riichi — actor 以外のリーチが入る
# ==================================================================
class NagaOpponentsRiichiTest(unittest.TestCase):
    """NAGA専用 pred action_index=1: actor=seat2、seat1 がリーチ済み"""

    def setUp(self):
        bundle = parse_naga_report_bundle(RIICHI_HTML)
        with patch("naga_url_state.fetch_naga_report_bundle", return_value=bundle):
            output = extract_url_state(
                url="https://naga.dmv.nico/htmls/riichi-test.html",
                round_spec="東1局",
                action=1,
            )
        self.decision_context = output["decision_context"]
        self.opponents_riichi = self.decision_context["opponents_riichi"]

    def test_opponents_riichi_field_exists(self):
        self.assertIn("opponents_riichi", self.decision_context)

    def test_opponents_riichi_contains_seat1(self):
        seats = [entry["seat"] for entry in self.opponents_riichi]
        self.assertIn(1, seats)

    def test_opponents_riichi_does_not_contain_actor(self):
        actor = self.decision_context["actor"]
        seats = [entry["seat"] for entry in self.opponents_riichi]
        self.assertNotIn(actor, seats)

    def test_opponents_riichi_entry_has_required_fields(self):
        for entry in self.opponents_riichi:
            with self.subTest(seat=entry["seat"]):
                self.assertIn("seat", entry)
                self.assertIn("player_ref", entry)
                self.assertIn("declared_turn", entry)
                self.assertIn("declared_tile", entry)

    def test_opponents_riichi_seat1_declared_tile(self):
        seat1_entry = next(
            (e for e in self.opponents_riichi if e["seat"] == 1), None
        )
        self.assertIsNotNone(seat1_entry)
        self.assertEqual(seat1_entry["declared_tile"], "9p")


# ==================================================================
# テスト: actor 自身のリーチは opponents_riichi に含まれない
# ==================================================================
class ActorNotInOpponentsRiichiTest(unittest.TestCase):
    """actor は opponents_riichi に入らない: extract_naga_decision_state で直接検証"""

    def test_actor_not_in_opponents(self):
        bundle = parse_naga_report_bundle(RIICHI_HTML)
        pred = bundle["pred"]
        player_names = ["A", "B", "C", "D"]
        # action_index=1: actor=seat2, seat1 リーチ済み
        state, decision = extract_naga_decision_state(
            pred, "東1局", 1, player_names=player_names
        )
        actor = decision["actor"]
        for entry in decision["opponents_riichi"]:
            self.assertNotEqual(
                entry["seat"], actor,
                f"actor(seat{actor}) must not appear in opponents_riichi",
            )


if __name__ == "__main__":
    unittest.main()

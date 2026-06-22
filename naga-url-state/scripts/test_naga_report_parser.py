# -*- coding: utf-8 -*-
import json
import socket
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from naga_report_parser import (
    build_custom_haihu_url,
    extract_naga_decision_state,
    fetch_naga_report_bundle,
    format_huro_choice_label,
    list_naga_events,
    list_rounds,
    parse_naga_report_html,
    parse_naga_report_bundle,
    resolve_naga_query,
    resolve_round_index,
)
from tenhou_parser import extract_game_state, parse_tenhou_url


SAMPLE_PRED_JSON = """[[
  {"info":{"msg":{"type":"start_kyoku","bakaze":"S","kyoku":1,"honba":0,"kyotaku":0,"oya":0,"scores":[25000,25000,25000,25000],"dora_marker":"9s","tehais":[["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","2p","3p","4p"],["1s","2s","3s","4s","5s","6s","7s","8s","9s","E","S","W","N"],["C","C","5p","6p","7p","1m","2m","3m","4m","5m","6m","7m","8m"],["C","9p","9p","9p","1s","1s","2s","2s","3s","3s","4s","4s","5s"]]}}},
  {"info":{"msg":{"type":"tsumo","actor":0,"pai":"5p","real_dahai":"4p","pred_dahai":["4p","1p"],"left_hai_num":69,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":0,"pai":"4p","tsumogiri":false,"left_hai_num":69,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":3,"pai":"C","tsumogiri":false,"left_hai_num":68,"reached":false}},"huro":{"2":[{"0":5,"4":9994},{"0":4,"4":9995}]}},
  {"info":{"msg":{"type":"pon","actor":2,"target":3,"pai":"C","consumed":["C","C"],"real_dahai":"8m","pred_dahai":["8m"],"left_hai_num":68,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":2,"pai":"8m","tsumogiri":false,"left_hai_num":68,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":3,"pai":"8p","tsumogiri":true,"left_hai_num":67,"reached":false}}},
  {"info":{"msg":{"type":"daiminkan","actor":2,"target":3,"pai":"8p","consumed":["8p","8p","8p"],"left_hai_num":67,"reached":false}}},
  {"info":{"msg":{"type":"tsumo","actor":2,"pai":"4m","real_dahai":"4m","pred_dahai":["4m"],"left_hai_num":66,"reached":false}}},
  {"info":{"msg":{"type":"tsumo","actor":1,"pai":"5s","real_dahai":"7p","pred_dahai":["7p"],"left_hai_num":65,"reached":false}},"reach":[7500,2500]},
  {"info":{"msg":{"type":"reach","actor":1,"left_hai_num":65,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":1,"pai":"7p","tsumogiri":false,"left_hai_num":65,"reached":false}}},
  {"info":{"msg":{"type":"reach_accepted","actor":1,"scores":[25000,24000,25000,25000],"deltas":[0,-1000,0,0],"left_hai_num":65,"reached":false}}},
  {"info":{"msg":{"type":"tsumo","actor":2,"pai":"4m","real_dahai":"4p","pred_dahai":["4p"],"left_hai_num":64,"reached":false}}},
  {"info":{"msg":{"type":"dahai","actor":2,"pai":"4p","tsumogiri":false,"left_hai_num":64,"reached":false}}}
]]
"""

SAMPLE_PLAYER_INFO = {
    "name": ["Alice", "Bob", "Carol", "Dave"],
    "dan": ["7段", "8段", "9段", "10段"],
    "rate": [1800.5, 1750.25, 1900.0, 2001.75],
    "umaoka": [0, 5, -5, 10],
}

SAMPLE_REPORT_INFO = {
    "hanchan": True,
    "custom_haihu": True,
    "use_dan_pt_allocation": True,
    "dan_pt_allocation": [[1, 0, 0, -1], [0, 1, -1, 0]],
    "raw_score_ratio": 1.0,
}

SAMPLE_CUSTOM_HAIHU_ROUND = [
    [0, 0, 0],
    [25000, 25000, 25000, 25000],
    [26],
    [],
    [39, 16, 25, 42, 31, 32, 24, 11, 33, 34, 14, 27, 43],
    [45],
    [],
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 15],
    [],
    [],
    [17, 18, 19, 20, 21, 22, 23, 28, 29, 30, 31, 35, 36],
    [],
    [],
    [37, 38, 40, 41, 44, 46, 47, 48, 49, 50, 51, 52, 53],
    [],
    [],
]

SAMPLE_HTML = f"""<html><body><script>
const pred = {SAMPLE_PRED_JSON};
const playerInfo = {json.dumps(SAMPLE_PLAYER_INFO, ensure_ascii=False)};
const haihuId = "sample-haihu-id";
const reportInfo = {json.dumps(SAMPLE_REPORT_INFO, ensure_ascii=False)};
let customHaihu;
try {{
customHaihu = {json.dumps([SAMPLE_PRED_JSON], ensure_ascii=False)};
}} catch (error) {{
customHaihu = [];
}}
</script></body></html>"""


class NagaReportParserTest(unittest.TestCase):
    def test_fetch_naga_report_bundle_wraps_http_error(self) -> None:
        error = HTTPError(
            url="https://naga.dmv.nico/htmls/missing.html",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=None,
        )
        with patch("naga_report_parser.urlopen", side_effect=error):
            with self.assertRaisesRegex(ValueError, "HTTP 404"):
                fetch_naga_report_bundle("https://naga.dmv.nico/htmls/missing.html")

    def test_fetch_naga_report_bundle_wraps_timeout(self) -> None:
        with patch("naga_report_parser.urlopen", side_effect=URLError(socket.timeout())):
            with self.assertRaisesRegex(ValueError, "タイムアウト"):
                fetch_naga_report_bundle("https://naga.dmv.nico/htmls/slow.html")

    def test_parse_rounds_and_round_resolution(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        rounds = list_rounds(pred)
        self.assertEqual(rounds[0]["round"], "南1局0本場")
        self.assertEqual(resolve_round_index(pred, "南1局"), 0)
        self.assertEqual(resolve_round_index(pred, "S1-0"), 0)

    def test_list_events_assigns_action_index(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        events = list_naga_events(pred[0])
        actionable = [event for event in events if event["can_analyze"]]
        self.assertEqual([event["type"] for event in actionable], ["tsumo", "pon", "tsumo", "tsumo", "tsumo"])
        self.assertEqual(actionable[0]["action_index"], 0)
        self.assertEqual(actionable[1]["action_index"], 1)
        self.assertEqual(events[4]["tile"], "中")
        self.assertEqual(events[8]["tile"], "4m")
        self.assertEqual(events[9]["actual_discard"], "7p")

    def test_list_events_extracts_reach_and_call_recommendations(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        events = list_naga_events(pred[0], player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertEqual(events[4]["call_recommendation"]["recommended_action"], "pon")
        self.assertEqual(events[4]["call_recommendation"]["recommended_label"], "ポン中")
        self.assertAlmostEqual(events[4]["call_recommendation"]["share"], 99.94)
        self.assertTrue(events[9]["actual_reach"])
        self.assertTrue(events[9]["reach_recommendation"]["recommended"])
        self.assertAlmostEqual(events[9]["reach_recommendation"]["share"], 75.0)

    def test_format_huro_choice_label_distinguishes_multiple_chi_shapes(self) -> None:
        self.assertEqual(format_huro_choice_label(1, called_tile_text="2p"), "34pチー")
        self.assertEqual(format_huro_choice_label(2, called_tile_text="2p"), "13pチー")
        self.assertEqual(format_huro_choice_label(2, called_tile_text="4m"), "35mチー")

    def test_list_events_formats_multi_chi_call_options_on_discard(self) -> None:
        pred = [[
            {
                "info": {
                    "msg": {
                        "type": "start_kyoku",
                        "bakaze": "E",
                        "kyoku": 1,
                        "honba": 0,
                        "kyotaku": 0,
                        "oya": 0,
                        "scores": [25000, 25000, 25000, 25000],
                        "dora_marker": "1m",
                        "tehais": [["1m"] * 13, ["2m"] * 13, ["3m"] * 13, ["4m"] * 13],
                    }
                }
            },
            {
                "info": {"msg": {"type": "dahai", "actor": 2, "pai": "4m", "tsumogiri": True}},
                "huro": {"3": [{"0": 5616, "1": 1710, "2": 2673}]},
            },
        ]]

        events = list_naga_events(pred[0], player_names=SAMPLE_PLAYER_INFO["name"])
        recommendation = events[1]["call_recommendations"]["3"]
        self.assertEqual(recommendation["recommended_label"], "スルー")
        self.assertEqual(
            [option["display_label"] for option in recommendation["options"]],
            ["スルー", "35mチー", "56mチー"],
        )
        self.assertIn("35mチー", events[1]["summary"])
        self.assertIn("56mチー", events[1]["summary"])

    def test_extract_tsumo_decision_state(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        state, decision = extract_naga_decision_state(pred, "南1局", 0)
        self.assertEqual(decision["type"], "tsumo")
        self.assertEqual(decision["actual_discard"], "4p")
        self.assertEqual(sum(state["hand_34"]), 14)
        self.assertEqual(state["hand_names"][-2:], ["4p", "5p"])

    def test_extract_pon_decision_state(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        state, decision = extract_naga_decision_state(pred, "南1局", 1)
        self.assertEqual(decision["type"], "pon")
        self.assertEqual(decision["actual_discard"], "8m")
        self.assertEqual(decision["call_recommendation"]["recommended_action"], "pon")
        self.assertAlmostEqual(decision["call_recommendation"]["share"], 99.94)
        self.assertEqual(sum(state["hand_34"]), 11)
        self.assertEqual(state["player_melds"][0]["type"], "pon")
        self.assertEqual(state["player_melds"][0]["tiles_text"], ["中", "中", "中"])
        self.assertEqual(state["all_player_discards"]["3"], ["中"])

    def test_extract_tsumo_decision_state_includes_reach_recommendation(self) -> None:
        pred = [[
            {
                "info": {
                    "msg": {
                        "type": "start_kyoku",
                        "bakaze": "E",
                        "kyoku": 1,
                        "honba": 0,
                        "kyotaku": 0,
                        "oya": 0,
                        "scores": [25000, 25000, 25000, 25000],
                        "dora_marker": "1m",
                        "tehais": [
                            ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "1p", "2p", "3p", "4p"],
                            ["1s"] * 13,
                            ["2s"] * 13,
                            ["E"] * 13,
                        ],
                    }
                }
            },
            {
                "info": {
                    "msg": {
                        "type": "tsumo",
                        "actor": 0,
                        "pai": "5p",
                        "real_dahai": "4p",
                        "pred_dahai": ["4p"],
                    }
                },
                "reach": [7500, 2500],
            },
            {"info": {"msg": {"type": "reach", "actor": 0}}},
            {"info": {"msg": {"type": "dahai", "actor": 0, "pai": "4p", "tsumogiri": False}}},
            {
                "info": {
                    "msg": {
                        "type": "reach_accepted",
                        "actor": 0,
                        "scores": [24000, 25000, 25000, 25000],
                        "deltas": [-1000, 0, 0, 0],
                    }
                }
            },
        ]]

        state, decision = extract_naga_decision_state(pred, "東1局", 0)
        self.assertEqual(decision["type"], "tsumo")
        self.assertTrue(decision["actual_reach"])
        self.assertTrue(decision["reach_recommendation"]["recommended"])
        self.assertAlmostEqual(decision["reach_recommendation"]["share"], 75.0)
        self.assertEqual(sum(state["hand_34"]), 14)

    def test_parse_naga_report_bundle(self) -> None:
        bundle = parse_naga_report_bundle(SAMPLE_HTML)

        self.assertEqual(bundle["pred"], parse_naga_report_html(SAMPLE_HTML))
        self.assertEqual(bundle["player_info"]["name"], ["Alice", "Bob", "Carol", "Dave"])
        self.assertEqual(bundle["player_info"]["dan"], ["7段", "8段", "9段", "10段"])
        self.assertEqual(bundle["player_info"]["rate"], [1800.5, 1750.25, 1900.0, 2001.75])
        self.assertEqual(bundle["player_info"]["umaoka"], [0, 5, -5, 10])
        self.assertEqual(bundle["haihu_id"], "sample-haihu-id")
        self.assertTrue(bundle["report_info"]["custom_haihu"])
        self.assertEqual(bundle["report_info"]["raw_score_ratio"], 1.0)
        self.assertEqual(bundle["custom_haihu"], [bundle["pred"]])

    def test_resolve_query_by_discard(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "Aliceの南1局の4p切り", player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 0)
        self.assertIn("Alice", resolved["message"])

    def test_resolve_query_by_short_player_label(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "Aの南1局の4p切り", player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 0)
        self.assertIn("Alice", resolved["message"])

    def test_resolve_query_by_draw_and_discard(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(
            pred,
            "Aliceが南1局で5pをツモって4pを切ったところ",
            player_names=SAMPLE_PLAYER_INFO["name"],
        )
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 0)
        self.assertIn("Alice", resolved["message"])

    def test_resolve_query_by_discard_then_draw(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(
            pred,
            "Aliceの南1局の4p切りで5pツモの場面",
            player_names=SAMPLE_PLAYER_INFO["name"],
        )
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 0)

    def test_resolve_query_returns_ambiguous_candidates_with_player_ids(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "南1局の4p切り", player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertFalse(resolved["resolved"])
        self.assertGreaterEqual(len(resolved["candidates"]), 2)
        self.assertTrue(any("Alice" in candidate for candidate in resolved["candidates"]))
        self.assertTrue(any("Carol" in candidate for candidate in resolved["candidates"]))
        self.assertEqual(resolved["assistant_guidance"]["preferred_reply"], "option_id")
        self.assertEqual(resolved["candidate_items"][0]["option_id"], 1)
        self.assertEqual(resolved["candidate_items"][0]["actor_code"], "A")
        self.assertIn("Alice", resolved["candidate_items"][0]["summary"])
        self.assertNotIn("action ", resolved["candidate_items"][0]["summary"])

    def test_resolve_query_returns_clarification_hints_for_ambiguous_candidates(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "南1局の4p切り", player_names=SAMPLE_PLAYER_INFO["name"])

        self.assertFalse(resolved["resolved"])
        first = resolved["candidate_items"][0]
        self.assertEqual(first["turn_number"], 1)
        self.assertEqual(first["incoming_tile"], "5p")
        self.assertEqual(first["hand_before_action"], "123456789m1234p")
        self.assertEqual(first["hand_after_action"], "123456789m12345p")
        self.assertIn("1巡目", first["clarification_hint"])
        self.assertIn("123456789m1234p", first["clarification_hint"])

    def test_resolve_query_by_call_tile(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "南1局の中ポン", player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 1)

    def test_resolve_query_by_marker_after(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "南1局の大明槓の直後", player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 2)

    def test_resolve_query_by_reach_before(self) -> None:
        pred = parse_naga_report_html(SAMPLE_HTML)

        resolved = resolve_naga_query(pred, "南1局のリーチ前の7p切り", player_names=SAMPLE_PLAYER_INFO["name"])
        self.assertTrue(resolved["resolved"])
        self.assertEqual(resolved["action_index"], 3)

    def test_resolve_query_accepts_r5_and_legacy_zero_notation(self) -> None:
        pred = [[
            {
                "info": {
                    "msg": {
                        "type": "start_kyoku",
                        "bakaze": "S",
                        "kyoku": 1,
                        "honba": 0,
                        "kyotaku": 0,
                        "oya": 0,
                        "scores": [25000, 25000, 25000, 25000],
                        "dora_marker": "1m",
                        "tehais": [
                            ["1m"] * 13,
                            ["1p"] * 13,
                            ["1s"] * 13,
                            ["E"] * 13,
                        ],
                    }
                }
            },
            {
                "info": {
                    "msg": {
                        "type": "tsumo",
                        "actor": 0,
                        "pai": "5mr",
                        "real_dahai": "5mr",
                        "pred_dahai": ["5mr", "6m"],
                    }
                }
            },
        ]]

        resolved_r5 = resolve_naga_query(pred, "南1局のr5m切り", player_names=SAMPLE_PLAYER_INFO["name"])
        resolved_zero = resolve_naga_query(pred, "南1局の0m切り", player_names=SAMPLE_PLAYER_INFO["name"])
        resolved_legacy = resolve_naga_query(pred, "南1局の5mr切り", player_names=SAMPLE_PLAYER_INFO["name"])

        self.assertTrue(resolved_r5["resolved"])
        self.assertTrue(resolved_zero["resolved"])
        self.assertTrue(resolved_legacy["resolved"])
        self.assertEqual(resolved_r5["action_index"], 0)
        self.assertEqual(resolved_zero["action_index"], 0)
        self.assertEqual(resolved_legacy["action_index"], 0)

    def test_list_events_tolerates_unknown_real_discard_in_tsumo(self) -> None:
        kyoku = [
            {
                "info": {
                    "msg": {
                        "type": "start_kyoku",
                        "bakaze": "E",
                        "kyoku": 1,
                        "honba": 0,
                        "kyotaku": 0,
                        "oya": 0,
                        "scores": [25000, 25000, 25000, 25000],
                        "dora_marker": "1m",
                        "tehais": [
                            ["1m"] * 13,
                            ["1p"] * 13,
                            ["1s"] * 13,
                            ["E"] * 13,
                        ],
                    }
                }
            },
            {
                "info": {
                    "msg": {
                        "type": "tsumo",
                        "actor": 0,
                        "pai": "2m",
                        "real_dahai": "?",
                        "pred_dahai": ["3m", "4m"],
                    }
                }
            },
            {
                "info": {
                    "msg": {
                        "type": "kakan",
                        "actor": 0,
                        "target": 1,
                        "pai": "3m",
                        "consumed": ["3m", "3m", "3m"],
                    }
                }
            },
        ]

        events = list_naga_events(kyoku, player_names=SAMPLE_PLAYER_INFO["name"])

        self.assertIsNone(events[1]["actual_discard"])
        self.assertFalse(events[1]["can_analyze"])
        self.assertIn("?", events[1]["summary"])

    def test_build_custom_haihu_url_reuses_round_with_target_only_names(self) -> None:
        url = build_custom_haihu_url(
            [SAMPLE_CUSTOM_HAIHU_ROUND],
            player_names=SAMPLE_PLAYER_INFO["name"],
            focus_seat=2,
            display_mode="target_only",
            round_index=0,
            title="NAGA 南1局",
        )

        payload = parse_tenhou_url(url)
        self.assertEqual(payload["name"], ["Aさん", "Bさん", "Carol", "Dさん"])
        self.assertEqual(payload["title"], ["NAGA 南1局", ""])
        self.assertEqual(len(payload["log"]), 1)

        state = extract_game_state(payload, player_index=2)
        self.assertEqual(state["player_names"], ["Aさん", "Bさん", "Carol", "Dさん"])
        self.assertEqual(sum(state["hand_34"]), 13)


if __name__ == "__main__":
    unittest.main()

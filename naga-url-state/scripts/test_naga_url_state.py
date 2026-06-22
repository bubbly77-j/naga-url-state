# -*- coding: utf-8 -*-
import json
import urllib.parse
import unittest
from unittest.mock import patch

from naga_report_parser import parse_naga_report_bundle
from naga_url_state import extract_url_state
from test_naga_report_parser import SAMPLE_HTML


FULL_LOG_URL = (
    "https://tenhou.net/6/#json=%7B%22title%22%3A%5B%22%22,%22%22%5D,%22name%22%3A%5B%22%E3%81%8F%E3%81%A3%E3%81%A1%E3%82%83%E3%81%8D%22,%22%EC%A3%BC%EC%9B%90%EC%9D%B4%22,%22%E6%9D%B1%E6%9D%A1inu%E6%83%87%22,%22%E4%B8%80%E3%83%8E%E7%80%AC%E7%BE%8E%E7%A9%BA46%22%5D,%22rule%22%3A%7B%22disp%22%3A%22%E9%B3%B3%E5%8D%97%E5%96%B0%E8%B5%A4%22,%22aka%22%3A1%7D,%22log%22%3A%5B%5B%5B0,0,0%5D,%5B25000,25000,25000,25000%5D,%5B26%5D,%5B%5D,%5B39,16,25,42,31,32,24,11,33,34,14,27,43%5D,%5B45,12,14,47,18,32,31,17,36,24,29,34,%22p141414%22%5D,%5B42,43,45,60,11,39,32,31,31,36,60,34,12%5D,%5B28,36,42,24,35,18,19,46,44,18,22,15,17%5D,%5B16,26,31,29,43,23,13,13,12,44,%22c343536%22,27%5D,%5B46,44,60,60,42,19,60,60,60,60,43%5D,%5B31,43,23,12,29,43,11,16,41,39,45,21,37%5D,%5B26,%2243p4343%22,45,16,46,22,38,34,37,17,21,24%5D,%5B29,31,41,26,60,12,11,60,60,16,60,21%5D,%5B38,42,37,46,28,22,51,25,17,15,47,47,18%5D,%5B52,47,39,28,36,44,11,35,23,15,45,14%5D,%5B42,22,46,25,60,60,60,60,28,28,60,60%5D,%5B%22%E5%92%8C%E4%BA%86%22,%5B-1000,2000,-500,-500%5D,%5B1,1,1,%2230%E7%AC%A62%E9%A3%9B500-1000%E7%82%B9%22%5D%5D%5D%5D%7D"
)


class NagaUrlStateTest(unittest.TestCase):
    def test_extract_tenhou_url_state(self) -> None:
        output = extract_url_state(url=FULL_LOG_URL)

        self.assertEqual(output["source"], "tenhou_url")
        self.assertEqual(output["game_state"]["round"], "東1局0本場")
        self.assertEqual(output["game_state"]["hand"], "678m4457p234s")
        self.assertEqual(output["game_state"]["melds_display"], ["ポン4m"])

    def test_extract_naga_url_state(self) -> None:
        bundle = parse_naga_report_bundle(SAMPLE_HTML)
        with patch("naga_url_state.fetch_naga_report_bundle", return_value=bundle):
            output = extract_url_state(
                url="https://naga.dmv.nico/htmls/sample.html",
                round_spec="南1局",
                action=1,
            )

        self.assertEqual(output["source"], "naga_report")
        self.assertEqual(output["game_state"]["hand"], "12345678m567p")
        self.assertEqual(output["decision_context"]["actual_discard"], "8m")
        self.assertEqual(
            output["decision_context"]["call_recommendation"]["recommended_label"],
            "ポン中",
        )

    def test_extract_naga_url_state_includes_hand_before_action_for_tsumo(self) -> None:
        bundle = parse_naga_report_bundle(SAMPLE_HTML)
        with patch("naga_url_state.fetch_naga_report_bundle", return_value=bundle):
            output = extract_url_state(
                url="https://naga.dmv.nico/htmls/sample.html",
                round_spec="南1局",
                action=0,
            )

        self.assertEqual(output["game_state"]["hand"], "123456789m12345p")
        self.assertEqual(output["game_state"]["hand_before_action"], "123456789m1234p")
        self.assertEqual(output["game_state"]["incoming_tile"], "5p")
        self.assertEqual(output["game_state"]["turn_number"], 1)

    def test_extract_tenhou_url_state_formats_red_five_with_r_prefix(self) -> None:
        payload = {
            "title": ["", ""],
            "name": ["A", "B", "C", "D"],
            "rule": {"disp": "鳳南喰赤", "aka": 1},
            "log": [[
                [0, 0, 0],
                [25000, 25000, 25000, 25000],
                [16],
                [],
                [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48],
                [],
                [],
                [1, 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49],
                [],
                [],
                [2, 6, 10, 14, 18, 22, 26, 30, 34, 38, 42, 46, 50],
                [],
                [],
                [3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 43, 47, 51],
                [],
                [],
            ]],
        }
        url = "https://tenhou.net/6/#json=" + urllib.parse.quote(
            json.dumps(payload, ensure_ascii=False),
            safe="",
        )

        output = extract_url_state(url=url)

        self.assertEqual(output["game_state"]["hand"], "1234r56789m1234p")

    def test_naga_tile_id_names_use_r_prefix(self) -> None:
        from tenhou_parser import tile_id_to_name

        self.assertEqual(tile_id_to_name(51, "naga"), "r5m")
        self.assertEqual(tile_id_to_name(52, "naga"), "r5p")
        self.assertEqual(tile_id_to_name(53, "naga"), "r5s")


if __name__ == "__main__":
    unittest.main()

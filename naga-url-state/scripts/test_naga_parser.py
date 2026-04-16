# -*- coding: utf-8 -*-
import unittest

from tenhou_parser import extract_game_state, parse_tenhou_url


FULL_LOG_URL = (
    "https://tenhou.net/6/#json=%7B%22title%22%3A%5B%22%22,%22%22%5D,%22name%22%3A%5B%22%E3%81%8F%E3%81%A3%E3%81%A1%E3%82%83%E3%81%8D%22,%22%EC%A3%BC%EC%9B%90%EC%9D%B4%22,%22%E6%9D%B1%E6%9D%A1inu%E6%83%87%22,%22%E4%B8%80%E3%83%8E%E7%80%AC%E7%BE%8E%E7%A9%BA46%22%5D,%22rule%22%3A%7B%22disp%22%3A%22%E9%B3%B3%E5%8D%97%E5%96%B0%E8%B5%A4%22,%22aka%22%3A1%7D,%22log%22%3A%5B%5B%5B0,0,0%5D,%5B25000,25000,25000,25000%5D,%5B26%5D,%5B%5D,%5B39,16,25,42,31,32,24,11,33,34,14,27,43%5D,%5B45,12,14,47,18,32,31,17,36,24,29,34,%22p141414%22%5D,%5B42,43,45,60,11,39,32,31,31,36,60,34,12%5D,%5B28,36,42,24,35,18,19,46,44,18,22,15,17%5D,%5B16,26,31,29,43,23,13,13,12,44,%22c343536%22,27%5D,%5B46,44,60,60,42,19,60,60,60,60,43%5D,%5B31,43,23,12,29,43,11,16,41,39,45,21,37%5D,%5B26,%2243p4343%22,45,16,46,22,38,34,37,17,21,24%5D,%5B29,31,41,26,60,12,11,60,60,16,60,21%5D,%5B38,42,37,46,28,22,51,25,17,15,47,47,18%5D,%5B52,47,39,28,36,44,11,35,23,15,45,14%5D,%5B42,22,46,25,60,60,60,60,28,28,60,60%5D,%5B%22%E5%92%8C%E4%BA%86%22,%5B-1000,2000,-500,-500%5D,%5B1,1,1,%2230%E7%AC%A62%E9%A3%9B500-1000%E7%82%B9%22%5D%5D%5D%5D%7D"
)
CHI_PON_FULL_LOG_URL = (
    "https://tenhou.net/6/#json=%7B%22title%22%3A%5B%22%22,%22%22%5D,%22name%22%3A%5B%22%E6%9D%B1%E6%9D%A1inu%E6%83%87%22,%22%E4%B8%80%E6%98%AF%E4%B8%80%E4%BA%8C%E6%98%AF%E4%BA%8C%22,%22%E3%83%81%E3%83%B3%E3%83%9A%E3%82%A7%22,%22%E3%81%BF%E3%82%84%E3%81%9F%E3%81%8Bn%22%5D,%22rule%22%3A%7B%22disp%22%3A%22%E9%B3%B3%E5%8D%97%E5%96%B0%E8%B5%A4%22,%22aka%22%3A1%7D,%22log%22%3A%5B%5B%5B1,0,0%5D,%5B25000,27000,23000,25000%5D,%5B22%5D,%5B28%5D,%5B14,47,25,15,43,25,13,36,18,43,14,31,44%5D,%5B23,37,22,14,28,16,12,47,45,31,35%5D,%5B31,47,44,18,60,43,43,60,60,60,%22r14%22%5D,%5B42,46,41,38,41,42,31,19,29,35,43,11,16%5D,%5B17,%2241p4141%22,11,45,12,%22c181719%22,19,38,15,34,39,23%5D,%5B31,11,29,38,43,46,35,60,45,60,60,60%5D,%5B13,39,37,17,25,19,21,14,29,15,24,18,47%5D,%5B27,13,26,19,44,45,32,32,47,32,12,51%5D,%5B21,47,29,39,37,60,60,60,60,60,44,15%5D,%5B27,13,22,27,18,12,41,34,28,23,23,16,36%5D,%5B17,33,21,33,37,26,16,33,29,32,24,27%5D,%5B41,36,28,23,60,60,60,%22r34%22,60,60,60,60%5D,%5B%22%E5%92%8C%E4%BA%86%22,%5B-2600,0,0,3600%5D,%5B3,0,3,%2240%E7%AC%A62%E9%A3%9B2600%E7%82%B9%22%5D%5D%5D%5D%7D"
)
KAKAN_FULL_LOG_URL = (
    "https://tenhou.net/6/#json=%7B%22title%22%3A%5B%22%22,%22%22%5D,%22name%22%3A%5B%22A%E3%81%95%E3%82%93%22,%22%E7%A7%81%22,%22C%E3%81%95%E3%82%93%22,%22D%E3%81%95%E3%82%93%22%5D,%22rule%22%3A%7B%22disp%22%3A%22%E4%B8%8A%E5%8D%97%E5%96%B0%E8%B5%A4%22,%22aka%22%3A1%7D,%22log%22%3A%5B%5B%5B0,0,0%5D,%5B25000,25000,25000,25000%5D,%5B35,27%5D,%5B%5D,%5B11,13,17,25,28,31,38,39,41,44,44,45,47%5D,%5B22,15,35,24,46,15,17,43,27,41,31,16,21,11,45,19,46,32,23%5D,%5B28,22,45,31,60,47,41,60,11,17,17,13,15,15,16,11,19,44,44%5D,%5B12,14,16,18,19,22,27,31,34,35,37,39,46%5D,%5B44,24,24,42,36,25,24,21,44,28,23,31,36,18,27,17%5D,%5B60,31,46,60,19,39,22,37,14,44,18,16,12,60,31,60%5D,%5B19,26,28,29,36,37,38,43,45,45,46,47,47%5D,%5B25,11,%2245p4545%22,17,43,%2247p4747%22,47,37,14,13,32,16,51,18,26,19,33,32,12%5D,%5B19,43,11,46,60,17,%2247k474747%22,29,37,60,60,14,60,16,18,60,60,60,60%5D,%5B13,14,14,16,52,26,29,53,39,39,41,42,43%5D,%5B18,42,12,34,36,38,33,22,23,42,22,12,13,26,33,15,23,11%5D,%5B43,29,41,42,42,60,60,60,60,60,60,18,16,60,60,60,60,60%5D,%5B%22%E6%B5%81%E5%B1%80%22,%5B-1000,-1000,-1000,3000%5D%5D%5D%5D%7D&ts=0"
)
ANKAN_FULL_LOG_URL = (
    "https://tenhou.net/6/#json=%7B%22title%22%3A%5B%22%22,%22%22%5D,%22name%22%3A%5B%22%E9%98%B3%E5%85%89%E5%BD%A9%E8%99%B9%E4%BB%A6%E7%99%BD%E9%A9%AC%22,%22%E3%81%A9%E3%81%8D%E3%82%85%E3%83%BC%E3%82%93%22,%22%E7%BF%BB%E5%90%A7%E7%90%83%E7%90%83%22,%22%E3%81%9D%E3%81%AB%E3%81%99%E3%81%9A%22%5D,%22rule%22%3A%7B%22disp%22%3A%22%E9%B3%B3%E5%8D%97%E5%96%B0%E8%B5%A4%22,%22aka%22%3A1%7D,%22log%22%3A%5B%5B%5B0,1,0%5D,%5B36600,25000,13400,25000%5D,%5B12,44%5D,%5B%5D,%5B42,14,18,32,31,22,43,11,15,41,28,25,39%5D,%5B51,31,38,25,29,18,28,23,31,32%5D,%5B42,39,11,38,22,14,32,60,60,60%5D,%5B19,39,47,21,24,33,33,21,21,47,23,45,24%5D,%5B17,12,21,45,26,33,24,35,37,44,36%5D,%5B39,45,%22212121a21%22,60,60,12,23,60,60,60,60%5D,%5B34,13,23,33,44,36,42,38,32,43,22,14,16%5D,%5B27,37,35,46,18,29,13,15,26,53%5D,%5B42,43,44,60,27,60,23,22,60,18%5D,%5B24,26,35,42,22,16,47,52,17,25,19,17,46%5D,%5B19,47,45,41,39,36,37,27,13%5D,%5B42,22,60,46,60,25,41,24,60%5D,%5B%22%E5%92%8C%E4%BA%86%22,%5B0,5500,-5500,0%5D,%5B1,2,1,%2280%E7%AC%A62%E9%A3%9B5200%E7%82%B9%22%5D%5D%5D%5D%7D"
)
MINKAN_FULL_LOG_URL = (
    "https://tenhou.net/6/#json=%7B%22title%22%3A%5B%22%22,%22%22%5D,%22name%22%3A%5B%22%E9%98%B3%E5%85%89%E5%BD%A9%E8%99%B9%E4%BB%A6%E7%99%BD%E9%A9%AC%22,%22%E3%81%A9%E3%81%8D%E3%82%85%E3%83%BC%E3%82%93%22,%22%E7%BF%BB%E5%90%A7%E7%90%83%E7%90%83%22,%22%E3%81%9D%E3%81%AB%E3%81%99%E3%81%9A%22%5D,%22rule%22%3A%7B%22disp%22%3A%22%E9%B3%B3%E5%8D%97%E5%96%B0%E8%B5%A4%22,%22aka%22%3A1%7D,%22log%22%3A%5B%5B%5B4,0,0%5D,%5B36600,26500,11400,25500%5D,%5B39,38%5D,%5B14,22%5D,%5B26,16,29,31,41,38,24,13,51,24,34,13,16%5D,%5B15,17,43,17,42,25,44,21,26,34,47,13,29,18,41%5D,%5B29,41,60,38,60,31,60,60,34,60,60,24,60,26,60%5D,%5B19,34,36,43,27,26,24,21,31,35,33,11,13%5D,%5B43,33,12,45,27,23,42,29,26,36,14,37,35,46,32%5D,%5B21,19,24,60,60,60,60,60,43,43,60,33,%22r27%22,60%5D,%5B28,33,42,19,17,47,28,16,46,44,47,19,38%5D,%5B35,24,28,46,%224747p47%22,23,12,16,45,%222828m2828%22,14,36,22,39,52,38,18%5D,%5B44,38,46,60,24,60,60,42,60,0,60,33,60,16,60,39,19%5D,%5B36,37,41,32,46,31,47,39,32,43,23,12,11%5D,%5B21,11,53,18,44,29,25,15,28,39,21,12,11,42,17,31%5D,%5B41,43,46,47,60,60,39,18,60,60,60,60,12,60,21,23%5D,%5B%22%E5%92%8C%E4%BA%86%22,%5B-2000,5000,-1000,-1000%5D,%5B1,1,1,%2230%E7%AC%A63%E9%A3%9B1000-2000%E7%82%B9%22%5D%5D%5D%5D%7D"
)


class TenhouParserTest(unittest.TestCase):
    def test_missing_player_names_falls_back_to_seat_labels(self) -> None:
        data = {
            "log": [
                [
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
            ],
        }

        state = extract_game_state(data)

        self.assertEqual(state["player_names"], ["seat0", "seat1", "seat2", "seat3"])

    def test_snapshot_style_log_still_returns_14_tile_hand(self) -> None:
        data = {
            "name": ["A", "B", "C", "D"],
            "log": [
                [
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
            ],
        }

        state = extract_game_state(data)

        self.assertEqual(sum(state["hand_34"]), 14)
        self.assertEqual(state["hand_names"][-1], "3p")
        self.assertEqual(state["player_melds"], [])

    def test_full_log_reconstructs_final_state(self) -> None:
        state = extract_game_state(parse_tenhou_url(FULL_LOG_URL))

        self.assertEqual(sum(state["hand_34"]), 10)
        self.assertEqual(state["hand_names"], ["6m", "7m", "8m", "4p", "4p", "5p", "7p", "2s", "3s", "4s"])
        self.assertEqual(len(state["player_melds"]), 1)
        self.assertEqual(state["player_melds"][0]["type"], "pon")
        self.assertEqual(state["player_melds"][0]["tiles_text"], ["4m", "4m", "4m"])
        self.assertEqual(state["player_melds"][0]["source_seat"], 3)
        self.assertEqual(state["all_player_discards"]["0"][-1], "2m")

    def test_full_log_tracks_called_discards_and_multiple_open_melds(self) -> None:
        data = parse_tenhou_url(CHI_PON_FULL_LOG_URL)

        caller_state = extract_game_state(data, player_index=1)
        self.assertEqual(sum(caller_state["hand_34"]), 7)
        self.assertEqual([meld["type"] for meld in caller_state["player_melds"]], ["pon", "chi"])
        self.assertEqual(caller_state["player_melds"][0]["tiles_text"], ["東", "東", "東"])
        self.assertEqual(caller_state["player_melds"][0]["source_seat"], 3)
        self.assertEqual(caller_state["player_melds"][1]["tiles_text"], ["8m", "7m", "9m"])
        self.assertEqual(caller_state["player_melds"][1]["source_seat"], 0)

        discarder_state = extract_game_state(data, player_index=0)
        self.assertEqual(discarder_state["player_discards"][3]["name"], "8m")
        self.assertEqual(discarder_state["player_discards"][3]["called_by"], 1)
        self.assertEqual(discarder_state["player_discards"][3]["called_with"], "c181719")
        self.assertEqual(discarder_state["player_discards"][4]["label"], "8p'")
        self.assertEqual(discarder_state["player_discards"][-1]["label"], "4m*")

        pon_source_state = extract_game_state(data, player_index=3)
        self.assertEqual(pon_source_state["player_discards"][0]["name"], "東")
        self.assertEqual(pon_source_state["player_discards"][0]["called_by"], 1)
        self.assertEqual(pon_source_state["player_discards"][0]["called_with"], "41p4141")

    def test_full_log_13_tile_state_is_detected(self) -> None:
        state = extract_game_state(parse_tenhou_url(CHI_PON_FULL_LOG_URL))

        self.assertEqual(sum(state["hand_34"]), 13)
        self.assertFalse(state["has_draws"])
        self.assertEqual(
            state["hand_names"],
            ["2m", "3m", "4m", "4m", "5m", "6m", "2p", "3p", "5p", "5p", "5s", "6s", "7s"],
        )

    def test_full_log_tracks_kakan_state(self) -> None:
        data = parse_tenhou_url(KAKAN_FULL_LOG_URL)

        caller_state = extract_game_state(data, player_index=2)
        self.assertEqual(sum(caller_state["hand_34"]), 7)
        self.assertEqual([meld["type"] for meld in caller_state["player_melds"]], ["pon", "kakan"])
        self.assertEqual(caller_state["player_melds"][0]["tiles_text"], ["白", "白", "白"])
        self.assertEqual(caller_state["player_melds"][0]["source_seat"], 0)
        self.assertEqual(caller_state["player_melds"][1]["tiles_text"], ["中", "中", "中", "中"])
        self.assertIsNone(caller_state["player_melds"][1]["source_seat"])
        self.assertEqual(caller_state["hand_names"], ["5p", "6p", "6p", "8p", "6s", "7s", "8s"])

        pon_source_state = extract_game_state(data, player_index=0)
        called_discards = [
            (entry["name"], entry["called_by"], entry["called_with"])
            for entry in pon_source_state["player_discards"]
            if entry["called_by"] is not None
        ]
        self.assertEqual(
            called_discards,
            [
                ("白", 2, "45p4545"),
                ("中", 2, "47p4747"),
            ],
        )

    def test_full_log_tracks_ankan_state(self) -> None:
        data = parse_tenhou_url(ANKAN_FULL_LOG_URL)

        caller_state = extract_game_state(data, player_index=1)
        self.assertEqual(sum(caller_state["hand_34"]), 10)
        self.assertEqual(len(caller_state["player_melds"]), 1)
        self.assertEqual(caller_state["player_melds"][0]["type"], "ankan")
        self.assertEqual(caller_state["player_melds"][0]["tiles_text"], ["1p", "1p", "1p", "1p"])
        self.assertIsNone(caller_state["player_melds"][0]["source_seat"])
        self.assertEqual(caller_state["hand_names"], ["7m", "9m", "4p", "4p", "4p", "3s", "3s", "3s", "中", "中"])

    def test_full_log_tracks_minkan_state(self) -> None:
        data = parse_tenhou_url(MINKAN_FULL_LOG_URL)

        caller_state = extract_game_state(data, player_index=2)
        self.assertEqual(sum(caller_state["hand_34"]), 7)
        self.assertEqual([meld["type"] for meld in caller_state["player_melds"]], ["pon", "minkan"])
        self.assertEqual(caller_state["player_melds"][0]["tiles_text"], ["中", "中", "中"])
        self.assertEqual(caller_state["player_melds"][0]["source_seat"], 3)
        self.assertEqual(caller_state["player_melds"][1]["tiles_text"], ["8p", "8p", "8p", "8p"])
        self.assertEqual(caller_state["player_melds"][1]["source_seat"], 3)
        self.assertEqual(caller_state["hand_names"], ["6m", "7m", "8m", "9m", "5s", "6s", "8s"])

        source_state = extract_game_state(data, player_index=3)
        self.assertEqual(source_state["player_discards"][3]["name"], "中")
        self.assertEqual(source_state["player_discards"][3]["called_by"], 2)
        self.assertEqual(source_state["player_discards"][3]["called_with"], "4747p47")
        self.assertEqual(source_state["player_discards"][8]["name"], "8p")
        self.assertEqual(source_state["player_discards"][8]["called_by"], 2)
        self.assertEqual(source_state["player_discards"][8]["called_with"], "2828m2828")


if __name__ == "__main__":
    unittest.main()

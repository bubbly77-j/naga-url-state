# -*- coding: utf-8 -*-
import unittest

from tile_notation import format_tile_list, parse_tile_token


class TileNotationTest(unittest.TestCase):
    def test_parse_tile_token_accepts_r5_prefix(self) -> None:
        token = parse_tile_token("r5m")

        self.assertIsNotNone(token)
        assert token is not None
        self.assertEqual(token.suit, "m")
        self.assertEqual(token.rank, "5")
        self.assertTrue(token.red)

    def test_format_tile_list_preserves_r5_prefix(self) -> None:
        self.assertEqual(format_tile_list(["r5m", "5m", "6m"]), "r556m")
        self.assertEqual(format_tile_list(["0p", "5p", "5p"]), "r555p")


if __name__ == "__main__":
    unittest.main()

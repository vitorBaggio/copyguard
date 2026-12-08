import json
import tempfile
import unittest
from pathlib import Path

from copyguard.cli import main
from copyguard.core import Config, check_text, load_config, normalize, unhedged_prices


def rules(findings):
    return [f.rule for f in findings]


class Normalize(unittest.TestCase):
    def test_accents_case_and_separators(self):
        self.assertEqual(normalize("Remédio  ANTI-inflammatory_x/y"), "remedio anti inflammatory x y")


class BannedTerms(unittest.TestCase):
    cfg = load_config(["health-claims"])

    def test_whole_word_only(self):
        self.assertEqual(check_text("This will heal you", self.cfg)[0].message, "'heal'")
        self.assertEqual(check_text("Healthy breakfast", self.cfg), [])

    def test_hyphen_variants_match(self):
        self.assertTrue(check_text("an anti inflammatory tea", self.cfg))
        self.assertTrue(check_text("weight-loss secret", self.cfg))

    def test_phrase_split_across_lines(self):
        found = check_text("the best weight\nloss drink", self.cfg)
        self.assertIn("split across lines", found[0].message)

    def test_portuguese_pack_ignores_accents(self):
        cfg = load_config(["health-claims-pt"])
        self.assertTrue(check_text("Esse remédio caseiro", cfg))

    def test_unknown_pack(self):
        with self.assertRaises(ValueError):
            load_config(["nope"])

    def test_custom_wordlist_with_comments(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d) / "words.txt"
            w.write_text("# brands\nAcme Soap\n\n", encoding="utf-8")
            cfg = load_config(wordlists=[w])
            self.assertEqual(cfg.banned, ["Acme Soap"])
            self.assertTrue(check_text("I love acme-soap", cfg))


class Dashes(unittest.TestCase):
    def test_em_and_en_dash(self):
        self.assertEqual(rules(check_text("Wait \u2014 then \u2013 go", Config())), ["dash", "dash"])

    def test_can_be_disabled(self):
        self.assertEqual(check_text("a \u2014 b", Config(check_dashes=False)), [])

    def test_hyphen_is_fine(self):
        self.assertEqual(check_text("well-known", Config()), [])


class Prices(unittest.TestCase):
    def test_hedged_prices_pass(self):
        self.assertEqual(unhedged_prices("about $3 and about 50 cents", "about"), [])

    def test_unhedged_prices_fail(self):
        self.assertEqual(len(unhedged_prices("only $3, or two dollars", "about")), 2)

    def test_unit_without_value(self):
        self.assertIn("without an estimated value", unhedged_prices("a few dollars", "about")[0])

    def test_real_as_adjective_is_not_money(self):
        self.assertEqual(unhedged_prices("a real deal, the real thing", "about"), [])

    def test_rule_off_by_default(self):
        self.assertEqual(check_text("$3", Config()), [])


class Length(unittest.TestCase):
    def test_max_line_words(self):
        self.assertEqual(rules(check_text("one two three", Config(max_line_words=2))), ["length"])


class Cli(unittest.TestCase):
    def run_cli(self, name, content, *args):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / name
            f.write_text(content, encoding="utf-8")
            return main([str(f), *args])

    def test_clean_file_exits_0(self):
        self.assertEqual(self.run_cli("a.txt", "Cinnamon tea, about $1 a cup.", "-p", "health-claims",
                                      "--price-hedge", "about"), 0)

    def test_dirty_file_exits_1(self):
        self.assertEqual(self.run_cli("a.txt", "This cures everything", "-p", "health-claims"), 1)

    def test_json_strings_are_checked(self):
        data = json.dumps([{"hook": "ok", "cta": "lose weight now"}])
        self.assertEqual(self.run_cli("s.json", data, "-p", "health-claims"), 1)

    def test_bad_pack_exits_2(self):
        self.assertEqual(self.run_cli("a.txt", "x", "-p", "nope"), 2)


if __name__ == "__main__":
    unittest.main()

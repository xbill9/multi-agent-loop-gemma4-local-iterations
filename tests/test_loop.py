"""Offline tests of the stopping rule, the offline search and the fact checklist. No model, no network."""

import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "shared"), os.path.join(ROOT, "scripts")]
import analyze  # noqa: E402
import facts  # noqa: E402
import local_search  # noqa: E402
from loop_policy import builder_message, novelty, room_for_another, rounds_in_budget, should_stop, specifics  # noqa: E402

CORPUS = os.path.join(ROOT, "data", "articles.json")


class Policy(unittest.TestCase):
    def test_specifics_are_numbers_and_mid_sentence_names(self):
        self.assertEqual(specifics("The canal opened in 1825 under DeWitt Clinton."), {"1825", "dewitt clinton"})
        self.assertEqual(specifics("## Big Heading\n* Bullets start capitalized"), set())
        self.assertEqual(specifics("It is 1,085 km"), {"1085"})

    def test_novelty_counts_only_what_no_earlier_draft_had(self):
        self.assertEqual(novelty(["in 1825", "in 1825 and 1817", "in 1825"]), [(1, 1), (1, 2), (0, 2)])

    def test_first_round_never_stops_and_a_repeat_does(self):
        self.assertFalse(should_stop(["in 1825"], 0.2))
        self.assertTrue(should_stop(["in 1825", "in 1825"], 0.2))
        self.assertFalse(should_stop(["in 1825", "in 1817"], 0.2))

    def test_budget(self):
        self.assertEqual(rounds_in_budget(60, 20, 10, 15), 3)
        self.assertEqual(rounds_in_budget(10, 20, 10, 15), 1)

    def test_room_for_another_counts_the_round_and_the_builder(self):
        self.assertTrue(room_for_another(elapsed_s=10, last_round_s=10, budget_s=34))
        self.assertFalse(room_for_another(elapsed_s=10, last_round_s=10, budget_s=33))

    def test_builder_message(self):
        v = [{"status": "fail", "feedback": "more dates"}, {"status": "fail", "feedback": "more names"}]
        every = builder_message("R", ["one", "two"], v, "drafts")
        self.assertLess(every.index("one"), every.index("more dates"))
        self.assertLess(every.index("more dates"), every.index("two"))
        last = builder_message("R", ["one", "two"], v, "last")
        self.assertNotIn("one", last)
        self.assertIn("more dates", last)


class Report(unittest.TestCase):
    def test_numbers_need_three_digits(self):
        self.assertEqual(analyze.numbers("1.2 and 47.5 kg in 1,825, 12 of 0.5"), {"47.5", "1825"})


class Search(unittest.TestCase):
    def test_introduction_comes_first_and_three_hits(self):
        hits = local_search.search(CORPUS, "Erie Canal engineers")
        self.assertEqual(len(hits), 3)
        self.assertEqual(hits[0]["title"], "Erie Canal")

    def test_no_match(self):
        self.assertEqual(local_search.search(CORPUS, "zzzqqq"), [])

    def test_every_fact_is_reachable_in_some_passage(self):
        with open(CORPUS) as f:
            arts = json.load(f)
        for topic, (_, titles, want) in facts.TOPICS.items():
            text = " ".join(p["text"] for t in titles for p in local_search.passages(t, arts[t]["text"]))
            self.assertEqual(facts.covered(topic, text), set(want), topic)

    def test_ten_facts_each_with_valid_regex(self):
        for _, _, want in facts.TOPICS.values():
            self.assertEqual(len(want), 10)
            for rx in want.values():
                re.compile(rx)


if __name__ == "__main__":
    unittest.main()

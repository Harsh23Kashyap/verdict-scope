import unittest
from src.witness import explain


class WitnessTests(unittest.TestCase):
    def test_exact_search_beats_a_real_reverse_greedy_local_minimum(self):
        good = {(0, 1, 2), (0, 1), (2,)}
        seen = []

        def evaluate(kept):
            seen.append(kept)
            return {"state_equal": kept in good, "errors": []}

        result = explain([0, 1, 2], evaluate)
        self.assertEqual(result["greedy_indices"], [0, 1])
        self.assertEqual(result["minimum_indices"], [2])
        self.assertEqual(len(seen), 8)
        self.assertEqual(len(set(seen)), 8)

    def test_lexicographic_tie_break_and_errorful_witness_preserved(self):
        def evaluate(kept):
            return {
                "state_equal": kept in {(4, 8), (4,), (8,)},
                "errors": [{"status": "native_exception"}] if kept == (4,) else [],
            }

        result = explain([4, 8], evaluate)
        self.assertEqual(result["minimum_indices"], [4])
        selected = next(row for row in result["subsets"] if row["kept"] == [4])
        self.assertEqual(selected["errors"], [{"status": "native_exception"}])
        self.assertEqual(result["exhaustive_subsets"], 4)

    def test_empty_witness_is_not_removed(self):
        result = explain([1, 3], lambda kept: {"state_equal": True, "errors": []})
        self.assertEqual(result["minimum_indices"], [])
        self.assertEqual(result["greedy_indices"], [])
        self.assertEqual(len(result["subsets"]), 4)

    def test_invalid_predicate_or_self_reconstruction_is_integrity_failure(self):
        with self.assertRaisesRegex(ValueError, "own target"):
            explain([0], lambda kept: {"state_equal": False, "errors": []})
        with self.assertRaisesRegex(ValueError, "all errors"):
            explain([0], lambda kept: {"state_equal": True})
        with self.assertRaisesRegex(ValueError, "bounded by six"):
            explain(list(range(7)), lambda kept: {"state_equal": True, "errors": []})


if __name__ == "__main__":
    unittest.main()

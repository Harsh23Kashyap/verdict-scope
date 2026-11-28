import unittest
from src.records import action_from_message, candidate_actions, digest, loads


class RecordTests(unittest.TestCase):
    def test_typed_hash_distinguishes_native_ambiguous_containers_and_numbers(self):
        values = [{"a": 1}, [["a", 1]], 1, True, 1.0, 0.0, -0.0]
        self.assertEqual(len({digest(value) for value in values}), len(values))
        self.assertEqual(digest({"b": 2, "a": 1}), digest({"a": 1, "b": 2}))

    def test_rejects_duplicate_nonfinite_surrogate_and_trailing_json(self):
        for text in [
            '{"a":1,"a":2}',
            '{"a":{"x":1,"x":2}}',
            "NaN",
            "1e999",
            '"\\ud800"',
            "{} {}",
        ]:
            with self.subTest(text=text), self.assertRaises((ValueError, UnicodeError)):
                loads(text)

    def test_native_first_tool_only_semantics_and_bad_arguments(self):
        message = {
            "role": "assistant",
            "tool_calls": [
                {"function": {"name": "unknown_tool", "arguments": '{"x":1}'}},
                {"function": {"name": "ignored_by_native", "arguments": "{}"}},
            ],
        }
        self.assertEqual(
            action_from_message(message), {"name": "unknown_tool", "kwargs": {"x": 1}}
        )
        message["tool_calls"][0]["function"]["arguments"] = {"x": 1}
        self.assertEqual(action_from_message(message)["kwargs"], {"x": 1})
        message["tool_calls"][0]["function"]["arguments"] = "[1]"
        with self.assertRaisesRegex(ValueError, "JSON object"):
            action_from_message(message)

    def test_stop_transfer_and_thirty_step_boundary(self):
        response = {"role": "assistant", "content": "authored response"}
        transfer = {
            "role": "assistant",
            "tool_calls": [
                {"function": {"name": "transfer_to_human_agents", "arguments": "{}"}}
            ],
        }
        actions, status = candidate_actions([response, transfer, response])
        self.assertEqual((len(actions), status), (2, "transfer"))
        actions, status = candidate_actions(
            [response, {"role": "user", "content": "###STOP###"}, response]
        )
        self.assertEqual((len(actions), status), (1, "saved_user_stop"))
        actions, status = candidate_actions([response] * 31)
        self.assertEqual((len(actions), status), (30, "agent_step_limit"))

    def test_stop_only_in_immediate_string_observation_after_response(self):
        response = {"role": "assistant", "content": "authored response"}
        tool = {
            "role": "assistant",
            "tool_calls": [
                {"function": {"name": "get_user_details", "arguments": "{}"}}
            ],
        }
        actions, status = candidate_actions(
            [tool, {"role": "user", "content": "###STOP###"}, response]
        )
        self.assertEqual((len(actions), status), (2, "saved_trace_end"))
        actions, status = candidate_actions(
            [
                response,
                {"role": "tool", "content": "intervening"},
                {"role": "user", "content": "###STOP###"},
                response,
            ]
        )
        self.assertEqual((len(actions), status), (2, "saved_trace_end"))
        with self.assertRaisesRegex(ValueError, "observations must be strings"):
            candidate_actions(
                [response, {"role": "user", "content": {"bad": "###STOP###"}}]
            )


if __name__ == "__main__":
    unittest.main()

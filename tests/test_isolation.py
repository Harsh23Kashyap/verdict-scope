from copy import deepcopy
import random
from types import SimpleNamespace
import unittest

from pydantic import BaseModel
from src.isolation import GraphSnapshot, restored_call


class Action(BaseModel):
    kwargs: dict


class IsolationTests(unittest.TestCase):
    def test_restores_external_list_alias_and_replaced_root_dictionary(self):
        passengers = [{"name": "before"}]
        action = Action(kwargs={"passengers": passengers})
        # Pydantic may copy the outer mapping; the nested list remains shared.
        external = action.kwargs["passengers"]

        class Root:
            pass

        root = Root()
        root.actions = [action]
        root.data = {"passengers": external}
        original_dictionary = root.__dict__
        original_actions = root.actions

        def mutate():
            external[0]["name"] = "after"
            external.append({"name": "extra"})
            action.kwargs = {"replacement": True}
            action.__pydantic_fields_set__.add("unexpected")
            root.__dict__ = {"new": True}
            return external

        receipt = restored_call(root, mutate)
        self.assertIs(root.__dict__, original_dictionary)
        self.assertIs(root.actions, original_actions)
        self.assertIs(root.data["passengers"], external)
        self.assertIs(action.kwargs["passengers"], external)
        self.assertEqual(external, [{"name": "before"}])
        self.assertNotIn("unexpected", action.__pydantic_fields_set__)
        self.assertEqual(receipt, [{"name": "after"}, {"name": "extra"}])
        receipt[0]["name"] = "receipt changed later"
        self.assertEqual(external, [{"name": "before"}])

    def test_deepcopy_replacement_control_does_not_preserve_external_alias(self):
        external = [{"name": "before"}]
        root = SimpleNamespace(passengers=external)
        copy = deepcopy(root.__dict__)
        external[0]["name"] = "after"
        root.__dict__.clear()
        root.__dict__.update(copy)
        self.assertEqual(root.passengers, [{"name": "before"}])
        self.assertEqual(external, [{"name": "after"}])
        self.assertIsNot(root.passengers, external)

    def test_exception_restores_rng_and_mutable_graph(self):
        root = {"actions": []}
        before = random.getstate()

        def fail():
            random.random()
            root["actions"].append("partial mutation")
            raise ValueError("authored native error")

        with self.assertRaisesRegex(ValueError, "authored native error"):
            restored_call(root, fail)
        self.assertEqual(root, {"actions": []})
        self.assertEqual(random.getstate(), before)

    def test_alias_identity_matters_even_when_values_match(self):
        shared = [1]
        root = {"a": shared, "b": shared}
        snapshot = GraphSnapshot(root)
        root["a"] = [1]
        self.assertFalse(snapshot.unchanged())
        snapshot.restore()
        self.assertIs(root["a"], root["b"])

    def test_cycles_deleted_keys_and_mutable_sets_are_restored(self):
        root = {"flags": {"original"}}
        root["self"] = root
        snapshot = GraphSnapshot(root)
        del root["self"]
        root["flags"].add("extra")
        root["new"] = 3
        snapshot.restore()
        self.assertIs(root["self"], root)
        self.assertEqual(root["flags"], {"original"})
        self.assertNotIn("new", root)

    def test_unset_slot_is_removed_and_existing_slot_alias_restored(self):
        class Slots:
            __slots__ = ("data", "new")

        root = Slots()
        root.data = []
        alias = root.data
        snapshot = GraphSnapshot(root)
        alias.append(1)
        root.data = []
        root.new = True
        snapshot.restore()
        self.assertIs(root.data, alias)
        self.assertEqual(alias, [])
        self.assertFalse(hasattr(root, "new"))


if __name__ == "__main__":
    unittest.main()

"""Restore caller-owned containers in place, including aliases outside the root."""

from copy import deepcopy
import random
import types


_ABSENT = object()
_ATOMIC = (str, bytes, int, float, bool, type(None))
_SHARED = (types.FunctionType, types.BuiltinFunctionType, types.ModuleType, type)


def same_reference(left, right):
    if type(left) in _ATOMIC:
        return type(left) is type(right) and left == right
    return left is right


def slot_names(value):
    names = []
    for cls in type(value).__mro__:
        slots = cls.__dict__.get("__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            if name not in ("__dict__", "__weakref__") and name not in names:
                if name.startswith("__") and not name.endswith("__"):
                    name = f"_{cls.__name__.lstrip('_')}{name}"
                names.append(name)
    return names


class GraphSnapshot:
    def __init__(self, root):
        self.nodes = []
        self.seen = set()
        self.visit(root)

    def visit(self, value):
        if isinstance(value, _SHARED) or type(value) in _ATOMIC:
            return
        if id(value) in self.seen:
            return
        self.seen.add(id(value))
        if type(value) is dict:
            state = list(value.items())
            self.nodes.append(("dict", value, state))
            for key, item in state:
                self.visit(key)
                self.visit(item)
        elif type(value) is list:
            state = list(value)
            self.nodes.append(("list", value, state))
            for item in state:
                self.visit(item)
        elif type(value) is set:
            state = set(value)
            self.nodes.append(("set", value, state))
            for item in state:
                self.visit(item)
        elif type(value) in (tuple, frozenset):
            for item in value:
                self.visit(item)
        else:
            dictionary = getattr(value, "__dict__", _ABSENT)
            slots = [
                (name, getattr(value, name, _ABSENT)) for name in slot_names(value)
            ]
            if dictionary is _ABSENT and not slots:
                raise TypeError(
                    f"Unsupported caller-owned object: {type(value).__name__}"
                )
            self.nodes.append(("object", value, (dictionary, slots)))
            if dictionary is not _ABSENT:
                self.visit(dictionary)
            for _, item in slots:
                if item is not _ABSENT:
                    self.visit(item)

    def restore(self):
        for kind, value, state in self.nodes:
            if kind == "dict":
                value.clear()
                value.update(state)
            elif kind == "list":
                value[:] = state
            elif kind == "set":
                value.clear()
                value.update(state)
            else:
                dictionary, slots = state
                if dictionary is not _ABSENT and value.__dict__ is not dictionary:
                    object.__setattr__(value, "__dict__", dictionary)
                for name, item in slots:
                    if item is _ABSENT:
                        if hasattr(value, name):
                            object.__delattr__(value, name)
                    else:
                        object.__setattr__(value, name, item)
        if not self.unchanged():
            raise RuntimeError("Caller graph restoration failed")

    def unchanged(self):
        for kind, value, state in self.nodes:
            if kind == "dict":
                current = list(value.items())
                if len(current) != len(state) or any(
                    not same_reference(a, c) or not same_reference(b, d)
                    for (a, b), (c, d) in zip(current, state)
                ):
                    return False
            elif kind == "list":
                if len(value) != len(state) or any(
                    not same_reference(a, b) for a, b in zip(value, state)
                ):
                    return False
            elif kind == "set":
                if value != state:
                    return False
            else:
                dictionary, slots = state
                if getattr(value, "__dict__", _ABSENT) is not dictionary:
                    return False
                if any(
                    not same_reference(getattr(value, name, _ABSENT), item)
                    for name, item in slots
                ):
                    return False
        return True


def restored_call(root, function):
    snapshot = GraphSnapshot(root)
    rng_state = random.getstate()
    try:
        return deepcopy(function())
    finally:
        try:
            snapshot.restore()
        finally:
            random.setstate(rng_state)

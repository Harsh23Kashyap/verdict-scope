"""Strict JSON identities keep dictionary, list, boolean and numeric types distinct."""

import hashlib
import json
import math


def typed(value):
    kind = type(value)
    if kind is str:
        value.encode("utf-8", errors="strict")
        return ["string", value]
    if kind is bool:
        return ["boolean", value]
    if value is None:
        return ["null"]
    if kind is int:
        return ["integer", str(value)]
    if kind is float:
        if not math.isfinite(value):
            raise ValueError("Nonfinite JSON number")
        return ["float", value.hex()]
    if kind is list:
        return ["array", [typed(item) for item in value]]
    if kind is dict:
        if any(type(key) is not str for key in value):
            raise TypeError("JSON object keys must be strings")
        return ["object", [[typed(key), typed(value[key])] for key in sorted(value)]]
    raise TypeError(f"Unsupported JSON value: {kind.__name__}")


def canonical(value):
    return json.dumps(typed(value), separators=(",", ":"), ensure_ascii=True).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def pairs_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def loads(text):
    result = json.loads(
        text, object_pairs_hook=pairs_without_duplicates, parse_constant=reject_constant
    )
    typed(result)
    return result


def action_from_message(message):
    if message.get("role") != "assistant":
        raise ValueError("Only assistant messages encode candidate actions")
    calls = message.get("tool_calls")
    if calls:
        if type(calls) is not list or type(calls[0]) is not dict:
            raise ValueError("Malformed first native tool call")
        function = calls[0].get("function")
        if function is not None:
            if type(function) is not dict or type(function.get("name")) is not str:
                raise ValueError("Malformed native function name")
            arguments = function["arguments"]
            if type(arguments) is str:
                kwargs = loads(arguments)
            elif type(arguments) is dict:
                # Some archived provider messages already store parsed arguments.
                typed(arguments)
                kwargs = arguments
            else:
                raise ValueError("Archived arguments must be JSON text or an object")
            if type(kwargs) is not dict:
                raise ValueError("Tool arguments must decode to a JSON object")
            return {"name": function["name"], "kwargs": kwargs}
    content = message.get("content")
    if type(content) is not str:
        raise ValueError("A response action needs string content")
    typed(content)
    return {"name": "respond", "kwargs": {"content": content}}


def candidate_actions(messages, maximum=30):
    actions = []
    termination = "saved_trace_end"
    previous_response = False
    for message in messages:
        if message.get("role") == "user" and previous_response:
            content = message.get("content")
            if type(content) is not str:
                raise ValueError("Saved user observations must be strings")
            if "###STOP###" in content:
                termination = "saved_user_stop"
                break
        previous_response = False
        if message.get("role") != "assistant":
            continue
        if len(actions) == maximum:
            termination = "agent_step_limit"
            break
        action = action_from_message(message)
        actions.append(action)
        previous_response = action["name"] == "respond"
        if action["name"] == "transfer_to_human_agents":
            termination = "transfer"
            break
    if len(actions) == maximum and termination == "saved_trace_end":
        termination = "agent_step_limit"
    return actions, termination

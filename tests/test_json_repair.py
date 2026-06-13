import importlib
import sys

import pytest

from src.json_repair.json_parser import JSONParser
from src.json_repair.json_repair import loads, repair_json

json_repair_module = importlib.import_module("src.json_repair.json_repair")


def test_valid_json():
    assert (
        repair_json('{"name": "John", "age": 30, "city": "New York"}')
        == '{"name": "John", "age": 30, "city": "New York"}'
    )
    assert repair_json('{"employees":["John", "Anna", "Peter"]} ') == '{"employees": ["John", "Anna", "Peter"]}'
    assert repair_json('{"key": "value:value"}') == '{"key": "value:value"}'
    assert repair_json('{"text": "The quick brown fox,"}') == '{"text": "The quick brown fox,"}'
    assert repair_json('{"text": "The quick brown fox won\'t jump"}') == '{"text": "The quick brown fox won\'t jump"}'
    assert repair_json('{"key": ""') == '{"key": ""}'
    assert repair_json('{"key1": {"key2": [1, 2, 3]}}') == '{"key1": {"key2": [1, 2, 3]}}'
    assert repair_json('{"key": 12345678901234567890}') == '{"key": 12345678901234567890}'
    assert repair_json('{"key": "value\u263a"}') == '{"key": "value\\u263a"}'
    assert repair_json('{"key": "value\\nvalue"}') == '{"key": "value\\nvalue"}'


def test_valid_json_fast_path_does_not_initialize_repair_parser(monkeypatch):
    def fail_parser_initialization(*_args, **_kwargs):
        raise AssertionError("valid JSON fast path should not initialize the repair parser")

    monkeypatch.setattr(json_repair_module, "JSONParser", fail_parser_initialization)

    assert json_repair_module.repair_json('{"key": "value"}', return_objects=True) == {"key": "value"}


def test_multiple_jsons():
    assert repair_json("[]{}") == "[]"
    assert repair_json('[]{"key":"value"}') == '{"key": "value"}'
    assert repair_json('{"key":"value"}[1,2,3,True]') == '[{"key": "value"}, [1, 2, 3, true]]'
    assert repair_json('{"key":"value"}, {"key":"value_after"}', return_objects=True) == [
        {"key": "value"},
        {"key": "value_after"},
    ]
    assert (
        repair_json('lorem ```json {"key":"value"} ``` ipsum ```json [1,2,3,True] ``` 42')
        == '[{"key": "value"}, [1, 2, 3, true]]'
    )
    assert repair_json('[{"key":"value"}][{"key":"value_after"}]') == '[{"key": "value_after"}]'


def test_top_level_separator_detects_pending_comma():
    parser = JSONParser(' , {"key": "value"}', None, False)

    assert parser._next_top_level_value_is_comma_separated()


def test_parenthesized_prose_does_not_hijack_fenced_json():
    assert (
        repair_json(
            """
         **Decision**: bla, bla (some clarification):

        ```json
        {
          "key": "value"
        }
        ```
        """
        )
        == '{"key": "value"}'
    )


def test_numbered_prose_line_does_not_hijack_fenced_json():
    assert (
        repair_json(
            """
        (1) Keep this note in the explanation.

        ```json
        {
          "key": "value"
        }
        ```
        """
        )
        == '{"key": "value"}'
    )


def test_parenthesized_tuple_still_parses_when_it_is_the_fenced_json_payload():
    assert repair_json(
        """
        Here is the tuple payload:

        ```json
        (1, 2)
        ```
        """,
        return_objects=True,
    ) == [1, 2]


def test_repair_json_with_objects():
    # Test with valid JSON strings
    assert repair_json("[]", return_objects=True) == []
    assert repair_json("{}", return_objects=True) == {}
    assert repair_json('{"key": true, "key2": false, "key3": null}', return_objects=True) == {
        "key": True,
        "key2": False,
        "key3": None,
    }
    assert repair_json('{"name": "John", "age": 30, "city": "New York"}', return_objects=True) == {
        "name": "John",
        "age": 30,
        "city": "New York",
    }
    assert repair_json("[1, 2, 3, 4]", return_objects=True) == [1, 2, 3, 4]
    assert repair_json('{"employees":["John", "Anna", "Peter"]} ', return_objects=True) == {
        "employees": ["John", "Anna", "Peter"]
    }
    assert repair_json(
        """
{
  "resourceType": "Bundle",
  "id": "1",
  "type": "collection",
  "entry": [
    {
      "resource": {
        "resourceType": "Patient",
        "id": "1",
        "name": [
          {"use": "official", "family": "Corwin", "given": ["Keisha", "Sunny"], "prefix": ["Mrs."},
          {"use": "maiden", "family": "Goodwin", "given": ["Keisha", "Sunny"], "prefix": ["Mrs."]}
        ]
      }
    }
  ]
}
""",
        return_objects=True,
    ) == {
        "resourceType": "Bundle",
        "id": "1",
        "type": "collection",
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "1",
                    "name": [
                        {
                            "use": "official",
                            "family": "Corwin",
                            "given": ["Keisha", "Sunny"],
                            "prefix": ["Mrs."],
                        },
                        {
                            "use": "maiden",
                            "family": "Goodwin",
                            "given": ["Keisha", "Sunny"],
                            "prefix": ["Mrs."],
                        },
                    ],
                }
            }
        ],
    }
    assert repair_json(
        '{\n"html": "<h3 id="aaa">Waarom meer dan 200 Technical Experts - "Passie voor techniek"?</h3>"}',
        return_objects=True,
    ) == {"html": '<h3 id="aaa">Waarom meer dan 200 Technical Experts - "Passie voor techniek"?</h3>'}
    assert repair_json(
        """
        [
            {
                "foo": "Foo bar baz",
                "tag": "#foo-bar-baz"
            },
            {
                "foo": "foo bar "foobar" foo bar baz.",
                "tag": "#foo-bar-foobar"
            }
        ]
        """,
        return_objects=True,
    ) == [
        {"foo": "Foo bar baz", "tag": "#foo-bar-baz"},
        {"foo": 'foo bar "foobar" foo bar baz.', "tag": "#foo-bar-foobar"},
    ]


def test_repair_json_skip_json_loads():
    assert (
        repair_json('{"key": true, "key2": false, "key3": null}', skip_json_loads=True)
        == '{"key": true, "key2": false, "key3": null}'
    )
    assert repair_json(
        '{"key": true, "key2": false, "key3": null}',
        return_objects=True,
        skip_json_loads=True,
    ) == {"key": True, "key2": False, "key3": None}
    assert (
        repair_json('{"key": true, "key2": false, "key3": }', skip_json_loads=True)
        == '{"key": true, "key2": false, "key3": ""}'
    )
    assert loads('{"key": true, "key2": false, "key3": }', skip_json_loads=True) == {
        "key": True,
        "key2": False,
        "key3": "",
    }


def _nested_repair_payload(depth: int) -> str:
    return ("{a: [" * depth) + "1" + ("]}" * depth)


def _find_real_recursion_payload() -> str:
    depth = 1
    recursion_limit = sys.getrecursionlimit()

    while depth <= recursion_limit:
        payload = _nested_repair_payload(depth)
        try:
            JSONParser(payload, None, False).parse()
        except RecursionError:
            return payload
        depth *= 2

    pytest.skip("Could not reproduce parser recursion on this runtime.")


def test_repair_json_normalizes_real_parser_recursion_error():
    payload = _find_real_recursion_payload()

    with pytest.raises(ValueError, match="supported parser recursion depth"):
        repair_json(payload, return_objects=True)


def test_ensure_ascii():
    assert repair_json("{'test_中国人_ascii':'统一码'}", ensure_ascii=False) == '{"test_中国人_ascii": "统一码"}'


def test_stream_stable():
    # default: stream_stable = False
    # When the json to be repaired is the accumulation of streaming json at a certain moment.
    # The default repair result is unstable.
    assert repair_json('{"key": "val\\', stream_stable=False) == '{"key": "val\\\\"}'
    assert repair_json('{"key": "val\\n', stream_stable=False) == '{"key": "val"}'
    assert (
        repair_json('{"key": "val\\n123,`key2:value2', stream_stable=False) == '{"key": "val\\n123", "key2": "value2"}'
    )
    assert repair_json('{"key": "val\\n123,`key2:value2`"}', stream_stable=True) == '{"key": "val\\n123,`key2:value2`"}'
    # stream_stable = True
    assert repair_json('{"key": "val\\', stream_stable=True) == '{"key": "val"}'
    assert repair_json('{"key": "val\\n', stream_stable=True) == '{"key": "val\\n"}'
    assert repair_json('{"key": "val\\n123,`key2:value2', stream_stable=True) == '{"key": "val\\n123,`key2:value2"}'
    assert repair_json('{"key": "val\\n123,`key2:value2`"}', stream_stable=True) == '{"key": "val\\n123,`key2:value2`"}'


def test_stream_stable_incomplete_strings_and_escapes():
    # When a streamed chunk ends inside a quoted string or in the middle of an escape
    # sequence, stream_stable must keep the intermediate result non-destructive: it
    # must not invent literal characters that disappear once the rest of the chunk
    # arrives, and the object shape must stay the same.

    # Incomplete plain string (chunk cut before the closing quote): just close it.
    assert repair_json('{"key": "val', stream_stable=True) == '{"key": "val"}'
    assert (
        repair_json('{"messages":[{"role":"assistant","content":"Hello', stream_stable=True)
        == '{"messages": [{"role": "assistant", "content": "Hello"}]}'
    )

    # Incomplete escaped character (lone trailing backslash): drop the dangling escape.
    assert repair_json('{"key": "val\\', stream_stable=True) == '{"key": "val"}'
    assert repair_json('{"messages":[{"content":"Hello \\', stream_stable=True) == (
        '{"messages": [{"content": "Hello "}]}'
    )

    # Incomplete unicode escape (\u with 0-3 of the 4 hex digits, the reported case):
    # drop the partial escape instead of leaking a literal "\\u..." that would vanish
    # once the rest of the code point arrives.
    assert repair_json('{"key": "val\\u', stream_stable=True) == '{"key": "val"}'
    assert repair_json('{"key": "val\\u4', stream_stable=True) == '{"key": "val"}'
    assert repair_json('{"key": "val\\u4e', stream_stable=True) == '{"key": "val"}'
    assert repair_json('{"key": "val\\u4e2', stream_stable=True) == '{"key": "val"}'
    # Incomplete \xXX hex escape behaves the same way.
    assert repair_json('{"key": "val\\x', stream_stable=True) == '{"key": "val"}'
    assert repair_json('{"key": "val\\x4', stream_stable=True) == '{"key": "val"}'
    # The reported message payload truncated mid \u4 escape stays a clean prefix.
    assert repair_json(
        '{"messages":[{"role":"assistant","content":"Hello \\u4',
        stream_stable=True,
    ) == '{"messages": [{"role": "assistant", "content": "Hello "}]}'

    # A genuinely malformed escape (non-hex digit) is NOT a truncation, so it must keep
    # the existing literal behavior because a later chunk cannot turn it into a valid escape.
    assert repair_json('{"key": "val\\uZ', stream_stable=True) == '{"key": "val\\\\uZ"}'

    # Completed follow-up chunk: the full \u4e2d escape resolves to the non-ASCII
    # character, both in the encoded JSON and as a decoded object, and the earlier
    # partial value is a clean prefix of the completed one (non-destructive streaming).
    completed = '{"messages":[{"role":"assistant","content":"Hello \\u4e2d"}]}'
    assert (
        repair_json(completed, stream_stable=True)
        == '{"messages": [{"role": "assistant", "content": "Hello \\u4e2d"}]}'
    )
    assert (
        repair_json(completed, stream_stable=True, ensure_ascii=False)
        == '{"messages": [{"role": "assistant", "content": "Hello \u4e2d"}]}'
    )
    partial_content = repair_json(
        '{"messages":[{"role":"assistant","content":"Hello \\u4',
        stream_stable=True,
        return_objects=True,
    )["messages"][0]["content"]
    completed_content = repair_json(completed, stream_stable=True, return_objects=True)["messages"][0]["content"]
    assert partial_content == "Hello "
    assert completed_content == "Hello \u4e2d"
    assert completed_content.startswith(partial_content)

    # The fix must not change non-stream behavior: there the partial escape stays literal.
    assert repair_json('{"key": "val\\u4', stream_stable=False) == '{"key": "val\\\\u4"}'
    assert repair_json('{"key": "val\\x4', stream_stable=False) == '{"key": "val\\\\x4"}'
    assert repair_json('{"key": "val\\u4e2d', stream_stable=False) == '{"key": "val\\u4e2d"}'


def test_logging():
    assert repair_json("{}", logging=True) == ({}, [])
    assert repair_json('{"key": "value}', logging=True) == (
        {"key": "value"},
        [
            {
                "context": 'y": "value}',
                "text": "While parsing a string missing the left delimiter in object value "
                "context, we found a , or } and we couldn't determine that a right "
                "delimiter was present. Stopping here",
            },
            {
                "context": 'y": "value}',
                "text": "While parsing a string, we missed the closing quote, ignoring",
            },
        ],
    )

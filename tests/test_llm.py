from __future__ import annotations

from core.llm import ask_json, extract_json_object, parse_models_response


def test_extract_plain_json() -> None:
    assert extract_json_object('{"exe": "GAME.EXE", "reason": "main"}') == {
        "exe": "GAME.EXE",
        "reason": "main",
    }


def test_extract_fenced_json() -> None:
    text = """Here you go:
```json
{"title": "Commander Keen", "search_terms": "commander keen", "year_hint": "1990"}
```
Hope that helps!
"""
    obj = extract_json_object(text)
    assert obj is not None
    assert obj["title"] == "Commander Keen"


def test_extract_trailing_prose() -> None:
    text = '{"ok": true, "cycles": "auto"} and then some trailing prose'
    obj = extract_json_object(text)
    assert obj is not None
    assert obj["ok"] is True


def test_invalid_json_returns_none() -> None:
    assert extract_json_object("not json at all") is None
    assert extract_json_object("") is None
    assert extract_json_object("```json\n[1,2,3]\n```") is None


def test_ask_json_no_key_returns_none() -> None:
    result = ask_json(
        "sys",
        "user",
        "{}",
        base_url="https://example.com/v1",
        api_key="",
        model="test",
    )
    assert result is None


def test_parse_models_response_filters_non_text() -> None:
    data = {
        "data": [
            {
                "id": "openai/gpt-4o-mini",
                "name": "GPT-4o Mini",
                "architecture": {
                    "modality": "text->text",
                    "output_modalities": ["text"],
                },
            },
            {
                "id": "black-forest-labs/flux",
                "name": "Flux",
                "architecture": {
                    "modality": "text->image",
                    "output_modalities": ["image"],
                },
            },
            {
                "id": "anthropic/claude-3.5-sonnet",
                "name": "Claude 3.5 Sonnet",
                "architecture": {
                    "modality": "text->text",
                    "output_modalities": ["text"],
                },
            },
        ]
    }
    models = parse_models_response(data)
    ids = [m["id"] for m in models]
    assert ids == [
        "anthropic/claude-3.5-sonnet",
        "openai/gpt-4o-mini",
    ]
    assert "black-forest-labs/flux" not in ids

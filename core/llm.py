"""Optional OpenAI-compatible LLM client for single-shot JSON assists."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def ask_json(
    system: str,
    user: str,
    schema_hint: str,
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout_seconds: float = 20.0,
) -> dict[str, Any] | None:
    """
    Call chat completions and parse a JSON object from the response.
    Returns None on any failure (no key, network, bad JSON).
    """
    if not api_key or not str(api_key).strip():
        return None
    if not base_url or not model:
        return None

    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    f"{system}\n\n"
                    "Respond with a single JSON object only. No markdown fences, no prose.\n"
                    f"Schema hint: {schema_hint}"
                ),
            },
            {"role": "user", "content": user},
        ],
    }
    body = json.dumps(payload).encode("utf-8")
    req = Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
            "User-Agent": "AI-DOS-Game-Launcher/1.0",
        },
    )
    try:
        with urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        content = (
            ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        )
        return extract_json_object(content)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError):
        return None
    except Exception:  # noqa: BLE001 — never raise into UI from optional LLM
        return None


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract a JSON object from model output (fences, trailing prose, etc.)."""
    if not text or not str(text).strip():
        return None
    s = str(text).strip()

    # Fenced ```json ... ```
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, re.DOTALL | re.IGNORECASE)
    if fence:
        s = fence.group(1).strip()

    # Direct parse
    parsed = _try_parse(s)
    if parsed is not None:
        return parsed

    # First {...} block
    start = s.find("{")
    end = s.rfind("}")
    if start >= 0 and end > start:
        parsed = _try_parse(s[start : end + 1])
        if parsed is not None:
            return parsed
    return None


def _try_parse(s: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def resolve_name(query: str, llm_cfg: dict[str, Any]) -> dict[str, Any]:
    """Fuzzy name resolution → {title, search_terms, year_hint}. Fallback: raw query."""
    fallback = {"title": query.strip(), "search_terms": query.strip(), "year_hint": ""}
    result = ask_json(
        system=(
            "You normalize fuzzy DOS game names for search. search_terms must be "
            "the short core title only, 1-3 words — no year, no 'DOS', no platform "
            "or edition words, since archive search matches all terms literally."
        ),
        user=f"User typed: {query!r}",
        schema_hint='{"title": str, "search_terms": str, "year_hint": str}',
        base_url=str(llm_cfg.get("base_url") or ""),
        api_key=str(llm_cfg.get("api_key") or ""),
        model=str(llm_cfg.get("model") or ""),
        timeout_seconds=float(llm_cfg.get("timeout_seconds") or 20),
    )
    if not result:
        return fallback
    return {
        "title": str(result.get("title") or fallback["title"]),
        "search_terms": str(result.get("search_terms") or fallback["search_terms"]),
        "year_hint": str(result.get("year_hint") or ""),
    }


def pick_exe_with_llm(
    title: str,
    files: list[str],
    llm_cfg: dict[str, Any],
) -> dict[str, Any] | None:
    """Optional exe pick → {exe, reason}. None means use heuristic."""
    listing = "\n".join(files[:80])
    return ask_json(
        system="You pick the best DOS game executable from a file list. Avoid INSTALL/SETUP.",
        user=f"Game title: {title}\nFiles:\n{listing}",
        schema_hint='{"exe": str, "reason": str}',
        base_url=str(llm_cfg.get("base_url") or ""),
        api_key=str(llm_cfg.get("api_key") or ""),
        model=str(llm_cfg.get("model") or ""),
        timeout_seconds=float(llm_cfg.get("timeout_seconds") or 20),
    )


def suggest_settings(
    title: str,
    year: str,
    llm_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Settings suggestion → {cycles, machine, sound, notes}. Fallback: defaults."""
    fallback = {"cycles": "auto", "machine": "", "sound": "", "notes": ""}
    result = ask_json(
        system="You suggest DOSBox Staging settings for a classic DOS game.",
        user=f"Title: {title}\nYear: {year or 'unknown'}",
        schema_hint='{"cycles": str, "machine": str, "sound": str, "notes": str}',
        base_url=str(llm_cfg.get("base_url") or ""),
        api_key=str(llm_cfg.get("api_key") or ""),
        model=str(llm_cfg.get("model") or ""),
        timeout_seconds=float(llm_cfg.get("timeout_seconds") or 20),
    )
    if not result:
        return fallback
    return {
        "cycles": str(result.get("cycles") or "auto"),
        "machine": str(result.get("machine") or ""),
        "sound": str(result.get("sound") or ""),
        "notes": str(result.get("notes") or ""),
    }


def test_connection(llm_cfg: dict[str, Any]) -> tuple[bool, str]:
    result = ask_json(
        system="Reply with JSON only.",
        user='Return {"ok": true}',
        schema_hint='{"ok": bool}',
        base_url=str(llm_cfg.get("base_url") or ""),
        api_key=str(llm_cfg.get("api_key") or ""),
        model=str(llm_cfg.get("model") or ""),
        timeout_seconds=float(llm_cfg.get("timeout_seconds") or 20),
    )
    if result and result.get("ok") is True:
        return True, "Connection OK."
    if not (llm_cfg.get("api_key") or "").strip():
        return False, "No API key configured."
    return False, "Could not get a valid JSON response from the LLM endpoint."


def list_models(
    *,
    base_url: str,
    api_key: str,
    timeout_seconds: float = 30.0,
) -> list[dict[str, str]]:
    """
    Fetch chat-capable models from an OpenAI-compatible /models endpoint
    (OpenRouter: GET {base_url}/models).

    Returns a list of {"id", "name"} sorted by id.
    Raises RuntimeError with a readable message on failure.
    """
    if not api_key or not str(api_key).strip():
        raise RuntimeError("No API key configured.")
    if not base_url or not str(base_url).strip():
        raise RuntimeError("No LLM base URL configured.")

    url = str(base_url).rstrip("/") + "/models"
    req = Request(
        url,
        method="GET",
        headers={
            "Authorization": f"Bearer {api_key.strip()}",
            "Accept": "application/json",
            "User-Agent": "AI-DOS-Game-Launcher/1.0",
        },
    )
    try:
        with urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
    except HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError(f"Models request failed (HTTP {exc.code}). {detail}".strip()) from exc
    except URLError as exc:
        raise RuntimeError(f"Network error listing models: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Models endpoint returned invalid JSON.") from exc

    return parse_models_response(data)


def parse_models_response(data: Any) -> list[dict[str, str]]:
    """Parse OpenAI/OpenRouter-style models list; keep text/chat-capable entries."""
    entries = data.get("data") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise RuntimeError("Unexpected models response shape (missing data list).")

    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in entries:
        if not isinstance(item, dict):
            continue
        model_id = str(item.get("id") or "").strip()
        if not model_id or model_id in seen:
            continue
        if not _is_chat_capable_model(item):
            continue
        name = str(item.get("name") or model_id).strip()
        seen.add(model_id)
        models.append({"id": model_id, "name": name})

    models.sort(key=lambda m: m["id"].lower())
    return models


def _is_chat_capable_model(item: dict[str, Any]) -> bool:
    """Prefer text/chat models; drop obvious image/audio-only entries."""
    arch = item.get("architecture") if isinstance(item.get("architecture"), dict) else {}
    modality = str(arch.get("modality") or "").lower()
    out_mods = arch.get("output_modalities") or item.get("output_modalities") or []
    if isinstance(out_mods, str):
        out_mods = [out_mods]
    out_lower = [str(m).lower() for m in out_mods]

    if out_lower:
        if "text" not in out_lower and not any("text" in m for m in out_lower):
            return False
    elif modality:
        # e.g. "text->text", "text+image->text"
        if "text" not in modality.split("->")[-1] and "->text" not in modality.replace(" ", ""):
            if modality in {"image", "image->image", "audio", "audio->audio"}:
                return False
            if "text" not in modality:
                return False
    return True

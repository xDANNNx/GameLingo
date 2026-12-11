"""Gemini-powered game localization with strict batch validation."""
import json
import re
import time
import requests


def _response_json(response):
    try:
        payload = response.json()
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        detail = response.text[:400] if response.text else "Empty response"
        raise RuntimeError(f"Gemini returned an unreadable response: {detail}") from exc
    text = text.strip()
    # Be tolerant of models that wrap JSON in a Markdown fence.
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.I)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Gemini returned invalid JSON: {text[:300]}") from exc


def translate_batch(texts, api_key, model="gemini-2.5-flash", game_context=None, timeout=90):
    if not api_key or not api_key.strip():
        raise ValueError("Gemini API key is missing.")
    if not texts:
        return []
    model = (model or "gemini-2.5-flash").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise ValueError("Invalid Gemini model name.")
    context = game_context or {}
    output = [""] * len(texts)
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"x-goog-api-key": api_key.strip(), "Content-Type": "application/json"}

    for start in range(0, len(texts), 20):
        batch = texts[start:start + 20]
        items = [{"id": i, "text": str(value)} for i, value in enumerate(batch)]
        prompt = (
            "You are an expert video-game localization translator translating English into natural, "
            "fluent Modern Standard Arabic. Do not translate mechanically. Infer meaning from context, "
            "keep character voice, tone, humor, and terminology consistent. Translate UI labels concisely. "
            "Preserve character/product/place names unless they have an established Arabic rendering. "
            "Do not translate placeholders ({0}, %s, {player}), control tokens, variables, or markup. "
            "Preserve meaningful line breaks and do not add explanations. "
            f"Game title: {context.get('name', 'unknown')}. "
            f"Detected engine: {context.get('engine', 'unknown')}. "
            "Return exactly one JSON array with one object per input, each object containing integer id "
            "and string translation. Include every id exactly once; do not add or omit entries.\n"
            + json.dumps(items, ensure_ascii=False)
        )
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        response = None
        for attempt in range(3):
            try:
                response = requests.post(endpoint, headers=headers, json=body, timeout=(10, timeout))
            except requests.RequestException as exc:
                if attempt == 2:
                    raise RuntimeError(f"Could not connect to Gemini: {exc}") from exc
                time.sleep(1.5 * (attempt + 1))
                continue
            if response.status_code == 200:
                break
            if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            detail = response.text[:500]
            raise RuntimeError(f"Gemini API error {response.status_code}: {detail}")
        if response is None or response.status_code != 200:
            raise RuntimeError("Gemini request failed after multiple attempts.")

        data = _response_json(response)
        if not isinstance(data, list):
            raise RuntimeError("Gemini response must be a JSON array.")
        seen = set()
        for item in data:
            if not isinstance(item, dict) or "id" not in item:
                raise RuntimeError("Gemini returned an entry without an id.")
            try:
                idx = int(item["id"])
            except (TypeError, ValueError) as exc:
                raise RuntimeError("Gemini returned an invalid entry id.") from exc
            if idx < 0 or idx >= len(batch) or idx in seen:
                raise RuntimeError("Gemini returned a duplicate or out-of-range entry id.")
            translation = item.get("translation")
            if not isinstance(translation, str) or not translation.strip():
                raise RuntimeError(f"Gemini returned an empty translation for entry {idx}.")
            seen.add(idx)
            output[start + idx] = translation.strip()
        if len(seen) != len(batch):
            missing = sorted(set(range(len(batch))) - seen)
            raise RuntimeError(f"Gemini omitted batch entries: {missing}")
        if start + 20 < len(texts):
            time.sleep(0.3)

    return output

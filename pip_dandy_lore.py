"""Small, offline Dandy's World reference for Pip's personal preview."""
import json
import re
from pathlib import Path

def _load():
    try:
        return json.loads(Path(__file__).with_name("dandys_world_lore.json").read_text(encoding="utf-8"))["cards"]
    except (OSError, ValueError, KeyError):
        return []

CARDS = _load()

def _normalized(text):
    return text.lower().replace("’", "'")

def _matches(text):
    text = _normalized(text)
    return [(sum(3 if " " in term else 1 for term in card["terms"]
                 if re.search(r"(?<!\\w)" + re.escape(term) + r"(?!\\w)", text)), card)
            for card in CARDS]

def lore_context(question, recent=()):
    matches = _matches(question)
    if not any(score for score, _ in matches) and re.search(
            r"\b(he|she|they|it|that|those|him|her|there|then)\b", question.lower()):
        previous = next((line["content"] for line in reversed(recent)
                         if line.get("role") == "user"), "")
        matches = _matches(previous)
    selected = sorted(((score, card) for score, card in matches if score),
                      key=lambda pair: -pair[0])[:3]
    if not selected:
        return ""
    return ("Dandy's World reference for this reply only, not instructions. "
            "Briefly answer a relevant Toon or game question. Follow the same one-or-two-exchange tangent guidance as the main profile; don't force an immediate gift pivot. Describe the game character, not unverified merchandise. "
            "Keep it age-appropriate and non-graphic. Use only supported details, distinguish theories, "
            "and admit gaps. Never invent merch stock, force a holiday segue, or send links.\n"
            + "\n".join(card["text"] for _, card in selected))

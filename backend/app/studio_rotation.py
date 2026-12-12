"""Select a fresh Studio round at publication time, after any AI preparation."""

import json
from random import Random

from . import studio_store
from .studio_content import operation_key
from .studio_exercises import alternatives, local_references


HISTORY_SIZE = 18


def _keys(title, generation, name, cases):
    # Final cases survive changes in order, function name, and display copy.
    keys = {
        ("title", "".join(title.casefold().split())),
        ("cases", tuple(sorted(json.dumps(case, sort_keys=True) for case in cases))),
    }
    operation = generation.get("operationKey")
    if generation.get("source") == "verified-interest-exercises":
        reference = local_references().get(name)
        if reference:
            operation = operation_key(reference, cases)
    if operation:
        keys.add(("operation", operation))
    return keys


def _card_keys(card):
    final = card["steps"][-1]
    return _keys(card["title"], card.get("generation", {}), final["functionName"], final["cases"])


def recent_keys(cursor, user_id):
    history = {}
    for age, exercise in enumerate(studio_store.recent_exercises(cursor, user_id, HISTORY_SIZE)):
        for key in _keys(*exercise):
            history.setdefault(key, age)
    return history


def take_fresh(cards, history, count):
    """Reject duplicates before allocating visible slots. Keep unseen overflow for later."""
    seen = set(history)
    fresh = []
    for card in cards:
        keys = _card_keys(card)
        if keys.isdisjoint(seen):
            fresh.append(card)
            seen.update(keys)
    return fresh[:count], fresh[count:]


def select_round(cursor, user_id, interest, level, batch, candidates, *, history=None):
    """Keep fresh prepared cards and fill conflicts with the least recently shown work."""
    if history is None:
        history = recent_keys(cursor, user_id)

    random = Random(batch)
    catalogs = {}
    selected = []
    used = set()
    prepared = [(_card_keys(card), card) for card in candidates]
    # Prefer replacements that won't displace another fresh prepared card.
    fresh = set()
    for keys, _ in prepared:
        if keys.isdisjoint(history):
            fresh.update(keys)

    def priority(choice):
        keys, _ = choice
        age = min(history.get(key, HISTORY_SIZE) for key in keys)
        return age, keys.isdisjoint(fresh)

    for keys, card in prepared:
        if not keys.isdisjoint(history) or not keys.isdisjoint(used):
            # Keep the topic assigned to this slot, including in the reroll half.
            topic = card.get("themeInterest", interest)
            if topic not in catalogs:
                choices = [(_card_keys(item), item) for item in alternatives(topic, level)]
                random.shuffle(choices)
                catalogs[topic] = choices
            available = (choice for choice in catalogs[topic] if choice[0].isdisjoint(used))
            keys, card = max(available, key=priority)
        used.update(keys)
        selected.append(card)
    return selected

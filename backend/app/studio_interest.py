"""Choose one stable learner interest for each Studio candidate slot."""

from hashlib import sha256
import unicodedata


def candidate_topics(interest, seed, count):
    topics = {}
    for part in interest.split(","):
        topic = unicodedata.normalize("NFC", part.strip())
        if topic:
            topics.setdefault(topic.casefold(), topic)
    distinct = tuple(topics.values()) or (interest,)
    start = int.from_bytes(sha256(str(seed).encode()).digest()[:8], "big") % len(distinct)
    return tuple(distinct[(start + slot) % len(distinct)] for slot in range(count))

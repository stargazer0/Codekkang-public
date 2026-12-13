"""Opt-in comparison on synthetic Studio requests. No accounts, cache or DB writes.

Run once in each web image with the same department endpoint and sample count.
Each sample is one independent public-pool slot with its normal retries and both
reviews. Keep the same initial goal seeds across runs. No model text is logged.
"""

import asyncio
import json
import os
from random import Random
from time import monotonic
from uuid import NAMESPACE_URL, uuid5

from backend.app import studio_content as studio
from backend.app.integrations import coursework_ai as ai


TOPICS = ("음악", "축구", "주식 차트", "게임", "여행")


class SampleClient:
    def __init__(self, client, row):
        self.client = client
        self.row = row

    async def request(self, step, payload, *, request_id):
        if step == "generate":
            self.row["ids"].append(request_id)
        else:
            self.row["reviews"] += 1
        result, meta = await self.client.request(step, payload, request_id=request_id)
        if step == "generate":
            self.row["concepts"].append(result["concept"])
        return result, meta


async def main():
    # Keep diagnostics separate from real traffic, including failed reviews.
    os.environ.pop("DB_PASSWORD", None)
    client = studio.configured_client()
    ai.GPU_SLOTS = 2
    studio.choice = Random(20261213).choice
    rows = {}

    async def record(request_id, purpose, reason, **kwargs):
        if purpose == "studio_generate":
            rows[kwargs["batch_id"]]["failures"].append(reason)

    studio.ai_failures.record = record
    # Each logical job uses a fresh client wrapper. No speculative slots.
    from contextvars import ContextVar
    current = ContextVar("current")
    studio.configured_client = lambda: SampleClient(client, current.get())

    async def sample(i, topic, level):
        batch = str(uuid5(NAMESPACE_URL, f"studio-live-dec13/{i}"))
        row = rows[batch] = dict(sample=i, topic=topic, level=level, ids=[], concepts=[],
                                 reviews=0, failures=[], passed=False)
        current.set(row)
        started = monotonic()

        async def accept(card):
            row["passed"] = True
            row["runner"] = card.get("runner_version", "legacy")
            return False

        try:
            await studio.generate_candidates(topic, level, batch_id=batch, count=1, on_candidate=accept)
        except Exception as error:
            row["error"] = type(error).__name__
        row["seconds"] = round(monotonic() - started, 2)
        print(json.dumps(row, ensure_ascii=False), flush=True)

    for index, topic in enumerate(TOPICS):
        await asyncio.gather(sample(2*index, topic, "BEGINNER"), sample(2*index+1, topic, "INTERMEDIATE"))


if __name__ == "__main__":
    asyncio.run(main())

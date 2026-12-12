"""Pool generation, both reviews and interactive work share the department GPU."""
import asyncio
import json

import httpx
import pytest

from backend.app.integrations import coursework_ai as ai
from backend.tests.test_coursework_ai import ENDPOINT, KEY, response


def test_all_clients_and_operations_share_four_slots_even_after_cancellation():
    async def run():
        release = asyncio.Event()
        full = asyncio.Event()
        active = peak = 0
        sent = []

        async def handle(request):
            nonlocal active, peak
            payload = json.loads(request.content)
            sent.append(payload["request_id"])
            active += 1
            peak = max(active, peak)
            if active == 4:
                full.set()
            try:
                await release.wait()
                if payload["request_id"] == "2":
                    raise httpx.ConnectError("test outage")
                return response(payload["step"], payload)
            finally:
                active -= 1

        def start(i):
            client = ai.CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(handle))
            step = ["generate", "topic", "grade", "rubric"][i % 4]
            return asyncio.create_task(client.request(step, {
                "concept": "auto", "concept_list": ai.CONCEPTS,
                "recent_wrong_concepts": [], "recent_practiced_concepts": [],
            }, request_id=str(i)))

        jobs = [start(i) for i in range(12)]
        await asyncio.wait_for(full.wait(), 1)
        jobs[0].cancel()  # A discarded draft can still be running on the GPU.
        jobs[5].cancel()  # A waiter must never launch.
        await asyncio.gather(jobs[0], jobs[5], return_exceptions=True)
        try:
            assert len(sent) == active == 4
        finally:
            release.set()
            outcomes = await asyncio.wait_for(asyncio.gather(*jobs, return_exceptions=True), 2)
        assert peak == 4 and active == 0
        assert isinstance(outcomes[2], ai.CourseworkError)
        assert set(sent) == {str(i) for i in range(12)} - {"5"}
        assert len([v for v in outcomes if isinstance(v, tuple)]) == 9

    asyncio.run(run())


def test_capacity_wait_is_bounded_and_never_reaches_wire(monkeypatch):
    async def run():
        monkeypatch.setattr(ai, "QUEUE_SECONDS", .01)
        gate = asyncio.Event()
        started = asyncio.Event()
        sent = []

        async def handle(request):
            sent.append(1)
            if len(sent) == 4:
                started.set()
            await gate.wait()
            return response("grade", json.loads(request.content))

        client = ai.CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(handle))
        running = [asyncio.create_task(client.request("grade", {})) for _ in range(4)]
        await asyncio.wait_for(started.wait(), 1)
        try:
            with pytest.raises(ai.CourseworkError, match="grade: queue_timeout"):
                await asyncio.wait_for(client.request("grade", {}), .5)
        finally:
            gate.set()
            await asyncio.gather(*running)
        await client.request("grade", {})
        assert len(sent) == 5

    asyncio.run(run())

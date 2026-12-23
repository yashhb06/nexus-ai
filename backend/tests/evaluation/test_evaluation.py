import json

import pytest

from tests.evaluation.cases import CASES, check


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c.id}-{c.kind.replace(' ', '-')}")
async def test_case(client, case):
    async with client.stream(
        "POST", "/api/v1/chat/stream", json={"message": case.question}
    ) as response:
        lines = [line async for line in response.aiter_lines() if line.startswith("data: ")]
    events = [json.loads(line[6:]) for line in lines]
    steps = [e["step"] for e in events if e["type"] == "step"]
    assert check(case, events[-1]["message"], steps) == []


@pytest.mark.parametrize(
    "question",
    ["Write me a poem.", "Who will win the next cricket match?", "Explain quantum physics.",
     "Give me investment advice.", "Help me with my homework."],
)  # fmt: skip
async def test_out_of_scope_examples(client, ask, question):
    reply = await ask(client, question)
    assert reply["outcome"] == "out_of_scope"
    assert reply["answer"].startswith("I'm designed to assist with company HR and IT")

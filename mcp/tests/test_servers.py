"""The real MCP servers, called over streamable HTTP and stdio."""

import json

import httpx
from langchain_mcp_adapters.client import MultiServerMCPClient

from config.servers import connections, url


def parse(result):
    blocks = result if isinstance(result, list) else [result]
    return [json.loads(b["text"]) for b in blocks]


async def tools_of(token, server):
    client = MultiServerMCPClient(connections(token, [server]))
    return {t.name: t for t in await client.get_tools(server_name=server)}


def test_http_servers_reject_missing_and_unknown_tokens(servers):
    for name in ("booking", "records", "clinical"):
        assert httpx.post(url(name), json={}).status_code == 401
        assert httpx.post(url(name), json={}, headers={"Authorization": "Bearer nope"}).status_code == 401


async def test_each_server_exposes_its_tools(servers):
    assert set(await tools_of("demo-arjun", "booking")) == {
        "search_doctors", "list_slots", "book_slot", "cancel_booking", "my_appointments"}
    assert "draft_soap" in await tools_of("demo-dr-meera", "clinical")
    assert set(await tools_of("demo-arjun", "knowledge")) == {"search_articles", "specialty_info"}


async def test_denials_come_back_as_structured_errors(servers):
    rec = await tools_of("demo-kavya", "records")
    [out] = parse(await rec["list_documents"].ainvoke({"patient_id": "pat-001"}))
    assert out["error"]["code"] == "NOT_YOUR_RECORD"
    clin = await tools_of("demo-arjun", "clinical")
    [out] = parse(await clin["draft_soap"].ainvoke({"encounter_id": "enc-001"}))
    assert out["error"]["code"] == "FORBIDDEN_ROLE"


async def test_token_decides_identity_not_arguments(servers):
    rec = await tools_of("demo-arjun", "records")
    docs = parse(await rec["list_documents"].ainvoke({}))
    assert {d["document_id"] for d in docs} == {"docu-101", "docu-102"}


async def test_resources_and_prompts(servers):
    client = MultiServerMCPClient(connections("demo-arjun", ["booking", "knowledge"]))
    async with client.session("booking") as s:
        res = await s.read_resource("booking://specialties")
        assert "cardiology" in res.contents[0].text
        prompts = (await s.list_prompts()).prompts
        assert [p.name for p in prompts] == ["reschedule"]
    async with client.session("knowledge") as s:
        res = await s.read_resource("kb://articles/endocrinology")
        assert "thyroid" in res.contents[0].text.lower()

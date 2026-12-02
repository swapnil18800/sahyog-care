"""List or call MCP tools directly, without a model. Good for debugging servers.

    uv run python -m clients.inspect_servers --as arjun
    uv run python -m clients.inspect_servers --as arjun --call booking.search_doctors '{"city": "Pune"}'
    uv run python -m clients.inspect_servers --as frontdesk --call records.list_documents '{}'
"""

from __future__ import annotations

import argparse
import asyncio
import json

from langchain_mcp_adapters.client import MultiServerMCPClient

from common.actors import ALIASES, resolve, token_for
from config.servers import SERVERS, connections


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as", dest="user", default="arjun", choices=sorted(ALIASES))
    parser.add_argument("--call", nargs=2, metavar=("SERVER.TOOL", "JSON_ARGS"))
    args = parser.parse_args()

    token = token_for(args.user)
    actor = resolve(token)
    # All servers, not just the role's, so you can watch the server-side denials.
    client = MultiServerMCPClient(connections(token))

    if args.call:
        server, tool_name = args.call[0].split(".", 1)
        tools = {t.name: t for t in await client.get_tools(server_name=server)}
        result = await tools[tool_name].ainvoke(json.loads(args.call[1]))
        for block in result if isinstance(result, list) else [result]:
            print(block.get("text", block) if isinstance(block, dict) else block)
        return

    print(f"As {actor.name} ({actor.role})\n")
    for name, cfg in SERVERS.items():
        visible = "yes" if actor.role in cfg["roles"] else "no (agent hides it)"
        print(f"== {name} [{cfg['transport']}] role sees it: {visible}")
        for tool in await client.get_tools(server_name=name):
            flag = "  (needs approval)" if tool.name in cfg["write_tools"] else ""
            print(f"   tool   {tool.name}{flag}: {tool.description.splitlines()[0]}")
        async with client.session(name) as session:
            for r in (await session.list_resources()).resources:
                print(f"   res    {r.uri}")
            for r in (await session.list_resource_templates()).resourceTemplates:
                print(f"   res    {r.uriTemplate}")
            for p in (await session.list_prompts()).prompts:
                print(f"   prompt {p.name}")
        print()


if __name__ == "__main__":
    asyncio.run(main())

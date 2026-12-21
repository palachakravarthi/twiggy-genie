import asyncio
import json
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = "http://localhost:8000"


async def call(s, name, args=None):
    r = await s.call_tool(name, args or {})
    text = r.content[0].text if r.content else ""
    print(f"\n[{name}] {'ERROR ' if r.isError else ''}{text[:400]}")
    return text, r.isError


async def main():
    tok = httpx.post(f"{BASE}/api/eval/token", timeout=60,
                     json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 5000}).json()["token"]
    async with streamablehttp_client(f"{BASE}/mcp", headers={"Authorization": f"Bearer {tok}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print(len(tools.tools), sorted(t.name for t in tools.tools))
            await call(s, "search_restaurants", {"limit": 2})
            await call(s, "get_menu", {"restaurant_id": "R001", "max_price": 300})
            await call(s, "add_to_cart", {"dish_id": "D0002"})                  # nonveg for a veg user -> error
            await call(s, "add_to_cart", {"dish_id": "D0001", "quantity": 2})
            await call(s, "add_to_cart", {"dish_id": "D0001", "quantity": 1, "mode": "set"})
            await call(s, "view_cart")
            await call(s, "place_order", {"confirmation_id": "3f2b8f0e-1111-4222-8333-444455556666"})  # invented -> error
            text, _ = await call(s, "preview_order")
            conf = json.loads(text)["confirmation_id"]
            text, _ = await call(s, "place_order", {"confirmation_id": conf})
            oid = json.loads(text)["order_id"]
            await call(s, "track_order", {"order_id": oid})
            await call(s, "cancel_order", {"order_id": oid})


asyncio.run(main())
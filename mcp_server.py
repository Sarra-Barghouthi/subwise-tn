"""
SubWise TN — MCP server (bonus).

Lets an AI assistant (Claude Desktop, Cursor, ...) use SubWise as a tool: the assistant can
answer "What's the cheapest music + video combo for a student with 35 TND?" by calling our API.

The MCP server does NOT touch the database: it calls the public REST API over HTTP,
so it works with the deployed version too (set SUBWISE_API_URL).

Run:   pip install "mcp>=2" requests
       python mcp_server.py                (stdio, for Claude Desktop)
"""
import os

import requests
from mcp.server.mcpserver import MCPServer

API = os.environ.get("SUBWISE_API_URL", "http://127.0.0.1:5000/api/v2").rstrip("/")
API_KEY = os.environ.get("SUBWISE_API_KEY")   # optional developer key (higher limits, usage tracked)
HEADERS = {"X-API-Key": API_KEY} if API_KEY else {}
mcp = MCPServer("subwise-tn")


def _get(path, **params):
    r = requests.get(f"{API}{path}", params={k: v for k, v in params.items() if v is not None},
                     headers=HEADERS, timeout=15)
    return r.json()


@mcp.tool()
def list_plans(category: str | None = None, audience: str | None = None, max_monthly_tnd: float | None = None) -> list:
    """List subscription plans available in Tunisia with their true monthly cost in TND.
    category: video | music | ai. audience: individual | student | duo | family."""
    return _get("/plans", category=category, audience=audience, max_monthly=max_monthly_tnd)


@mcp.tool()
def compare_services(services: str, audience: str | None = None) -> dict:
    """Compare services (comma-separated ids, e.g. 'netflix,shahid,spotify') by cheapest true monthly cost in TND."""
    return _get("/compare", services=services, audience=audience)


@mcp.tool()
def recommend_for_budget(budget_tnd: float, audience: str = "individual", categories: str = "video,music",
                         focus: str | None = None, avoid_international_card: bool = False) -> dict:
    """Best combination of subscriptions for a monthly budget in TND.
    focus: arabic | international. avoid_international_card: only plans payable without a CTI card."""
    return _get("/recommend", budget=budget_tnd, audience=audience, categories=categories, focus=focus,
                avoid_cti=str(avoid_international_card).lower())


@mcp.tool()
def ways_to_pay(service_id: str) -> dict:
    """Every way to pay for a service from Tunisia (official card, reseller, telco bundle), cheapest first."""
    return _get(f"/payment-routes/{service_id}")


@mcp.tool()
def where_to_watch(title: str) -> dict:
    """Which streaming platforms carry a movie/series in Tunisia, with the cheapest SubWise plan for each."""
    return _get("/watch", title=title)


if __name__ == "__main__":
    mcp.run()

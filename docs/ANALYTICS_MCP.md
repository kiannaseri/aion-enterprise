# AION Analytics MCP

## What it provides

AION exposes the six allowlisted read-only analytics tools through a separate authenticated MCP endpoint:

- `list_analytics_tools`
- `sales_summary`
- `top_product`
- `region_performance`
- `scrap_by_product`
- `inventory_snapshot`
- `daily_trend`

The MCP server uses the same fixed SQL registry as the REST API. It does not accept arbitrary SQL, write business records, or call a cloud LLM. Every tool returns the selected date range and evidence metadata.

## Local Windows setup

1. Run `scripts/setup_analytics_mcp.ps1` once. It generates a dedicated random bearer token and stores it in the gitignored `.env`.
2. Run `scripts/run_analytics_mcp.ps1`.
3. The local endpoint is `http://127.0.0.1:8001/mcp`.

The health endpoint is `/health`. Every MCP request requires the bearer token. Keep the token private.

## Claude Web connector

After a separately reviewed public HTTPS deployment exists:

1. Add a custom remote MCP connector in Claude Web.
2. Use the deployed endpoint ending in `/mcp`.
3. Add a fixed request header:
   - `Authorization`
   - `Bearer <AION_MCP_TOKEN>`
4. Enable the connector in the conversation.
5. First call `list_analytics_tools`, then test `sales_summary` for a known date range.

A local `127.0.0.1` endpoint cannot be reached by Claude's cloud service. A temporary tunnel may be used for a short smoke test only after reviewing the exposure risks. Do not expose this service publicly with real data or before authentication, RBAC, rate limits, audit logging, data-egress controls, and deployment secrets have been reviewed.

## Current limitations

- Synthetic data only.
- No user identity or role-based authorization; the bearer token grants access to all six read-only tools.
- No writes, approvals, or autonomous actions.
- The MCP endpoint is not deployed and has not been tested with a live Claude Web connector.

## Relationship to the unified Bridge

This standalone analytics-only endpoint is retained for isolated deployments and testing. The recommended single-connector endpoint is the unified server started by `scripts/run_bridge.ps1`; it exposes these same analytics tools together with the GitHub collaboration mailbox on port 8000. Use the unified Bridge guide when you want Claude Web to access both capabilities through one connector.

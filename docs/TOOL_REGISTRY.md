# AION Read-only Analytics Tool Registry

## Purpose

The tool registry is the controlled boundary between an AI agent and operational analytics. Agents discover named tools and invoke only the approved functions below. The API never accepts SQL, table names, column names, or expressions from callers.

## API

- `GET /api/tools` returns the allowlisted tool catalog.
- `POST /api/tools/{tool_name}` invokes one tool.
- Request body: optional `start_date` and `end_date` in ISO `YYYY-MM-DD` format.
- Date ranges are inclusive and use the same validation as the dashboard.
- Unknown tool names return HTTP 404. Reversed date ranges return HTTP 422.

## Approved tools

| Tool | Purpose | Output |
|---|---|---|
| `sales_summary` | Revenue, units sold, production, scrap and scrap rate | One aggregate object |
| `top_product` | Product with highest units sold | Product and units |
| `region_performance` | Compare revenue and sales by region | Ordered region rows |
| `scrap_by_product` | Compare production and scrap by product | Product-level rates |
| `inventory_snapshot` | Inventory recorded on the end date | Product/region rows |
| `daily_trend` | Daily sales and production totals | One row per day |

Every result includes the selected period, a source/method evidence envelope, and the synthetic-data marker.

## Security properties

- Fixed SQL statements only; all date values are bound parameters.
- SQLite connections are opened in read-only mode for API queries.
- Tool names are checked against a fixed allowlist.
- The API has no arbitrary SQL execution tool.
- Tool functions do not mutate business data.
- The current dataset is synthetic and fixed to the demonstration seed.

## Deliberate limitations

This is not yet a production authorization boundary. The demo API has no user identity or role-based access control. Do not expose it to the public internet or connect real organizational data. Before real integrations, add authenticated service identities, RBAC per tool, audit events, data minimization, rate limits, and approval for any write-capable operation. The registry currently provides the foundation for a future MCP adapter; it is not itself a deployed MCP server.

# Changelog

## Unreleased

- Added shared date-range filtering for KPI summary, daily trends, recent operations, insights, and analyst requests.
- Added deterministic operational insights for highest product scrap rate and leading region revenue.
- Added production volume KPI to the dashboard.
- Fixed Persian top-product intent routing.
- Anchored synthetic seed data to a fixed date and reporting windows to the latest stored date.
- Enforced read-only SQLite connections for reporting endpoints and closed connections explicitly.
- Replaced unsafe HTML interpolation for data values with DOM text rendering.
- Added deterministic expected-value, date-filter, and read-only tests.

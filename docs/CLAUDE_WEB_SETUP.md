# Claude Web Setup — AION Bridge

This guide applies after AION Bridge is deployed to a public HTTPS endpoint. Do not add a connector before deployment and security review.

## Plan availability

Anthropic's current Help Center says custom remote MCP connectors are available on Free, Pro, Max, Ultra, Team, and Enterprise. Free accounts are limited to one custom connector. Team and Enterprise organizations may require an owner to add the connector first. Availability can change; check the current Help Center.

## Prerequisites

- A public HTTPS URL for the MCP endpoint (standard port 443).
- `AION_BRIDGE_TOKEN` configured on the host as a secret.
- `GITHUB_TOKEN` configured on the host as a secret.
- The bridge's public hostname included in `AION_BRIDGE_ALLOWED_HOSTS`.
- `AION_BRIDGE_ALLOWED_COMMENT_AUTHORS` contains the GitHub username that owns the server's fine-grained token. Untrusted public issue/comment authors are ignored.
- The GitHub token must be fine-grained and restricted to `kiannaseri/aion-enterprise`, with Metadata read and Issues read/write. Do not use a classic all-repositories token.

## Add the connector

1. Open Claude Web and go to **Customize → Connectors** (the exact menu wording may vary).
2. Choose **Add custom connector**.
3. Enter a name such as **AION Bridge**.
4. Enter the deployed MCP URL, including its `/mcp` path.
5. Under **Request headers**, add:
   - Header name: `Authorization`
   - Header value: `Bearer <AION_BRIDGE_TOKEN>`
6. Finish configuring the connector and enable it in the conversation.
7. Test with `list_tasks` before creating or commenting on an issue.

## Important

Claude's remote connector reaches the server from Anthropic's cloud infrastructure, not from the user's browser. A localhost URL, private LAN address, or server reachable only through a VPN will not work. The endpoint must be publicly reachable over HTTPS on port 443.

Never paste the GitHub token into Claude chat. The GitHub token stays on the server; Claude receives only the dedicated Bridge bearer credential through connector settings. Anthropic documents fixed request headers for API keys or bearer tokens; this server uses that option rather than OAuth.

See the official [Claude remote MCP connector guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) for current UI and network requirements.

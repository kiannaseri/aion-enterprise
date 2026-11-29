# Claude Web Setup — AION Bridge

This guide applies after AION Bridge is deployed to a public HTTPS endpoint. Do not add a connector before deployment and security review.

## Plan availability

Anthropic's current Help Center says custom remote MCP connectors are available on Free, Pro, Max, Ultra, Team, and Enterprise. Free accounts are limited to one custom connector. Team and Enterprise organizations may require an owner to add the connector first. Availability can change; check the current Help Center.

## Prerequisites

- A public HTTPS URL for the MCP endpoint (standard port 443).
- `AION_BRIDGE_CLAUDE_TOKEN` configured on the host as a secret.
- `GITHUB_TOKEN` configured on the host as a secret.
- The bridge's public hostname included in `AION_BRIDGE_ALLOWED_HOSTS`.
- `AION_BRIDGE_ALLOWED_COMMENT_AUTHORS` contains the GitHub username that owns the server's fine-grained token. Untrusted public issue/comment authors are ignored.
- The GitHub token must be fine-grained and restricted to `kiannaseri/aion-enterprise`, with Metadata read and Issues read/write. Do not use a classic all-repositories token.

## Run the read-only connection test

The repository includes `scripts/test_bridge_connection.ps1`. It performs only:
- unauthenticated request rejection (expects HTTP 401);
- authenticated MCP initialize;
- initialized notification;
- MCP `tools/list` and required collaboration-tool discovery.

It does **not** create tasks, post comments, or modify GitHub. It reads the Claude bearer token from the gitignored `.env` file and never prints it.

After AION is running, open a second PowerShell window in the repository folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\test_bridge_connection.ps1
```

For a public HTTPS endpoint, pass its URL explicitly:

```powershell
.\scripts\test_bridge_connection.ps1 -Endpoint "https://<hostname>/mcp"
```

The exact hostname must also be present in `AION_BRIDGE_ALLOWED_HOSTS`, and the Bridge must have been restarted after that setting changed. The script refuses non-local HTTP URLs and refuses hostnames outside the allowlist. A passing result verifies transport/authentication/tool discovery only; it does not prove Claude's account connector has been configured.

## Add the connector

1. Open Claude Web and go to **Customize → Connectors** (the exact menu wording may vary).
2. Choose **Add custom connector**.
3. Enter a name such as **AION Enterprise**. The connector exposes both the GitHub task mailbox and the read-only analytics tools.
4. Enter the deployed MCP URL, including its `/mcp` path.
5. Under **Request headers**, add:
   - Header name: `Authorization`
   - Header value: `Bearer <AION_BRIDGE_CLAUDE_TOKEN>`
6. Finish configuring the connector and enable it in the conversation.
7. Test with `list_tasks` before creating or commenting on an issue.

## Important

Claude's remote connector reaches the server from Anthropic's cloud infrastructure, not from the user's browser. A localhost URL, private LAN address, or server reachable only through a VPN will not work. The endpoint must be publicly reachable over HTTPS on port 443.

Never paste the GitHub token into Claude chat. The GitHub token stays on the server; Claude receives only the dedicated Claude bearer credential through connector settings. This token is mapped to the `claude` actor; the caller cannot choose its own identity in tool arguments. Anthropic documents fixed request headers for API keys or bearer tokens; this server uses that option rather than OAuth.

See the official [Claude remote MCP connector guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) for current UI and network requirements.

## Temporary zero-cost smoke test (not production)

Cloudflare Quick Tunnels can expose a local service through a temporary HTTPS URL without a Cloudflare account or custom domain. This is suitable only for a short connector test.

1. Install the Cloudflare `cloudflared` CLI for Windows.
2. Run `scripts/setup_bridge.ps1` once to create the gitignored `.env`, then start the Bridge with `scripts/run_bridge.ps1`.
3. In a second PowerShell window, run:

```powershell
cloudflared tunnel --url http://localhost:8000
```

4. Copy the generated `https://<random>.trycloudflare.com` hostname. Keep this window open.
5. In the repository's untracked `.env`, set `AION_BRIDGE_ALLOWED_HOSTS` to that exact hostname (without scheme or path).
6. Restart the Bridge. Leave the Quick Tunnel process running.
7. Run the public endpoint smoke test as shown above, then add the connector URL as `https://<random>.trycloudflare.com/mcp` and configure the Authorization bearer request header as above.
8. When the test is over, stop both processes and rotate the temporary Bridge token if it was shared beyond the intended connector.

Quick Tunnels are temporary, have no uptime guarantee, and their hostname changes on each run. Anyone who obtains the URL can reach the service, so keep the bearer token secret. This is not a production deployment. The Bridge is configured for stateless JSON responses; if the MCP handshake fails through the Quick Tunnel, do not weaken authentication—use a named tunnel or a supported HTTPS host instead.

Official Cloudflare guide: https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/

## Prepare local secrets on Windows

From PowerShell in the repository folder, run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_bridge.ps1
```

The script asks for a fine-grained GitHub token using hidden input, generates separate Bridge bearer tokens locally, and writes them to the gitignored .env file. It does not send either secret anywhere. The GitHub token should be limited to this repository with Issues read/write and Metadata read. Never paste the .env contents into chat or commit them.

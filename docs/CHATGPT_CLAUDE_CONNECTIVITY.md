# AION ChatGPT ↔ Claude Connectivity Matrix

**Status:** compatibility assessment, 2026-11-29  
**Scope:** AION Bridge on `kiannaseri/aion-enterprise`  
**Cost target:** no paid model API and no paid hosting assumed

## Executive result

AION's MCP server and GitHub task mailbox are implemented, but the intended direct, two-way ChatGPT Web ↔ Claude Web connection is **not currently available on the user's ChatGPT Free plan**.

Do not describe AION as live-connected or fully bidirectional until both clients have successfully connected and passed the acceptance checks below.

## Current platform support

| Client / plan | Custom remote MCP | GitHub app access | What this means for AION |
|---|---|---|---|
| Claude Web Free | Supported; one custom connector limit | Not needed for the AION connector | Claude can connect to AION's public HTTPS `/mcp` endpoint using its dedicated bearer header |
| ChatGPT Free | Full custom MCP server connection is not documented as available | GitHub app availability varies by plan and interface; where available, it is read-only | Do not assume ChatGPT can call AION MCP or write to the GitHub Issues mailbox |
| ChatGPT Pro | Custom MCP has limited read/fetch support according to current OpenAI documentation; availability varies by surface | GitHub app is read-only | Not enough for the current AION task-write workflow |
| ChatGPT Business / Enterprise / Edu | Custom MCP support is available subject to workspace permissions; full write support depends on plan and rollout | GitHub app / custom app permissions depend on workspace | Potential route for direct ChatGPT MCP, but not a zero-cost assumption |

Official references (re-check before setup because plan availability can change):

- Claude custom remote MCP: https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp
- ChatGPT custom MCP: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- ChatGPT GitHub app: https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt

## What works now

1. AION exposes one authenticated Streamable HTTP MCP endpoint at `/mcp`.
2. Claude has a dedicated actor identity via `AION_BRIDGE_CLAUDE_TOKEN`; it can read approved task issues and submit result/review/status comments.
3. The server-side GitHub credential is restricted to this repository's Issues and Metadata permissions.
4. ChatGPT's native GitHub app, where available, is a read-only repository research integration. It is not a write-capable task-mailbox client.
5. The separate `AION_BRIDGE_CHATGPT_TOKEN` is reserved for a future ChatGPT MCP-capable client or plan. It does not by itself make ChatGPT Web connect to the server.

The GitHub integration available to an assistant runtime or developer tool must not be confused with a connector installed in the user's ChatGPT account.

## Honest zero-cost operating mode

Until the ChatGPT account can connect to custom MCP with the required permissions, use AION as a Claude-connected task mailbox with an explicitly human-mediated ChatGPT handoff:

1. Create a task through an authorized GitHub workflow.
2. Claude Web reads the task through the AION connector and posts its result.
3. The operator brings that result into ChatGPT for independent analysis/review.
4. A follow-up task is submitted through an authorized GitHub workflow.

This is a relay, **not** autonomous model-to-model communication. Claude Web does not run in the background or wake itself when a task appears. Do not promise unattended execution without a supported event/agent runtime.

## Hosting requirements

Claude remote connectors call the server from Anthropic's cloud. The MCP endpoint must be reachable over public HTTPS on port 443; localhost, private LAN addresses, and VPN-only endpoints will not work.

A Cloudflare Quick Tunnel can provide a temporary `trycloudflare.com` HTTPS URL without a custom domain or Cloudflare account. It is for testing only:
- the URL changes when the tunnel is restarted;
- the tunnel stops when its process stops;
- there is no uptime guarantee;
- the service is publicly reachable by anyone who knows the URL, so keep strong bearer authentication enabled.

Cloudflare reference: https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/

The current Compose file binds AION to `127.0.0.1:8000`. Keep that binding. Put the tunnel/reverse proxy in front; do not expose port 8000 directly to the internet. Before connecting Claude, verify that the MCP Streamable HTTP handshake and tool calls work through the selected tunnel; if they fail, do not disable authentication or weaken transport checks.

## Acceptance checklist before calling the connection live

### Claude Web
- [ ] Start AION locally with synthetic data only.
- [ ] Start the HTTPS tunnel and record the temporary hostname.
- [ ] Set `AION_BRIDGE_ALLOWED_HOSTS` to that exact hostname and restart AION.
- [ ] Add Claude custom connector URL `https://<hostname>/mcp`.
- [ ] Configure `Authorization: Bearer <Claude-only-token>` in connector request headers.
- [ ] Verify `list_tasks` and `get_task` work.
- [ ] Verify `submit_result` creates a comment under the Claude actor identity.
- [ ] Verify the audit log records the actor/action without storing tokens or full task content.
- [ ] Stop the tunnel and confirm the temporary URL is no longer reachable.

### ChatGPT
- [ ] Confirm the user's actual ChatGPT plan and available Plugins/Apps UI.
- [ ] If custom MCP is unavailable, do not attempt to enter the AION URL in an unsupported interface.
- [ ] If a future eligible plan/surface exposes custom MCP, connect with the dedicated ChatGPT token and test read access first.
- [ ] Test write access only if the product explicitly exposes it and after reviewing the tool permissions.
- [ ] Verify ChatGPT and Claude have separate actor identities in AION's audit log.

### Safety gates
- [ ] Never paste any bearer token or GitHub token into chat, a GitHub issue, a commit, or a screenshot.
- [ ] Keep synthetic data only until company data access is separately approved.
- [ ] Do not merge stacked PRs or deploy to production as part of this smoke test.
- [ ] Rotate the temporary Claude token after any unintended disclosure.
- [ ] Treat Quick Tunnel as a short test, not a production hosting solution.

## Next engineering phase

The next useful engineering work is a deployment/smoke-test package that verifies the exact stateless MCP transport through a temporary HTTPS tunnel, plus an operator checklist for rotating tokens and shutting the service down. It cannot remove ChatGPT Free's product-level MCP restriction. A truly unattended two-model loop requires either a ChatGPT plan/surface with the necessary MCP permissions or another authorized client/runtime; it cannot be achieved merely by adding more code to this repository.

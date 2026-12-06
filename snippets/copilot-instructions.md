<!-- Paste into .github/copilot-instructions.md if you are not using Copilot agent skills. -->
## Fancy Odds API

This project uses the Fancy Odds API (https://docs.fancyodds.live, contract at https://docs.fancyodds.live/openapi.json). Read the reference before writing code against it, and do not invent endpoints or fields.

- The key is in `FANCYODDS_KEY` and goes in the `X-API-Key` header, server-side only. `fg_test_` keys use `https://api-sandbox.fancyodds.live`, `fg_live_` keys `https://api.fancyodds.live`.
- Requests work only from allowlisted server IPs. A `403 forbidden` about the allowlist is not a code bug.
- Keep prices current with one `GET /v1/stream` (Server-Sent Events). Resume with `Last-Event-ID`; reconnect on a `reconnect` message, a drop, or 45 seconds of silence.
- A `market-update` carries the whole market: replace the stored copy.
- Read a market's `format` (`decimal`, `rate`, `line`, `range`) before using `price`. A bookmaker `rate` of 13 is decimal 1.13.
- Take bets only when `status` is `OPEN` and `stale` is not true.
- Settle from result entries; handle `SETTLED`, `CORRECTED`, `VOIDED` and `UNSETTLED`. The highest `seq` per market is current.

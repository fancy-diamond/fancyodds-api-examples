---
name: fancyodds-api
description: Build against the Fancy Odds API (fancyodds.live): live cricket, soccer and tennis odds over a Server-Sent Events stream and REST, with session fancy, Khado, bookmaker and match-odds markets and automatic results. Use when code calls api.fancyodds.live or api-sandbox.fancyodds.live, sends an X-API-Key starting fg_test_ or fg_live_, handles ev_/mk_/rn_ ids, or when the user asks to integrate an odds feed, a fancy or bookmaker market, a live odds stream, or result settlement from Fancy Odds.
license: MIT
---

# Fancy Odds API

Server-to-server API for live odds and results. One stream keeps a local copy of every market current; REST gives snapshots; a results feed says how each market ended.

The reference is https://docs.fancyodds.live/ and the machine-readable contract is https://docs.fancyodds.live/openapi.json. When either is reachable, prefer it over this file if they disagree. Never invent an endpoint, field or id format that is not in one of them or in the files of this skill.

## Before writing code

1. **Find the environment.** A key starting `fg_test_` works only on `https://api-sandbox.fancyodds.live`; `fg_live_` only on `https://api.fancyodds.live`. Using a key on the other base URL answers `403 forbidden`.
2. **Read the key from the environment** (`FANCYODDS_KEY`). Send it in the `X-API-Key` header. It is never accepted in the URL. Never put it in browser or mobile code, a repository, or a log.
3. **Call `GET /v1/me` first.** It returns the client's sports and limits (`maxStreams`, `maxEventsPerStream`, `delayMs`, `ratePerSec`; `0` means no limit). Write the integration to those limits, not to assumed ones.
4. **Expect an IP allowlist.** Requests are accepted only from the client's listed server addresses. A `403 forbidden` with "request IP is not on this client's allowlist" is not a code bug: the user must ask the Fancy Odds team to add the address. Say so; do not work around it.

## The shape of a correct integration

1. `GET /v1/events?state=inplay` (or `upcoming`) to learn which events exist.
2. Open **one** stream, `GET /v1/stream?events=…`, and keep a map of event id to event from what it sends.
3. Settle from `result` messages on the same stream, and backfill with `GET /v1/results?since=` after any gap.

Poll only if a long-lived connection is impossible: take `GET /v1/odds`, keep its `next`, then call `GET /v1/changes?since=` every second or two.

## Rules that are easy to get wrong

- **Read `format` before using `price`.** `decimal`: odds. `rate` (bookmaker): profit per 100, so decimal = 1 + rate / 100; a rate of 13 is 1.13, not 13. `line` (fancy): `price` is the line and `size` the rate; back is Yes, lay is No. `range` (Khado): back only, wins from `price` to `price + width − 1`. Details: `references/prices.md`.
- **Take bets only on `OPEN`.** Treat `SUSPENDED`, `BALL_RUNNING`, `CLOSED` and any market with `"stale": true` as closed for betting, even though prices may still be shown.
- **A `market-update` replaces the market.** It carries the whole market. Overwrite the stored copy; never merge fields.
- **Resume, do not restart.** Remember the `id` of the last stream message and send it as `Last-Event-ID` on reconnect, with the same `events`. `reconnect`, `error` and heartbeats have no id.
- **After a reconnect, look at `ready`.** `{"resumed": true}`: keep the local copy and apply what follows. `{"events": n}`: snapshots were sent; replace the local copy, and drop any event that got no snapshot.
- **Watch the heartbeat.** A `: heartbeat` comment arrives every 15 seconds. No bytes for 45 seconds means the connection is dead: reconnect.
- **A `reconnect` message is normal.** Every stream is rotated after about 14 minutes. Reconnect at once with the last id.
- **Handle all four result actions.** `SETTLED` settle; `CORRECTED` re-settle to the new result; `VOIDED` refund; `UNSETTLED` hold and wait. The entry with the highest `seq` for a market is the current one.
- **Ids are opaque.** Store `ev_…`, `mk_…`, `rn_…`, `cp_…` and every token exactly as received. Key on ids, never on names: names change, ids do not.
- **Sandbox limits are fixed:** prices 60 seconds old, 1 open stream, 5 events per stream listed by id (`events=all` answers `400`), 2 requests a second. Results are not delayed.

## Errors to handle, not just log

| Status | `code` | Do |
|---|---|---|
| 401 | `unauthorized` | Stop. The key is missing or unknown. |
| 403 | `forbidden` | Stop. IP not on the allowlist, key for the other environment, or account suspended. |
| 410 | `resync` | Token too old: take a fresh snapshot (`/v1/odds`) or restart results from `since=0`. |
| 429 | `rate_limited` | Wait for `Retry-After`. |
| 429 | `too_many_streams` | Close a stream first; do not retry in a loop. |
| 429 | `quota_exceeded` | Stop and tell the user: a plan allowance is used up. |
| 503 | `starting`, `maintenance` | Retry after a few seconds, backing off. |

Every response has `X-Request-Id`. Log it; the Fancy Odds team asks for it.

## Files in this skill

- `references/endpoints.md`: every endpoint, its parameters and its response.
- `references/stream.md`: the stream's messages, resuming, and the reconnect loop.
- `references/prices.md`: the four price formats with worked examples.
- `references/results.md`: result entries, the three result shapes, backfilling.
- `examples/stream.mjs`, `examples/stream.py`: complete stream clients with resume and a heartbeat watchdog. Start from these instead of writing a client from memory.
- `examples/poll.py`: the snapshot-and-changes loop for callers that cannot hold a stream.

## What this API is not

It does not take bets, hold balances or manage users: it supplies prices and results to the operator's own system. Pricing, plans, new keys, allowlist changes and enabling a sport or the scorecard and live TV widgets are done by the Fancy Odds team (https://fancyodds.live/telegram), not through the API.

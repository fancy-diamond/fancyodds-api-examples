# Endpoints

Base URL: `https://api-sandbox.fancyodds.live` (keys `fg_test_…`) or `https://api.fancyodds.live` (keys `fg_live_…`).
Headers on every request: `X-API-Key: <key>`. Recommended on REST: `Accept-Encoding: gzip` (event snapshots shrink about tenfold).
All times are UTC. Every response carries `X-Request-Id`.

| Method | Path | What it returns |
|---|---|---|
| GET | `/v1/me` | Client name, sports, limits, server time |
| GET | `/v1/sports` | Your sports with event counts |
| GET | `/v1/competitions?sport=` | Competitions that have events now |
| GET | `/v1/events?sport=&state=&competition=` | Every event you receive, without prices |
| GET | `/v1/events/{id}` | One event with every open market and price |
| GET | `/v1/odds?events=ev_…,ev_…` | Up to 50 events in full, plus a `next` token |
| GET | `/v1/stream?events=` | The live stream (Server-Sent Events). See `stream.md` |
| GET | `/v1/changes?since=&events=` | What a stream would have sent since a token |
| GET | `/v1/results?since=&limit=` | Every result entry, in order. See `results.md` |
| GET | `/v1/markets/{id}/result` | The current result of one market |
| GET | `/v1/events/{id}/results` | Every market of one event, settled or pending |

## GET /v1/me

```json
{
  "client": "Acme Sportsbook",
  "sports": ["cricket", "soccer", "tennis"],
  "limits": { "maxStreams": 5, "minPollMs": 1000, "maxEventsPerStream": 0, "delayMs": 0, "ratePerSec": 20 },
  "serverTime": "2026-11-09T21:08:31Z"
}
```

`0` in a limit means no limit (or no delay).

## GET /v1/sports

```json
{ "sports": [ { "sport": "cricket", "events": 17, "inplay": 3, "upcoming": 14 } ] }
```

A sport is its name in lower case with spaces as `-`, for example `cricket`, `soccer`, `tennis`.

## GET /v1/competitions

`sport` is optional.

```json
{ "competitions": [ { "id": "cp_uumfx68hmdwne54u", "name": "One Day Internationals", "sport": "cricket", "events": 2 } ] }
```

## GET /v1/events

All parameters optional: `sport`, `state` (`inplay` or `upcoming`), `competition` (a `cp_…` id).

```json
{
  "events": [
    {
      "id": "ev_k9wtucdybikxygkh",
      "name": "Pakistan v Sri Lanka",
      "sport": "cricket",
      "competition": { "id": "cp_uumfx68hmdwne54u", "name": "One Day Internationals" },
      "start": "2026-11-09T04:30:00Z",
      "state": "inplay",
      "inplay": true,
      "updatedAt": 1794258468524,
      "marketCount": 41
    }
  ]
}
```

`start` can be null. `updatedAt` is epoch milliseconds.

## GET /v1/events/{id}

The event summary fields plus `markets`: every open market. A market leaves the event when it is settled or closed.

The response has an `ETag`; send it back as `If-None-Match` to get `304 Not Modified` while nothing changed. It also has `X-Resume-Token`, a token for `/v1/changes`.

```json
{
  "id": "ev_k9wtucdybikxygkh",
  "name": "Pakistan v Sri Lanka",
  "sport": "cricket",
  "state": "inplay",
  "markets": [
    {
      "id": "mk_vf86825bva46g3qq", "name": "Match Odds",
      "type": "match_odds", "format": "decimal", "status": "OPEN", "inplay": true,
      "updatedAt": 1794258468524,
      "runners": [
        { "id": "rn_svsqaaiuqdfnetsf", "name": "Pakistan", "status": "OPEN",
          "back": [{ "price": 1.49, "size": 1525.4 }, { "price": 1.48, "size": 980 }],
          "lay":  [{ "price": 1.52, "size": 640.1 }] }
      ]
    }
  ]
}
```

Market fields: `type` is `match_odds`, `bookmaker` or `fancy`; `format` is `decimal`, `rate`, `line` or `range`; `status` is `OPEN`, `SUSPENDED`, `BALL_RUNNING` or `CLOSED`; `stale` is present and true when prices have stopped arriving. `back` and `lay` are ladders, best price first.

## GET /v1/odds

`events` is required: up to 50 ids, comma-separated. Events come back in the order asked.

```json
{
  "events":  [ { "id": "ev_k9wtucdybikxygkh", "name": "Pakistan v Sri Lanka", "markets": [] } ],
  "missing": ["ev_zizcp33rpuucwacg"],
  "next":    "9f2c41d0.18342"
}
```

`missing` lists ids you do not receive or that have ended. `next` is the token for `/v1/changes`.

## GET /v1/changes

Without `since`: only a starting token. With `since`: the latest state of each market that changed, and a new `next`.

`events` follows the stream's rule: a key with an events-per-stream limit (every sandbox key: 5) must list its event ids; `events=all` or no `events` answers `400 bad_request` on such a key.

```json
{
  "changes": [
    { "type": "market-update", "data": { "event": "ev_k9wtucdybikxygkh", "market": { "id": "mk_vf86825bva46g3qq" } } },
    { "type": "event-remove",  "data": { "id": "ev_qfsu3ku7736ttn69" } }
  ],
  "next": "9f2c41d0.18390"
}
```

`type` is one of `snapshot`, `market-update`, `market-remove`, `event-update`, `event-remove`, `result`; `data` is shaped as the stream message of the same name. A token too old to continue answers `410 resync`: take a fresh `/v1/odds` snapshot and carry on from its `next`.

## Limits

| Limit | When reached |
|---|---|
| Requests per second | `429 rate_limited` with `Retry-After`. A stream counts as one request however long it stays open. |
| Open streams | `429 too_many_streams` for a new stream. |
| Events per stream | `400 bad_request` when more are named than the plan allows. |
| Daily requests, monthly stream hours and data | Depends on the plan: `429 quota_exceeded`, a delay, or overage. Daily counts reset at 00:00 UTC, monthly on the 1st. |

Plans with allowances send what is left on every response: `X-Quota-Remaining: requests-today=187234; stream-minutes-month=118400`.

Some plans receive odds after a short delay (`delayMs`). The delay applies to prices only; results are never delayed.

## Errors

Body: `{ "code": "…", "message": "…" }`.

| Status | Code | Meaning |
|---|---|---|
| 400 | `bad_request` | A parameter is wrong; the message says which |
| 401 | `unauthorized` | No key, or a key that is not known |
| 403 | `forbidden` | IP not on the allowlist, key for the other environment, or account suspended |
| 404 | `not_found` | No such id, or not one of yours |
| 410 | `resync` | Token too old to continue: take a fresh snapshot |
| 429 | `rate_limited` | Too many requests per second |
| 429 | `too_many_streams` | All stream slots are in use |
| 429 | `quota_exceeded` | A plan allowance is used up |
| 503 | `starting` | The server is loading the feed after a restart; retry in a few seconds |
| 503 | `maintenance` | Planned maintenance; the message says until when |

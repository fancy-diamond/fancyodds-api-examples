# Results

Every result is recorded in order and reaches the client three ways: pushed on the stream as `result` messages, listed by `GET /v1/results`, and looked up by market or by event. Results are kept for 7 days and guaranteed for at least 48 hours after settlement. Results are never delayed, even on a plan or a sandbox key whose prices are.

## Actions

| `action` | Meaning | Do |
|---|---|---|
| `SETTLED` | The market's first result | Settle bets |
| `CORRECTED` | The earlier result was wrong | Re-settle to the new result |
| `VOIDED` | The market was cancelled, or corrected to void | Refund stakes |
| `UNSETTLED` | The result was withdrawn; a new one will follow | Hold settlement |

A market can have several entries over time. The one with the highest `seq` is current. Settlement code must be able to reverse and redo a market, and must be safe to run twice on the same entry (key it on `seq`).

## A result entry

```json
{
  "seq": 17327,
  "action": "SETTLED",
  "sport": "cricket",
  "event":  { "id": "ev_k9wtucdybikxygkh", "name": "Pakistan v Sri Lanka", "start": "2026-11-09T04:30:00Z" },
  "market": { "id": "mk_ywxwfni42227wbyh", "name": "To Win The Toss", "type": "bookmaker" },
  "winner": { "id": "rn_jz7r79c78pm4y3dp", "name": "Sri Lanka" },
  "settledAt": "2026-11-09T04:23:43Z",
  "at": "2026-11-09T04:23:45Z"
}
```

An entry carries a `winner` (a runner), or a `result` (a number, for line and range markets), or neither (void). See `prices.md` for settling a number against a line or a range.

## GET /v1/results?since=&limit=

`since` is the `next` from the previous call; `0` for everything kept. `limit` is up to 1000, default 500.

```json
{ "results": [ { "seq": 17326 }, { "seq": 17327 } ], "next": 17327, "more": false }
```

Store `next` durably and pass it as `since` next time: no entry is missed or repeated. While `more` is true, call again at once. If `since` is older than what is kept, the answer is `410 resync`: start again from `since=0`.

Use this to backfill after downtime, on first start, and as a periodic check alongside the stream.

## GET /v1/markets/{id}/result

```json
{
  "market": { "id": "mk_r4nd8w2qk6t3pyvh", "name": "29.3 over run NZ", "type": "fancy" },
  "event":  { "id": "ev_zizcp33rpuucwacg", "name": "New Zealand v India", "start": "2026-11-07T01:00:00Z" },
  "status": "SETTLED",
  "result": 91,
  "settledAt": "2026-11-07T05:27:16Z",
  "seq": 17001,
  "corrected": false
}
```

`status` is `SETTLED`, `VOIDED` or `PENDING` (no result yet, or withdrawn). `corrected` is true once a result has been changed. A market with no result yet has no `seq` and no `settledAt`. A market that is not yours, or whose result is older than is kept, answers `404`.

## GET /v1/events/{id}/results

```json
{
  "event": "ev_k9wtucdybikxygkh",
  "markets": [
    { "market": { "id": "mk_ywxwfni42227wbyh", "name": "To Win The Toss", "type": "bookmaker" },
      "event":  { "id": "ev_k9wtucdybikxygkh", "name": "Pakistan v Sri Lanka", "start": "2026-11-09T04:30:00Z" },
      "status": "SETTLED", "winner": { "id": "rn_jz7r79c78pm4y3dp", "name": "Sri Lanka" },
      "settledAt": "2026-11-09T04:23:43Z", "seq": 17327, "corrected": false },
    { "market": { "id": "mk_vf86825bva46g3qq", "name": "Match Odds", "type": "match_odds" },
      "event":  { "id": "ev_k9wtucdybikxygkh", "name": "Pakistan v Sri Lanka", "start": "2026-11-09T04:30:00Z" },
      "status": "PENDING", "corrected": false }
  ]
}
```

Here the top-level `event` is the event's id as a string. Each entry in `markets` is shaped like `/v1/markets/{id}/result`. Markets with a result come first, then the event's open markets as `PENDING`.

## The shapes differ: do not share one parser blindly

| Field | `/v1/results` and stream `result` | `/v1/markets/{id}/result` and each `markets[]` of `/v1/events/{id}/results` |
|---|---|---|
| `event` | `{"id", "name", "start"}` | The same object. At the top of `/v1/events/{id}/results`, a plain id string. |
| `market` | `{"id", "name", "type"}` | The same |
| `sport` | Yes | No |
| State | `action`: `SETTLED`, `CORRECTED`, `VOIDED`, `UNSETTLED` | `status`: `SETTLED` (also after a correction), `VOIDED`, `PENDING` |
| `winner`, `result` | When the entry has one | When the market has one |
| `settledAt` | Not on `UNSETTLED` | Not on `PENDING` |
| `seq` | Always: this entry's place | The latest entry's; absent when there has been no result |
| `at` | When the entry was recorded | No |
| `corrected` | No: watch for `CORRECTED` | Always |

`start` is left out when the event has no scheduled start.

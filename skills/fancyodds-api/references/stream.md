# The live stream

`GET /v1/stream?events=…` is a Server-Sent Events connection. You receive each event in full once, then only what changes, usually within a fraction of a second of the price moving.

## Which events

`events` is a comma-separated list of `ev_…` ids: up to 500, or up to the key's `maxEventsPerStream` when `/v1/me` shows one. Or `all` (the default when `events` is left out): every event the client receives, including ones that start later. `all` needs a key whose `maxEventsPerStream` is 0.

A sandbox key may follow at most 5 events per stream, listed by id, and hold 1 stream at a time. `events=all`, or no `events`, answers `400 bad_request` on a sandbox key. An id that is not live is accepted and simply sends nothing.

## Messages

| `event:` | `data:` | What to do |
|---|---|---|
| `snapshot` | An event in full, as from `/v1/events/{id}` | Store it under its id. Sent for each event on connect, and when a new event joins. |
| `ready` | `{"events": n}` or `{"resumed": true}` | Opening snapshots are done, or a reconnect resumed without them. Changes follow. |
| `market-update` | `{"event", "market"}` | One market, whole. Replace the stored market. Add it if it is new. |
| `market-remove` | `{"event", "market"}` where `market` is the id | Delete the market. Its result follows as a `result`. |
| `event-update` | The event's summary fields | Name, start or state changed (for example it went in play). Update those fields. |
| `event-remove` | `{"id"}` | The event ended or is no longer offered. Delete it. |
| `result` | A result entry | Settle. See `results.md`. |
| `reconnect` | `{}` or `{"reason": "rotate"}` | This connection is ending. Reconnect now with the last id. Has no id of its own. |
| `error` | `{"code", "message"}` | The stream then closes: for example `forbidden`, `quota_exceeded`, `maintenance`. Has no id. |

A comment line, `: heartbeat`, arrives every 15 seconds. It is not a message and has no id.

On the wire:

```
event: snapshot
id: 9f2c41d0.18342.17493
data: {"id":"ev_k9wtucdybikxygkh","name":"Pakistan v Sri Lanka","sport":"cricket","markets":[]}

event: ready
id: 9f2c41d0.18342.17493
data: {"events":1}

event: market-update
id: 9f2c41d0.18347.17493
data: {"event":"ev_k9wtucdybikxygkh","market":{"id":"mk_vf86825bva46g3qq","name":"Match Odds","type":"match_odds","format":"decimal","status":"OPEN","runners":[]}}

: heartbeat

event: market-remove
id: 9f2c41d0.18390.17493
data: {"event":"ev_k9wtucdybikxygkh","market":"mk_juc56fmwfmqx7gag"}

event: result
id: 9f2c41d0.18390.17494
data: {"seq":17494,"action":"SETTLED","sport":"cricket","market":{"id":"mk_juc56fmwfmqx7gag","name":"10 over run PAK","type":"fancy"},"result":64}
```

## Resuming after a disconnect

Every message except `reconnect`, `error` and heartbeats has an id such as `9f2c41d0.18342.17493`. Treat it as an opaque string. Reconnect with the last id received in the `Last-Event-ID` header (or, if the client cannot set headers, as `?lastEventId=`), with the same `events`.

| Case | You receive, in order | Do |
|---|---|---|
| Resumed | `ready` with `{"resumed": true}` and no snapshots; every result missed; then a message for each thing that changed while away | Keep the local copy and apply the changes. They are the latest state of each market, not every tick missed. |
| Not resumable (the id is too old, or from another server) | A `snapshot` of every event followed; `ready` with `{"events": n}`; every result missed; then changes | Replace the local copy with the snapshots. An event held locally that got no snapshot before `ready` has ended: drop it. No `event-remove` is sent for it. |
| No id (first connection) | Snapshots and `ready` | Results arrive only from now on. Collect earlier ones with `/v1/results`. |

Missed results are replayed on every reconnect that carries an id. If the results part of the id is older than is kept (7 days), the stream continues from the newest result: fill the gap from `/v1/results`.

## The reconnect loop

A client must reconnect in all of these cases, each time with the last id:

1. A `reconnect` message arrives. Every stream gets one after about 14 minutes, and whenever a server restarts.
2. The connection drops or errors.
3. Nothing at all (no message, no heartbeat) arrives for 45 seconds.

The stream starts with a `retry:` line: use it as the wait before reconnecting, so reconnects after a restart are spread out. Back off further on repeated failures.

Do not reconnect in a loop after an `error` message with `forbidden` or `quota_exceeded`, or after `401`, `403` or `429 too_many_streams` on connect. Those need a person.

## Falling behind

A slow consumer is not sent every tick it missed: it gets the latest state of each market. There is never a backlog of stale prices to work through, so do not build a queue that replays old updates.

## Common mistakes

- Opening one stream per event. One stream carries many events; streams are a limited allowance.
- Merging a `market-update` into the stored market. Replace it.
- Reconnecting without `Last-Event-ID`, which forces full snapshots every 14 minutes.
- Treating a missing `ready` as an error. Wait for it before trusting the local copy after a reconnect.
- Using a browser `EventSource` with the key. The key must stay on a server; pass prices on to browsers from your own backend.

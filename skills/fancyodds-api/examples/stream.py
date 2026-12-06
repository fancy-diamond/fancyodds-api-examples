"""Fancy Odds API: a complete stream client. Python 3.9+, needs only `requests`.

    FANCYODDS_KEY=fg_test_… EVENTS=ev_…,ev_… python stream.py

Keeps `book` (event id -> event) current, resumes with Last-Event-ID,
reconnects on a `reconnect` message, a dropped connection, or 45 seconds of
silence, and hands every result to settle() once.
"""
import json
import os
import sys
import time

import requests

BASE = os.environ.get("FANCYODDS_BASE_URL", "https://api-sandbox.fancyodds.live")
KEY = os.environ["FANCYODDS_KEY"]
EVENTS = os.environ.get("EVENTS", "")  # ids, or "all" on a live key with no events-per-stream limit

SILENCE_S = 45  # a heartbeat comes every 15 s
book = {}
settled_seq = set()
state = {"last_id": None, "retry_s": 3.0, "failures": 0}


class Fatal(Exception):
    """Needs a person: a bad key, an IP off the allowlist, a used-up allowance."""


# Replace these two with your own code.
def on_book(kind, event_id):
    print(kind, event_id, "events held:", len(book))


def settle(entry):
    winner = (entry.get("winner") or {}).get("name", entry.get("result", ""))
    print("result", entry["seq"], entry["action"], entry["market"]["name"], winner)


def apply(kind, data, seen):
    if kind == "snapshot":
        book[data["id"]] = data
        seen.add(data["id"])
        on_book("snapshot", data["id"])
    elif kind == "ready":
        if not data.get("resumed"):  # a full resync: what got no snapshot has ended
            for event_id in [e for e in book if e not in seen]:
                del book[event_id]
                on_book("ended", event_id)
        state["failures"] = 0
    elif kind == "market-update":
        event = book.get(data["event"])
        if event is not None:
            market = data["market"]
            for i, held in enumerate(event["markets"]):
                if held["id"] == market["id"]:
                    event["markets"][i] = market  # replace, never merge
                    break
            else:
                event["markets"].append(market)
            on_book("market-update", data["event"])
    elif kind == "market-remove":
        event = book.get(data["event"])
        if event is not None:
            event["markets"] = [m for m in event["markets"] if m["id"] != data["market"]]
    elif kind == "event-update":
        event = book.get(data["id"])
        if event is not None:
            event.update({k: v for k, v in data.items() if k != "markets"})
    elif kind == "event-remove":
        book.pop(data["id"], None)
        on_book("event-remove", data["id"])
    elif kind == "result":
        if data["seq"] not in settled_seq:
            settled_seq.add(data["seq"])
            settle(data)
    elif kind == "error":
        text = f"{data.get('code')}: {data.get('message')}"
        if data.get("code") in ("forbidden", "quota_exceeded"):
            raise Fatal(text)
        raise RuntimeError(text)


def connect_once():
    headers = {"X-API-Key": KEY, "Accept": "text/event-stream"}
    if state["last_id"]:
        headers["Last-Event-ID"] = state["last_id"]
    params = {"events": EVENTS} if EVENTS else None
    # The read timeout is the silence watchdog: no bytes for 45 s raises.
    with requests.get(BASE + "/v1/stream", headers=headers, params=params, stream=True, timeout=(10, SILENCE_S)) as res:
        if res.status_code != 200:
            try:
                body = res.json()
            except ValueError:
                body = {}
            what = f"{res.status_code} {body.get('code', '')}: {body.get('message', '')} (request {res.headers.get('X-Request-Id')})"
            if res.status_code in (400, 401, 403) or body.get("code") in ("too_many_streams", "quota_exceeded"):
                raise Fatal(what)
            if res.headers.get("Retry-After", "").isdigit():
                state["retry_s"] = float(res.headers["Retry-After"])
            raise RuntimeError(what)

        seen = set()  # events that got a snapshot on this connection
        kind, msg_id, data = "message", None, []
        for raw in res.iter_lines(chunk_size=1, decode_unicode=False):
            line = raw.decode("utf-8")
            if line == "":  # end of one message
                if data:
                    if kind == "reconnect":
                        return  # rotation or a restart: come back with last_id
                    apply(kind, json.loads("\n".join(data)), seen)
                    if msg_id:
                        state["last_id"] = msg_id  # only after the message was applied
                kind, msg_id, data = "message", None, []
            elif line.startswith(":"):
                pass  # heartbeat
            elif line.startswith("event:"):
                kind = line[6:].strip()
            elif line.startswith("id:"):
                msg_id = line[3:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].removeprefix(" "))
            elif line.startswith("retry:"):
                try:
                    state["retry_s"] = max(int(line[6:]) / 1000, 0.1)
                except ValueError:
                    pass


def main():
    while True:
        try:
            connect_once()
            state["failures"] = 0
        except Fatal as err:
            sys.exit(f"stopping: {err}")
        except (requests.RequestException, RuntimeError, ValueError) as err:
            state["failures"] += 1
            print("stream ended:", err, file=sys.stderr)
        time.sleep(min(state["retry_s"] * 2 ** min(state["failures"], 4), 30))


if __name__ == "__main__":
    main()

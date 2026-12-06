"""Fancy Odds API: the snapshot-and-changes loop, for callers that cannot hold
a stream open. Prefer the stream (stream.py): it is faster and uses far fewer
requests. Python 3.9+, needs only `requests`.

    FANCYODDS_KEY=fg_test_… EVENTS=ev_…,ev_… python poll.py
"""
import os
import sys
import time

import requests

BASE = os.environ.get("FANCYODDS_BASE_URL", "https://api-sandbox.fancyodds.live")
EVENTS = os.environ["EVENTS"]  # up to 50 ids for /v1/odds
RESULTS_FILE = os.environ.get("RESULTS_SINCE_FILE", "results.since")

http = requests.Session()
http.headers.update({"X-API-Key": os.environ["FANCYODDS_KEY"], "Accept-Encoding": "gzip"})
book = {}


def get(path, **params):
    """One request. Waits out rate limits and restarts; raises on anything a person must fix."""
    while True:
        res = http.get(BASE + path, params=params, timeout=15)
        if res.status_code == 429 and res.json().get("code") == "rate_limited":
            time.sleep(float(res.headers.get("Retry-After", 1)))
            continue
        if res.status_code == 503:
            time.sleep(3)
            continue
        return res


def fail(res):
    body = res.json()
    sys.exit(f"{res.status_code} {body.get('code')}: {body.get('message')} (request {res.headers.get('X-Request-Id')})")


def snapshot():
    res = get("/v1/odds", events=EVENTS)
    if res.status_code != 200:
        fail(res)
    body = res.json()
    book.clear()
    book.update({event["id"]: event for event in body["events"]})
    return body["next"]


def apply(change):
    kind, data = change["type"], change["data"]
    if kind == "snapshot":
        book[data["id"]] = data
    elif kind == "market-update" and data["event"] in book:
        markets = book[data["event"]]["markets"]
        markets[:] = [m for m in markets if m["id"] != data["market"]["id"]] + [data["market"]]
    elif kind == "market-remove" and data["event"] in book:
        book[data["event"]]["markets"] = [m for m in book[data["event"]]["markets"] if m["id"] != data["market"]]
    elif kind == "event-update" and data["id"] in book:
        book[data["id"]].update({k: v for k, v in data.items() if k != "markets"})
    elif kind == "event-remove":
        book.pop(data["id"], None)


def settle(entry):  # replace with your own settlement; key it on entry["seq"]
    print("result", entry["seq"], entry["action"], entry["market"]["name"])


def collect_results():
    since = open(RESULTS_FILE).read().strip() if os.path.exists(RESULTS_FILE) else "0"
    while True:
        res = get("/v1/results", since=since, limit=500)
        if res.status_code == 410:  # older than is kept: start over
            since = "0"
            continue
        if res.status_code != 200:
            fail(res)
        body = res.json()
        for entry in body["results"]:
            settle(entry)
        since = str(body["next"])
        with open(RESULTS_FILE, "w") as f:  # store it durably, after settling
            f.write(since)
        if not body["more"]:
            return


def main():
    poll_s = max(get("/v1/me").json()["limits"].get("minPollMs", 1000) / 1000, 1.0)
    token = snapshot()
    while True:
        res = get("/v1/changes", since=token, events=EVENTS)
        if res.status_code == 410:  # token too old: take a fresh snapshot
            token = snapshot()
        elif res.status_code != 200:
            fail(res)
        else:
            body = res.json()
            for change in body["changes"]:
                if change["type"] != "result":  # results are settled from /v1/results below
                    apply(change)
            token = body["next"]
        collect_results()
        time.sleep(poll_s)


if __name__ == "__main__":
    main()

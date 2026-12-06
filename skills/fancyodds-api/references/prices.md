# Reading prices

Each market has a `format`. It decides what `price` and `size` mean in every cell of `back` and `lay`. Always read `format` first.

| `format` | Used by | `price` | `size` |
|---|---|---|---|
| `decimal` | Match odds, Yes/No, Odd/Even | Decimal odds | Amount available |
| `rate` | Bookmaker | Profit per 100 staked | Depth |
| `line` | Fancy: runs, wickets, totals | The line | The rate (profit per 100) |
| `range` | Khado | The first winning score | The rate; the cell also has `width` |

## decimal

A stake of 100 at 2.88 returns 288 (profit 188).

## rate

Decimal = 1 + rate / 100. A rate of 13 is decimal 1.13. A rate of 625 is decimal 7.25. Never show or use a bookmaker rate as if it were decimal odds.

## line

`back` is Yes: it wins if the result reaches the line. `lay` is No: it wins if the result stays below the line. The two sides can quote different lines and different rates.

Example, "10 over run NZ" with No at line 91 rate 110, and Yes at line 91 rate 90:

- Yes 100 at 91 wins 90 if the result is 91 or more.
- No 100 at 91 wins 100 if the result is below 91, otherwise loses 110.

## range

Back only (`lay` is empty). The cell wins when the result is from `price` to `price + width − 1`.

```json
{
  "id": "mk_t6qdx3mzh8wa2ykc", "name": "10 over Khado run SL",
  "type": "fancy", "format": "range", "status": "OPEN",
  "runners": [
    { "id": "rn_c4hz9ve2qn7xkt3b", "name": "10 over Khado run SL", "status": "OPEN",
      "back": [{ "price": 45, "size": 90, "width": 8 }], "lay": [] }
  ]
}
```

This wins on 45 to 52 runs; a stake of 100 wins 90. `width` appears only on range markets.

## Settling line and range markets

Their result arrives as a number in `result`, not as a `winner`.

- line, Yes (back) at line L: wins when `result >= L`.
- line, No (lay) at line L: wins when `result < L`.
- range at `price` P and `width` W: wins when `P <= result <= P + W − 1`.

## Market status

| `status` | Meaning |
|---|---|
| `OPEN` | Prices are live. The only status on which to take bets. |
| `SUSPENDED` | Temporarily not tradeable: a goal, a wicket, a review, or the feed check (`"stale": true`). Prices may still be shown. |
| `BALL_RUNNING` | Cricket: the ball is in play. Not tradeable until it is dead. |
| `CLOSED` | Finished. The market leaves the event shortly after; its result follows on the results feed. |

A market with `"stale": true` is shown as `SUSPENDED` until prices flow again.

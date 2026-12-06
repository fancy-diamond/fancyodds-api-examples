// Fancy Odds API: a complete stream client. Node 18+, no dependencies.
//
//   FANCYODDS_KEY=fg_test_… EVENTS=ev_…,ev_… node stream.mjs
//
// Keeps `book` (event id -> event) current, resumes with Last-Event-ID,
// reconnects on a `reconnect` message, a dropped connection, or 45 seconds
// of silence, and hands every result to settle() once.

const BASE = process.env.FANCYODDS_BASE_URL || 'https://api-sandbox.fancyodds.live'
const KEY = process.env.FANCYODDS_KEY
const EVENTS = process.env.EVENTS || '' // ids, or "all" on a live key with no events-per-stream limit
if (!KEY) throw new Error('set FANCYODDS_KEY')

const SILENCE_MS = 45_000 // a heartbeat comes every 15 s
const book = new Map()
const settledSeq = new Set()
let lastId = null
let retryMs = 3000
let failures = 0

// Replace these two with your own code.
function onBook(kind, eventId) { console.log(kind, eventId, 'events held:', book.size) }
function settle(entry) { console.log('result', entry.seq, entry.action, entry.market.name, entry.winner?.name ?? entry.result ?? '') }

class Fatal extends Error {}

function apply(type, data, seen) {
  switch (type) {
    case 'snapshot':
      book.set(data.id, data); seen?.add(data.id); onBook('snapshot', data.id); break
    case 'ready':
      // A full resync: anything we held that got no snapshot has ended.
      if (!data.resumed && seen) for (const id of [...book.keys()]) if (!seen.has(id)) { book.delete(id); onBook('ended', id) }
      failures = 0
      break
    case 'market-update': {
      const ev = book.get(data.event); if (!ev) break
      const i = ev.markets.findIndex((m) => m.id === data.market.id)
      if (i >= 0) ev.markets[i] = data.market; else ev.markets.push(data.market) // replace, never merge
      onBook('market-update', data.event); break
    }
    case 'market-remove': {
      const ev = book.get(data.event); if (ev) ev.markets = ev.markets.filter((m) => m.id !== data.market)
      break
    }
    case 'event-update': {
      const ev = book.get(data.id); if (ev) Object.assign(ev, data, { markets: ev.markets })
      break
    }
    case 'event-remove':
      book.delete(data.id); onBook('event-remove', data.id); break
    case 'result':
      if (!settledSeq.has(data.seq)) { settledSeq.add(data.seq); settle(data) }
      break
    case 'error':
      if (data.code === 'forbidden' || data.code === 'quota_exceeded') throw new Fatal(`${data.code}: ${data.message}`)
      throw new Error(`${data.code}: ${data.message}`)
  }
}

async function connectOnce() {
  const url = new URL('/v1/stream', BASE)
  if (EVENTS) url.searchParams.set('events', EVENTS)
  const headers = { 'X-API-Key': KEY, Accept: 'text/event-stream' }
  if (lastId) headers['Last-Event-ID'] = lastId

  const abort = new AbortController()
  let watchdog
  const alive = () => { clearTimeout(watchdog); watchdog = setTimeout(() => abort.abort(new Error('no data for 45 s')), SILENCE_MS) }
  alive()

  try {
    const res = await fetch(url, { headers, signal: abort.signal })
    if (!res.ok) {
      const body = await res.json().catch(() => ({}))
      const what = `${res.status} ${body.code || ''}: ${body.message || ''} (request ${res.headers.get('x-request-id')})`
      // These need a person, not a retry loop.
      if ([400, 401, 403].includes(res.status) || ['too_many_streams', 'quota_exceeded'].includes(body.code)) throw new Fatal(what)
      const wait = Number(res.headers.get('retry-after')); if (wait > 0) retryMs = wait * 1000
      throw new Error(what)
    }

    const seen = new Set() // events that got a snapshot on this connection
    const decoder = new TextDecoder()
    let buffer = '', type = 'message', id = null, data = []
    for await (const chunk of res.body) {
      alive()
      buffer += decoder.decode(chunk, { stream: true })
      let nl
      while ((nl = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, nl).replace(/\r$/, ''); buffer = buffer.slice(nl + 1)
        if (line === '') { // end of one message
          if (data.length) {
            if (type === 'reconnect') return // rotation or a restart: come back with lastId
            apply(type, JSON.parse(data.join('\n')), seen)
            if (id) lastId = id // only after the message was applied
          }
          type = 'message'; id = null; data = []
        } else if (line.startsWith(':')) { /* heartbeat */ }
        else if (line.startsWith('event:')) type = line.slice(6).trim()
        else if (line.startsWith('id:')) id = line.slice(3).trim()
        else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''))
        else if (line.startsWith('retry:')) { const n = Number(line.slice(6)); if (n > 0) retryMs = n }
      }
    }
  } finally { clearTimeout(watchdog) }
}

for (;;) {
  try { await connectOnce(); failures = 0 }
  catch (err) {
    if (err instanceof Fatal) { console.error('stopping:', err.message); process.exit(1) }
    failures++; console.error('stream ended:', err.message)
  }
  const wait = Math.min(retryMs * 2 ** Math.min(failures, 4), 30_000)
  await new Promise((r) => setTimeout(r, wait))
}

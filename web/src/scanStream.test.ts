import { expect, test } from 'vitest'
import { readScan, scanEnded, scanEvent, scanLines, takeScan, type ScanEvent } from './scanStream'
import { ageSentence, scanSentence, systemRows } from './systems'
import { loadScan } from './testFixtures'
import { isScan, type ScanMessage } from './wire'

const FINAL = loadScan()
const NO_ROW: ScanMessage = { ...FINAL, tranches: [], unread: [], done: false }
const ONE_ROW: ScanMessage = { ...FINAL, tranches: FINAL.tranches.slice(0, 1), unread: [], done: false }
const REMEMBERED: ScanMessage = { ...FINAL, age: 42 }
const FAILED = '{"type":"scan_failed","schema":1,"text":"the scan broke"}'

test('W1020 the stream reads as whole lines, whatever the chunk borders', async () => {
  const lines = scanLines()
  expect(lines.push('{"a":')).toEqual([])
  expect(lines.push('1}\n{"b":2}\n\n{"c"')).toEqual(['{"a":1}', '{"b":2}'])
  expect(lines.push(':3}')).toEqual([])
  expect(lines.end()).toEqual(['{"c":3}'])
  expect(lines.end()).toEqual([])

  const text = [NO_ROW, ONE_ROW, FINAL].map((message) => JSON.stringify(message) + '\n').join('')
  const cut = Math.floor(text.length / 3)
  const chunks = [text.slice(0, cut), text.slice(cut, 2 * cut), text.slice(2 * cut)].map((chunk) => new TextEncoder().encode(chunk))
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk)
      controller.close()
    },
  })
  const events: ScanEvent[] = []
  expect(await readScan(new Response(body), (event) => events.push(event))).toBe(true)
  expect(events).toEqual([{ scan: NO_ROW }, { scan: ONE_ROW }, { scan: FINAL }])
  // An answer of one JSON document with no newline reads as its one line; an answer cut short has not ended.
  const single: ScanEvent[] = []
  expect(await readScan(new Response(JSON.stringify(FINAL)), (event) => single.push(event))).toBe(true)
  expect(single).toEqual([{ scan: FINAL }])
  expect(await readScan(new Response(JSON.stringify(ONE_ROW) + '\n'), () => {})).toBe(false)
  expect(await readScan(new Response(JSON.stringify(REMEMBERED) + '\n'), () => {})).toBe(false)
  const broken: ScanEvent[] = []
  expect(await readScan(new Response(JSON.stringify(NO_ROW) + '\n' + FAILED + '\n'), (event) => broken.push(event))).toBe(true)
  expect(broken).toEqual([{ scan: NO_ROW }, { failed: 'the scan broke' }])
})

test('W1021 each scan message replaces the held scan, and so the rows', () => {
  const addresses = (scan: ScanMessage | null) => systemRows(scan, 'dds:5').map((row) => row.address)
  let held = takeScan(null, NO_ROW)
  expect(held).toBe(NO_ROW)
  expect(addresses(held)).toEqual(['dds:5'])
  held = takeScan(held, ONE_ROW)
  expect(addresses(held)).toEqual(['dds:5', 'dds:0:eno1'])
  held = takeScan(held, FINAL)
  expect(addresses(held)).toEqual(['dds:5', 'dds:0:eno1', 'dds:0:lo', 'dds:71:eno1'])
  // A remembered scan stays while the new scan has no row; its first row, or its end with none, replaces it.
  expect(takeScan(REMEMBERED, NO_ROW)).toBe(REMEMBERED)
  expect(addresses(takeScan(REMEMBERED, NO_ROW))).toEqual(['dds:5', 'dds:0:eno1', 'dds:0:lo', 'dds:71:eno1'])
  expect(takeScan(REMEMBERED, ONE_ROW)).toBe(ONE_ROW)
  const nothing: ScanMessage = { ...FINAL, tranches: [] }
  expect(takeScan(REMEMBERED, nothing)).toBe(nothing)
  expect(takeScan(FINAL, NO_ROW)).toBe(NO_ROW)

  expect(scanEvent(JSON.stringify(ONE_ROW))).toEqual({ scan: ONE_ROW })
  expect(scanEvent(FAILED)).toEqual({ failed: 'the scan broke' })
  expect([scanEvent('{"type":"scan"'), scanEvent('{"type":"start","schema":1}'), scanEvent('{"type":"scan_failed","schema":2,"text":"x"}')]).toEqual([null, null, null])
  // A remembered scan opens the answer of a newer scan, so it does not end it.
  expect([NO_ROW, ONE_ROW, FINAL, REMEMBERED].map((scan) => scanEnded({ scan }))).toEqual([false, false, true, false])
  expect(scanEnded({ failed: 'the scan broke' })).toBe(true)
})

test('W1022 the age line says how old the rows are and whether a new scan runs', () => {
  const texts = [0, 41.6, 119, 120, 3700].map((seconds) => ageSentence(seconds, false))
  expect(texts).toEqual([
    'Rows from a scan 0 s ago.', 'Rows from a scan 42 s ago.', 'Rows from a scan 119 s ago.', 'Rows from a scan 2 min ago.', 'Rows from a scan 61 min ago.',
  ])
  expect(ageSentence(41.6, true)).toBe('Rows from a scan 42 s ago. A new scan is running.')
  expect(ageSentence(3700, true)).toBe('Rows from a scan 61 min ago. A new scan is running.')
})

test('W1023 the sentence of a running scan reads Listening, and both name the quick look', () => {
  const head = ' 10 s on 233 domains and 3 interfaces'
  const quick = { domain: 5, interfaces: ['eno1', 'lo'] }
  expect(FINAL.schema).toBe(2)
  expect(scanSentence(FINAL)).toBe(`Listened${head}; probed local domains 0, 74 on lo`)
  expect(scanSentence({ ...FINAL, done: false })).toBe(`Listening${head}; probing local domains 0, 74 on lo`)
  expect(scanSentence({ ...FINAL, quick })).toBe(`Listened${head}; probed dds:5 on eno1, lo; probed local domains 0, 74 on lo`)
  expect(scanSentence({ ...FINAL, quick, done: false })).toBe(`Listening${head}; probing dds:5 on eno1, lo; probing local domains 0, 74 on lo`)
  expect(scanSentence({ ...FINAL, quick, probed: [], done: false })).toBe(`Listening${head}; probing dds:5 on eno1, lo`)
  // A schema 1 message has no `quick` and no `done`: it reads as a finished scan.
  const { quick: _quick, done: _done, ...rest } = FINAL
  const older = { ...rest, schema: 1 }
  expect(isScan(older)).toBe(true)
  expect(scanSentence(older as ScanMessage)).toBe(`Listened${head}; probed local domains 0, 74 on lo`)
  expect(isScan({ ...FINAL, schema: 3 })).toBe(false)
})

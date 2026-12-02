import { expect, test } from 'vitest'
import {
  formAddress, nextAddress, pickerOptions, scanSentence, serverLines, startPicks, systemRows, unreadLines,
} from './systems'
import { START, loadScan } from './testFixtures'

test('W401 one row per tranche, the shell row first', () => {
  const rows = systemRows(loadScan(), 'dds:5')
  expect(rows.map((r) => r.address)).toEqual(['dds:5', 'dds:0:eno1', 'dds:0:lo', 'dds:71:eno1'])
  expect(rows[0]).toMatchObject({ shell: true, processes: '-', hosts: '-', vendors: '-', foundBy: 'shell', labels: [] })
  expect(rows.slice(1).every((r) => !r.shell)).toBe(true)
  expect(rows[3]).toMatchObject({
    processes: '2', hosts: '2', vendors: 'Cyclone DDS 1, Fast DDS 1', foundBy: 'multicast',
    labels: ['talker[1005] on fake-host', 'listener[1006] on fake-robot'],
  })
  expect(rows[1].foundBy).toBe('multicast, probe')
  const tagged = systemRows(loadScan(), 'dds:0:lo')
  expect(tagged.map((r) => [r.address, r.shell])).toEqual([['dds:0:eno1', false], ['dds:0:lo', true], ['dds:71:eno1', false]])
  expect(tagged[1]).toMatchObject({ processes: '3', foundBy: 'probe' })
})

test('W402 the form writes the address of its picks and checks physical interfaces and lo at the start', () => {
  expect(formAddress(5, [])).toBe('dds:5')
  expect(formAddress(77, ['eno1', 'lo'])).toBe('dds:77:eno1,lo')
  expect(startPicks(START.interfaces)).toEqual(['eno1', 'lo'])
})

test('W403 the scan sentence and the unread and server lines', () => {
  const scan = loadScan()
  expect(scanSentence(scan)).toBe('Listened 10 s on 233 domains and 3 interfaces; probed local domains 0, 74 on lo')
  expect(scanSentence({ ...scan, skipped: ['wg0'], probed: [] })).toBe('Listened 10 s on 233 domains and 3 interfaces; skipped wg0')
  expect(unreadLines(scan)).toEqual(['unread: dds:74 is held by listener[1007], talker[1008]; the lo probe read nothing'])
  expect(serverLines(scan)).toEqual([
    'discovery server: fast-discovery-[1009] on udp 7411, 11811; roslurk cannot read its clients',
    'discovery server: 127.0.0.1:11811 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients',
  ])
})

test('W407 the header picker offers the scan rows first, then the page address, and filters by the typed text', () => {
  const rows = systemRows(loadScan(), 'dds:5')
  const four = ['dds:5 · this shell', 'dds:0:eno1 · 1 process', 'dds:0:lo · 3 processes', 'dds:71:eno1 · 2 processes']
  const labels = (current: string, draft: string, from = rows) => pickerOptions(from, current, draft).map((o) => o.label)
  expect(labels('dds:71:eno1', '')).toEqual(four)
  expect(pickerOptions(rows, 'dds:71:eno1', '').map((o) => o.address)).toEqual(
    ['dds:5', 'dds:0:eno1', 'dds:0:lo', 'dds:71:eno1'])
  expect(labels('fake', '')).toEqual([...four, 'fake'])
  expect(labels('dds:71:eno1', 'dds:0')).toEqual(['dds:0:eno1 · 1 process', 'dds:0:lo · 3 processes'])
  expect(labels('dds:71:eno1', '  ')).toEqual(four)
  expect(labels('dds:0:lo', '', systemRows(loadScan(), 'dds:0:lo'))).toEqual(
    ['dds:0:eno1 · 1 process', 'dds:0:lo · this shell, 3 processes', 'dds:71:eno1 · 2 processes'])
})

test('W1044 the next address is the busiest row not tried yet, and none without a row that has a process', () => {
  const rows = systemRows(loadScan(), 'dds:5')
  const tried = new Set<string>()
  for (const address of ['dds:0:lo', 'dds:71:eno1', 'dds:0:eno1']) {
    expect(nextAddress(rows, tried)).toBe(address)
    tried.add(address)
  }
  expect(nextAddress(rows, tried)).toBeNull()
  expect(nextAddress(systemRows(null, 'dds:5'), new Set())).toBeNull()
})

test('W1123 a Zenoh tranche is a row found by router, tagged by a shell of its address; the form stays DDS', () => {
  const zenoh = loadScan('scan_zenoh.json')
  const row = {
    address: 'zenoh:80:127.0.0.1:17447', processes: '3', hosts: '1', vendors: 'Zenoh 3', foundBy: 'router',
    labels: ['talker[1201] on fake-host', 'bbbbbbbb on fake-host', 'cccccccc on fake-host'],
  }
  const tagged = systemRows(zenoh, 'zenoh:80:127.0.0.1:17447')
  expect(tagged.map((r) => [r.address, r.shell])).toEqual([['dds:5:eth0', false], ['zenoh:80:127.0.0.1:17447', true]])
  expect(tagged[1]).toEqual({ ...row, shell: true })
  const defaultRouter = systemRows(zenoh, 'zenoh:80')
  expect(defaultRouter.map((r) => [r.address, r.shell])).toEqual([
    ['zenoh:80', true], ['dds:5:eth0', false], ['zenoh:80:127.0.0.1:17447', false],
  ])
  expect(systemRows(zenoh, 'dds:5').map((r) => [r.address, r.shell])).toEqual([
    ['dds:5', true], ['dds:5:eth0', false], ['zenoh:80:127.0.0.1:17447', false],
  ])
  expect(formAddress(80, [])).toBe('dds:80')
})

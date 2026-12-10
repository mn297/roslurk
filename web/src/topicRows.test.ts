import { expect, test } from 'vitest'
import type { Settings } from './settings'
import { STATS, build, topicIds } from './testFixtures'
import { cellTerm, filterRows, parseFilter, stepRow, tableRows, type RowFacts } from './topicRows'

test('W221 tableRows orders the topic list by name, type, state, most writers or most readers', () => {
  const view = build()
  const before = topicIds(view)
  const names = (sort: Settings['tableSort']) => tableRows(view, sort).map((t) => t.name)
  expect(names('name')).toEqual(view.topics.map((t) => t.name))
  expect(names('type')).toEqual(['/cmd', '/move', '/parameter_events', '/joint_states', '/ctrl/manager/activity', ...STATS, '/lowstate'])
  expect(names('state')).toEqual(['/joint_states', '/lowstate', '/move', '/parameter_events', '/cmd', '/ctrl/manager/activity', ...STATS])
  expect(names('writers')).toEqual(['/parameter_events', '/ctrl/manager/activity', ...STATS, '/joint_states', '/lowstate', '/move', '/cmd'])
  expect(names('readers')).toEqual(['/parameter_events', '/joint_states', '/cmd', '/lowstate', '/move', '/ctrl/manager/activity', ...STATS])
  expect(topicIds(view)).toEqual(before) // the table sorts a copy
})

test('W1046 filterRows keeps the rows whose name or type holds the text, ignoring case, in the order given', () => {
  const view = build()
  const byName = tableRows(view, 'name')
  const names = (rows: readonly { name: string }[]) => rows.map((t) => t.name)
  expect(filterRows(byName, '')).toBe(byName)
  expect(names(filterRows(byName, 'STAT'))).toEqual([...STATS, '/joint_states', '/lowstate'])
  expect(names(filterRows(tableRows(view, 'type'), 'stat'))).toEqual(['/joint_states', ...STATS, '/lowstate'])
  expect(names(filterRows(byName, 'string'))).toEqual(['/ctrl/manager/activity', ...STATS]) // their type is std_msgs/msg/String
  expect(names(filterRows(byName, 'msg/twist'))).toEqual(['/cmd'])
  expect(filterRows(byName, 'nothing')).toEqual([])
})

test('W1057 tableRows under reverse gives the natural order backwards, ties included', () => {
  const view = build()
  for (const sort of ['name', 'writers'] as const) {
    expect(tableRows(view, sort, 'reverse')).toEqual(tableRows(view, sort, 'natural').reverse())
  }
  expect(tableRows(view, 'name')).toEqual(tableRows(view, 'name', 'natural')) // natural is the default
})

test('W1058 stepRow names the next, previous, first or last shown row, and the first or last with no selection', () => {
  const rows = tableRows(build(), 'name')
  const ids = rows.map((t) => t.id)
  const last = ids.length - 1
  expect(['ArrowDown', 'ArrowUp', 'Home', 'End'].map((key) => stepRow(rows, null, key))).toEqual([ids[0], ids[last], ids[0], ids[last]])
  expect(['ArrowDown', 'ArrowUp', 'Home', 'End'].map((key) => stepRow(rows, ids[3], key))).toEqual([ids[4], ids[2], ids[0], ids[last]])
  expect(stepRow(rows, ids[0], 'ArrowUp')).toBe(ids[0]) // the first row stays
  expect(stepRow(rows, ids[last], 'ArrowDown')).toBe(ids[last]) // the last row stays
  expect(stepRow(rows, 'node:/viz', 'ArrowDown')).toBe(ids[0]) // a card is no shown row
  expect(stepRow(rows, ids[3], 'ArrowLeft')).toBeNull()
  expect(stepRow(rows, ids[3], 'toString')).toBeNull()
  expect(stepRow([], null, 'ArrowDown')).toBeNull()
})

test('W1060 parseFilter reads each term form and names the first bad term with its reason', () => {
  expect(parseFilter('-type:Log  rate<1.5 "a b"')).toEqual({
    terms: [
      { not: true, field: 'type', op: ':', text: 'log', number: null },
      { not: false, field: 'rate', op: '<', text: '1.5', number: 1.5 },
      { not: false, field: null, op: ':', text: 'a b', number: null },
    ],
    bad: null,
  })
  expect(parseFilter('   ')).toEqual({ terms: [], bad: null })
  expect(parseFilter('State:LOOSE qos:be').terms.map((t) => [t.field, t.text])).toEqual([['state', 'loose'], ['qos', 'be']])
  const why = (text: string) => parseFilter(text).bad
  expect(why('foo:1')).toEqual({ term: 'foo:1', why: 'unknown field' })
  expect(why('rate<fast')).toEqual({ term: 'rate<fast', why: 'not a number' })
  expect(why('readers>x')?.why).toBe('not a number')
  expect(why('rate:fast')?.why).toBe('not a number')
  expect(why('-')).toEqual({ term: '-', why: 'nothing to negate' })
  expect(why('type:')?.why).toBe('no value')
  expect(why('type:""')?.why).toBe('no value')
  expect(why('state:lost')?.why).toBe('state takes linked, bus or loose')
  expect(why('qos:reliable')?.why).toBe('qos takes ACT, BE, SRV or TL')
  expect(why('doctor:bad')?.why).toBe('doctor takes error, warning or info')
  expect(why('type>3')?.why).toBe('type takes : only')
  expect(why('type:"Image')?.why).toBe('no closing quote')
  expect(parseFilter('scan foo:1 - type:x').bad).toEqual({ term: 'foo:1', why: 'unknown field' }) // the first bad term
  expect(parseFilter('scan foo:1 - type:x').terms.map((t) => t.text)).toEqual(['scan', 'x']) // the good terms stay
})

test('W1060 filterRows keeps the rows that match every good term, by field, count, list, rate and doctor', () => {
  const rows = tableRows(build(), 'name')
  const facts: RowFacts = {
    rate: (entry) => ({ '/joint_states': 50, '/lowstate': 0 } as Record<string, number>)[entry.name] ?? null,
    doctor: (entry) => (entry.name === '/cmd' ? ['error', 'info'] : entry.name === '/lowstate' ? ['info'] : []),
  }
  const names = (text: string) => filterRows(rows, text, facts).map((t) => t.name)
  const STRINGS = ['/ctrl/manager/activity', ...STATS]
  expect(names('type:String')).toEqual(STRINGS)
  expect(names('-type:String')).toEqual(['/cmd', '/joint_states', '/lowstate', '/move', '/parameter_events'])
  expect(names('msg')).toEqual(rows.map((t) => t.name)) // a bare word reads the types too
  expect(names('topic:msg')).toEqual([])
  expect(names('node:viz')).toEqual(['/joint_states', '/lowstate', '/move', '/parameter_events'])
  expect(names('writers:viz')).toEqual(['/move', '/parameter_events'])
  expect(names('readers:VIZ')).toEqual(['/joint_states', '/lowstate', '/parameter_events'])
  expect(names('readers:"ctrl/manager, viz"')).toEqual(['/joint_states', '/parameter_events']) // its readers end with that text
  expect(names('writers:0')).toEqual(['/cmd'])
  expect(names('readers>1')).toEqual(['/joint_states', '/parameter_events'])
  expect(names('readers<1')).toEqual(STRINGS)
  expect(names('state:linked')).toEqual(['/joint_states', '/lowstate', '/move'])
  expect(names('qos:be')).toEqual(['/joint_states'])
  expect(names('qos:ACT')).toEqual(['/move'])
  expect(names('rate<1')).toEqual(['/lowstate'])
  expect(names('rate>10')).toEqual(['/joint_states'])
  expect(names('rate:0')).toEqual(['/lowstate'])
  expect(names('-rate<1')).toEqual(rows.map((t) => t.name).filter((name) => name !== '/lowstate')) // no rate is not under 1
  expect(names('doctor:error')).toEqual(['/cmd'])
  expect(names('doctor:INFO')).toEqual(['/cmd', '/lowstate'])
  expect(names('type:String -topic:activity writers:1')).toEqual(STATS)
  expect(names('type:String foo:1 rate<')).toEqual(STRINGS) // the bad terms filter nothing
  expect(filterRows(rows, 'foo:1')).toBe(rows)
  expect(filterRows(rows, 'rate<1')).toEqual([]) // with no facts no row has a rate
})

test('W1063 cellTerm writes the term of each cell, and the row matches it and not its negation', () => {
  const rows = tableRows(build(), 'name')
  const entry = (name: string) => rows.find((t) => t.name === name)!
  expect(cellTerm('state', entry('/cmd'))).toBe('state:loose')
  expect(cellTerm('topic', entry('/cmd'))).toBe('topic:/cmd')
  expect(cellTerm('type', entry('/joint_states'))).toBe('type:sensor_msgs/msg/JointState')
  expect(cellTerm('writers', entry('/cmd'))).toBe('writers:0')
  expect(cellTerm('readers', entry('/joint_states'))).toBe('readers:"ctrl/manager, viz"')
  expect(cellTerm('qos', entry('/joint_states'))).toBe('qos:BE')
  expect(cellTerm('qos', { ...entry('/joint_states'), tags: ['BE', 'TL'] }, 'TL')).toBe('qos:TL') // the tag under the pointer
  expect(cellTerm('qos', entry('/cmd'))).toBeNull()
  expect(cellTerm('rate', entry('/cmd'))).toBeNull()
  expect(cellTerm('writers', { ...entry('/cmd'), writers: ['my proc'] })).toBe('writers:"my proc"')
  expect(cellTerm('topic', { ...entry('/cmd'), name: '/a"b' })).toBeNull()
  const columns = ['state', 'topic', 'type', 'writers', 'readers', 'qos'] as const
  for (const row of rows) {
    for (const column of columns) {
      const term = cellTerm(column, row)
      if (term === null) continue
      expect(filterRows(rows, term), term).toContain(row)
      expect(filterRows(rows, `-${term}`), term).not.toContain(row)
    }
  }
})

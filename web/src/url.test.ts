import { expect, test } from 'vitest'
import { doctorFilters } from './doctor'
import { DEFAULTS, parseSettings, type Settings } from './settings'
import { entryAt } from './timeline'
import { readPage, withAddress, withIgnore, withPanel, withSettings, writePage } from './url'
import type { HistoryEntry } from './wire'

test('W405 links keep the look settings, and a settings change keeps on and systems', () => {
  expect(withAddress('?layout=tiles&table=true&systems=1', 'dds:0:lo')).toBe('?layout=tiles&table=true&systems=1&on=dds%3A0%3Alo')
  expect(withAddress('?on=dds:0:lo&layout=tiles', null)).toBe('?layout=tiles')
  expect(withPanel('?on=dds:0:lo&layout=tiles', true)).toBe('?on=dds%3A0%3Alo&layout=tiles&systems=1')
  expect(withPanel('?systems=1&layout=tiles', false)).toBe('?layout=tiles&systems=0')
  expect(withPanel('?on=dds:0:lo', false)).toBe('?on=dds%3A0%3Alo&systems=0')
  // No key leaves the choice to the server: the panel shows on one that scans.
  expect([readPage('?systems=1').systems, readPage('?systems=0').systems, readPage('?on=dds:0:lo').systems]).toEqual([true, false, null])
  const query = '?on=dds:77:lo&layout=tiles'
  const settings = { ...parseSettings(query), table: false }
  const rewritten = new URLSearchParams(withSettings(query, settings))
  expect(rewritten.get('on')).toBe('dds:77:lo')
  expect([rewritten.get('layout'), rewritten.get('table')]).toEqual(['tiles', 'false'])
  expect(new URLSearchParams(withSettings('?systems=1', parseSettings(''))).get('systems')).toBe('1')
})

test('W507 check, skip and ignore stay in the URL as they are when the page writes its settings', () => {
  const query = '?check=dead-end&skip=unclaimed,silent&ignore=/diagnostics,/joint_states&ignore=lidar&layout=tiles'
  const settings: Settings = { ...parseSettings(query), doctorMin: 'warning' }
  expect(parseSettings(query)).toEqual({ ...DEFAULTS, layout: 'tiles' }) // the three are not settings
  const rewritten = new URLSearchParams(withSettings(query, settings))
  expect(rewritten.get('check')).toBe('dead-end')
  expect(rewritten.get('skip')).toBe('unclaimed,silent')
  expect(rewritten.getAll('ignore')).toEqual(['/diagnostics,/joint_states', 'lidar'])
  expect([rewritten.get('layout'), rewritten.get('doctorMin')]).toEqual(['tiles', 'warning'])
  const back = new URLSearchParams(withSettings(withSettings(query, settings), DEFAULTS))
  expect([...back.keys()]).toEqual(['check', 'skip', 'ignore', 'ignore'])
})

test('W506 withIgnore adds a subject to the ignore list of a query once and keeps every other key', () => {
  const query = '?layout=tiles&ignore=/a'
  const added = withIgnore(query, '/b')
  expect(decodeURIComponent(added)).toBe('?layout=tiles&ignore=/a,/b')
  expect(new URLSearchParams(added).get('ignore')).toBe('/a,/b')
  expect(withIgnore(query, '/a')).toBe(query)
  expect(decodeURIComponent(withIgnore('?ignore=/a&ignore=/b', '/c'))).toBe('?ignore=/a,/b,/c')
  expect(decodeURIComponent(withIgnore('', '/joint_state'))).toBe('?ignore=/joint_state')
  expect(doctorFilters(withIgnore(query, '/b')).ignore).toEqual(['/a', '/b'])
})

test('W605 a settings change rewrites the keys of the settings table only and keeps every other key as it is', () => {
  const query = '?on=dds:77:lo&t=12.5&layout=tiles&plot=/odom.x&plot=/odom.y&systems=1&check=nosuch&density=bogus'
  const settings: Settings = { ...parseSettings(query), table: false, layout: 'flow' }
  const written = writePage(query, { settings })
  expect(decodeURIComponent(written)).toBe('?table=false&on=dds:77:lo&t=12.5&plot=/odom.x&plot=/odom.y&systems=1&check=nosuch')
  expect(parseSettings(written)).toEqual(settings)
  // A kept `expand`, the old form of `view`, gets `view` beside it, so the page reads the view it shows.
  const expand = writePage('?expand=none&x=1', { settings: { ...DEFAULTS } })
  expect(decodeURIComponent(expand)).toBe('?view=full&expand=none&x=1')
  expect(parseSettings(expand)).toEqual(DEFAULTS)
  expect(decodeURIComponent(writePage('?expand=all', { settings: { ...DEFAULTS, view: 'condensed' } }))).toBe('?view=condensed&expand=all')
})

test('W818 `at` names the newest entry not after it, stays through a settings change, and goes with no such entry', () => {
  const query = '?at=1795960923&layout=tiles'
  const page = readPage(query)
  expect([page.at, page.settings.layout]).toEqual([1795960923, 'tiles'])
  expect(readPage('?at=soon').at).toBeNull()
  const at = (seq: number, time: number): HistoryEntry => ({ seq, time, counts: { added: 0, removed: 0, changed: 0 }, participants: [], changes: [] })
  const entries = [at(1, 1795960921), at(2, 1795960925)]
  expect(entryAt(entries, page.at!)?.seq).toBe(1)
  expect(entryAt([...entries, at(3, 1795960925)], 1795960925)?.seq).toBe(3) // one time for two entries: the newer
  const changed = writePage(query, { settings: { ...page.settings, table: false } })
  expect(readPage(changed).at).toBe(1795960923)
  expect(entryAt(entries, 1795960920)).toBeNull()
  expect(writePage(changed, { at: null })).toBe('?layout=tiles&table=false')
  expect(readPage(writePage('?layout=tiles', { at: 1795960921.5 })).at).toBe(1795960921.5)
})

test('W1062 tableFilter holds the table filter text, goes for an empty text, and stays through other writes', () => {
  expect(readPage('?on=dds%3A71').filter).toBe('')
  const query = writePage('?on=dds%3A71&layout=tiles', { filter: 'type:Image rate<1' })
  expect(query).toBe('?on=dds%3A71&layout=tiles&tableFilter=type%3AImage+rate%3C1')
  expect(readPage(query).filter).toBe('type:Image rate<1')
  const switched = writePage(query, { on: 'dds:72', at: null, settings: { ...DEFAULTS, tableSort: 'type' } })
  expect(readPage(switched).filter).toBe('type:Image rate<1') // an address switch keeps it
  expect(writePage(query, { filter: '' })).toBe('?on=dds%3A71&layout=tiles')
})

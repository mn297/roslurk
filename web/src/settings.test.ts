import { expect, test } from 'vitest'
import { CHOICES, DEFAULTS, GROUPS, parseSettings, settingsQuery, type Settings } from './settings'

test('W201 the defaults are the first value of each of the 57 fields', () => {
  expect(DEFAULTS).toEqual({
    view: 'full', frameBy: 'process', colourBy: 'process', linked: 'rows', lineName: 'each', lineShape: 'ortho',
    layout: 'flow', loose: 'all', quiet: 'card', clip: 34, density: 'normal', focus: 'highlight', actions: true, infra: false,
    legend: true, showProcess: true, showCounts: true, showType: true, showQos: true, showRate: true, relNames: true,
    shortIds: false, listNodes: true, hover: true, selectColour: true, search: true, table: false,
    tableState: true, tableType: true, tableWriters: true, tableReaders: true, tableQos: true, tableRate: true, tableSort: 'name',
    minimap: true, minimapCorner: 'bottom-right', minimapSize: 'medium',
    panel: true, panelWidth: 'medium', panelProcess: true, panelQos: true, panelServices: true, panelRate: true,
    panelMessage: true, panelType: true, msgView: 'tree', arrayCap: 20, panelLit: true,
    doctorMarks: true, doctorList: true, doctorBar: true, doctorMin: 'info',
    timeline: true, timelineSide: 'bottom', pastTint: true, pastNext: true, staleMarks: true,
  })
  expect(Object.keys(DEFAULTS)).toEqual(Object.keys(CHOICES))
})

test('W201 parseSettings takes the known fields with valid values and ignores the rest', () => {
  expect(parseSettings('')).toEqual(DEFAULTS)
  expect(parseSettings('view=condensed&loose=cap3&bogus=1&clip=99')).toEqual({ ...DEFAULTS, view: 'condensed', loose: 'cap3' })
  expect(parseSettings('?clip=48&infra=true&actions=no').clip).toBe(48)
  expect(parseSettings('?clip=48&infra=true&actions=no')).toMatchObject({ infra: true, actions: true })
})

test('W201 expand names the view only when the query holds no valid view', () => {
  expect(parseSettings('expand=none').view).toBe('condensed')
  expect(parseSettings('expand=all').view).toBe('full')
  expect(parseSettings('view=full&expand=none').view).toBe('full')
  expect(parseSettings('view=bogus&expand=none').view).toBe('condensed')
})

test('W201 settingsQuery writes only the changed fields, in field order, and survives the round trip', () => {
  expect(settingsQuery(DEFAULTS)).toBe('')
  const changed: Settings = { ...DEFAULTS, minimap: false, frameBy: 'namespace', clip: 0, infra: true, lineShape: 'curved' }
  expect(settingsQuery(changed)).toBe('frameBy=namespace&lineShape=curved&clip=0&infra=true&minimap=false')
  expect(parseSettings(settingsQuery(changed))).toEqual(changed)
})

test('W219 the table and mini-map fields take their valid values, ignore the rest and survive the round trip', () => {
  expect(parseSettings('')).toMatchObject({
    tableState: true, tableType: true, tableWriters: true, tableReaders: true, tableQos: true, tableSort: 'name',
    minimapCorner: 'bottom-right', minimapSize: 'medium',
  })
  expect(parseSettings('tableSort=writers&tableQos=false&minimapCorner=top-left&minimapSize=large')).toEqual({
    ...DEFAULTS, tableSort: 'writers', tableQos: false, minimapCorner: 'top-left', minimapSize: 'large',
  })
  expect(parseSettings('minimapCorner=middle&tableSort=size')).toEqual(DEFAULTS)
  const changed: Settings = {
    ...DEFAULTS, table: true, tableState: false, tableType: false, tableWriters: false, tableReaders: false,
    tableQos: false, tableSort: 'readers', minimap: false, minimapCorner: 'bottom-left', minimapSize: 'small',
  }
  expect(settingsQuery(changed)).toBe(
    'table=true&tableState=false&tableType=false&tableWriters=false&tableReaders=false&tableQos=false' +
      '&tableSort=readers&minimap=false&minimapCorner=bottom-left&minimapSize=small',
  )
  expect(parseSettings(settingsQuery(changed))).toEqual(changed)
})

test('W225 layout takes flow or tiles, ignores other values and is written after lineShape', () => {
  expect(parseSettings('').layout).toBe('flow')
  expect(parseSettings('layout=tiles')).toEqual({ ...DEFAULTS, layout: 'tiles' })
  expect(parseSettings('layout=grid')).toEqual(DEFAULTS)
  const changed: Settings = { ...DEFAULTS, layout: 'tiles', lineShape: 'curved', loose: 'hide' }
  expect(settingsQuery(changed)).toBe('lineShape=curved&layout=tiles&loose=hide')
  expect(parseSettings(settingsQuery(changed))).toEqual(changed)
})

test('W311 the panel fields take their valid values, ignore the rest and survive the round trip', () => {
  expect(parseSettings('')).toMatchObject({
    panel: true, panelWidth: 'medium', panelProcess: true, panelQos: true, panelServices: true, panelRate: true,
    panelMessage: true, panelType: true, msgView: 'tree', arrayCap: 20, panelLit: true,
  })
  expect(parseSettings('panel=false&panelWidth=wide&msgView=json&arrayCap=0')).toEqual({
    ...DEFAULTS, panel: false, panelWidth: 'wide', msgView: 'json', arrayCap: 0,
  })
  expect(parseSettings('arrayCap=5&panelWidth=huge')).toEqual(DEFAULTS)
  const keys = Object.keys(DEFAULTS)
  expect(keys.slice(keys.indexOf('minimapSize') + 1, keys.indexOf('panelLit') + 1)).toEqual([
    'panel', 'panelWidth', 'panelProcess', 'panelQos', 'panelServices', 'panelRate', 'panelMessage', 'panelType', 'msgView',
    'arrayCap', 'panelLit',
  ])
  const changed: Settings = {
    ...DEFAULTS, panel: false, panelWidth: 'narrow', panelProcess: false, panelQos: false, panelServices: false,
    panelRate: false, panelMessage: false, panelType: false, msgView: 'json', arrayCap: 100, panelLit: false,
  }
  expect(settingsQuery(changed)).toBe(
    'panel=false&panelWidth=narrow&panelProcess=false&panelQos=false&panelServices=false&panelRate=false' +
      '&panelMessage=false&panelType=false&msgView=json&arrayCap=100&panelLit=false',
  )
  expect(parseSettings(settingsQuery(changed))).toEqual(changed)
})

test('W311 showRate and tableRate sit beside showQos and tableQos and survive the round trip', () => {
  const keys = Object.keys(DEFAULTS)
  expect(keys[keys.indexOf('showQos') + 1]).toBe('showRate')
  expect(keys[keys.indexOf('tableQos') + 1]).toBe('tableRate')
  const changed = parseSettings('showRate=false&tableRate=false')
  expect(changed).toEqual({ ...DEFAULTS, showRate: false, tableRate: false })
  expect(settingsQuery(changed)).toBe('showRate=false&tableRate=false')
  expect(parseSettings('showRate=no&tableRate=1')).toEqual(DEFAULTS)
})

test('W315 selectColour is on by default, sits after hover and survives the round trip', () => {
  const keys = Object.keys(DEFAULTS)
  expect(keys[keys.indexOf('hover') + 1]).toBe('selectColour')
  expect(parseSettings('').selectColour).toBe(true)
  expect(parseSettings('selectColour=false')).toEqual({ ...DEFAULTS, selectColour: false })
  expect(parseSettings('selectColour=no')).toEqual(DEFAULTS)
  expect(settingsQuery({ ...DEFAULTS, selectColour: false })).toBe('selectColour=false')
})

test('W507 the four doctor fields come last before the timeline group, take their valid values, ignore the rest and survive the round trip', () => {
  const keys = Object.keys(DEFAULTS)
  expect(keys.slice(-9, -5)).toEqual(['doctorMarks', 'doctorList', 'doctorBar', 'doctorMin'])
  expect(parseSettings('')).toMatchObject({ doctorMarks: true, doctorList: true, doctorBar: true, doctorMin: 'info' })
  expect(parseSettings('doctorMarks=false&doctorList=false&doctorBar=false&doctorMin=error')).toEqual({
    ...DEFAULTS, doctorMarks: false, doctorList: false, doctorBar: false, doctorMin: 'error',
  })
  expect(parseSettings('doctorMin=warning').doctorMin).toBe('warning')
  expect(parseSettings('doctorMarks=no&doctorList=0&doctorBar=off&doctorMin=fatal')).toEqual(DEFAULTS)
  const changed: Settings = { ...DEFAULTS, doctorList: false, doctorMin: 'warning' }
  expect(settingsQuery(changed)).toBe('doctorList=false&doctorMin=warning')
  expect(parseSettings(settingsQuery(changed))).toEqual(changed)
})

test('W601 every field of the settings table is in exactly one group of the settings panel', () => {
  const grouped = GROUPS.flatMap(([, fields]) => fields)
  expect([...grouped].sort()).toEqual(Object.keys(CHOICES).sort())
})

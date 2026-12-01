import { expect, test } from 'vitest'
import { legendEntries } from './legend'
import type { Settings } from './settings'
import { build, condensed, settingsWith } from './testFixtures'

test('W213 the legend lists every mark the view draws and no other', () => {
  const marks = (patch: Partial<Settings> = {}) => legendEntries(build(patch), settingsWith(patch)).map((e) => e.mark)
  const base = ['colour', 'colour', 'colour', 'linked', 'loose', 'BE', 'TL', 'ACT', 'Hz', 'solid', 'dashed', 'relative', 'frame']
  expect(marks()).toEqual(base)
  expect(marks({ showRate: false })).toEqual(base.filter((m) => m !== 'Hz'))
  expect(legendEntries(build(), settingsWith()).filter((e) => e.mark === 'frame')[0].text).toBe('one OS process with its PID')
  expect(marks({ infra: true })).toEqual([...base.slice(0, 5), 'bus', ...base.slice(5)])
  expect(marks({ showQos: false })).toEqual(base.filter((m) => !['BE', 'TL', 'ACT'].includes(m)))
  expect(marks({ quiet: 'merge', actions: false, relNames: false, colourBy: 'none' })).toEqual(
    ['linked', 'loose', 'BE', 'TL', 'Hz', 'solid', 'frame', 'quiet'],
  )
  const folded = condensed()
  expect(legendEntries(folded, settingsWith({ view: 'condensed' })).map((e) => e.mark)).toEqual(
    ['colour', 'colour', 'colour', 'BE', 'ACT', 'solid', 'dashed', 'box'],
  )
})

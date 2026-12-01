import { describe, expect, test } from 'vitest'
import { interfaceNames, leaks, pruneScan, redact, rulesOf, scanText, unredactAddress, type Facts } from './redact'

// An invented machine: none of these values names the machine that runs the test.
const FACTS: Facts = {
  hosts: ['tiger-lab.example.org', 'tiger-lab'],
  user: 'mabel',
  paths: [['/home/mabel/ws/roslurk/.pixi/envs/demo', '/opt/ros/jazzy'], ['/home/mabel/ws/roslurk', '/opt/roslurk'], ['/home/mabel', '/home/ros']],
  interfaces: [
    { name: 'br-1f00c2', kind: 'virtual' }, { name: 'enp5s0', kind: 'wired' }, { name: 'tailscale0', kind: 'virtual' },
    { name: 'wlp3s0', kind: 'wireless' },
  ],
  addresses: ['10.20.30.40', 'fe80::1c2d:3e4f:5a6b:7c8d', 'a4:b5:c6:d7:e8:f9'],
  ids: ['0123456789abcdef0123456789abcdef'],
}
const RULES = rulesOf(FACTS)
const MOCK = new Set([41, 42, 43, 44, 45])

describe('W990 the promo filter', () => {
  test('W990 a snapshot loses the host name, the home path, the user name and the machine id', () => {
    const snapshot = JSON.stringify({
      type: 'snapshot',
      participants: [{ id: 'a', host: 'tiger-lab', pid: 7, process_name: 'python' }, { id: 'b', host: '0123456789abcdef0123456789abcdef', pid: 8 }],
      local: {
        host: 'Tiger-Lab.example.org',
        programs: [{ participant: 'a', exe: '/home/mabel/ws/roslurk/.pixi/envs/demo/bin/python3.12',
          argv: ['python', '/home/mabel/ws/roslurk/tools/demo_systems.py', '/home/mabel/notes', 'run-as-mabel', 'mabel'] }],
      },
    })
    const out = redact(snapshot, RULES)
    expect(leaks(out, FACTS)).toEqual(['user name']) // `run-as-mabel` is one word: `redact` keeps it and `leaks` names it
    expect(leaks(snapshot, FACTS)).toEqual(['host name', 'user name', 'path', 'machine id'])
    const read = JSON.parse(out)
    expect(read.participants.map((p: { host: string }) => p.host)).toEqual(['robot-pc', '0'.repeat(32)])
    expect(read.local.host).toBe('robot-pc')
    expect(read.local.programs[0].exe).toBe('/opt/ros/jazzy/bin/python3.12')
    expect(read.local.programs[0].argv).toEqual(['python', '/opt/roslurk/tools/demo_systems.py', '/home/ros/notes', 'run-as-mabel', 'ros'])
    expect(read.participants[0].pid).toBe(7)
  })

  test('W990 each interface gets an invented name of its kind, and an address one of a documentation block', () => {
    expect([...interfaceNames(FACTS.interfaces)]).toEqual([['br-1f00c2', 'br0'], ['enp5s0', 'eth0'], ['tailscale0', 'br1'], ['wlp3s0', 'wlan0']])
    const env = 'export CYCLONEDDS_URI=\'<NetworkInterface name="enp5s0"/><NetworkInterface address="10.20.30.40"/>\' # wlp3s0, fe80::1c2d:3e4f:5a6b:7c8d, a4:b5:c6:d7:e8:f9'
    const out = redact(env, RULES)
    expect(out).toBe('export CYCLONEDDS_URI=\'<NetworkInterface name="eth0"/><NetworkInterface address="192.0.2.1"/>\' # wlan0, 2001:db8::2, 02:00:00:00:00:03')
    expect(leaks(out, FACTS)).toEqual([])
    // A real interface that already has a pool name keeps no pool name, so no shown name is a real one.
    expect([...interfaceNames([{ name: 'eth0', kind: 'wired' }, { name: 'eth1', kind: 'virtual' }])]).toEqual([['eth0', 'eth2'], ['eth1', 'br0']])
    expect(redact('dds:41:enp5s0,wlp3s0 xenp5s0 enp5s0x enp5s0-1', RULES)).toBe('dds:41:eth0,wlan0 xenp5s0 enp5s0x enp5s0-1')
  })

  test('W990 a request of the page gets the real interface names back, and nothing else', () => {
    expect(unredactAddress('/ws?on=dds:41:eth0,wlan0', FACTS)).toBe('/ws?on=dds:41:enp5s0,wlp3s0')
    expect(unredactAddress('/ws?on=dds:44:lo&host=robot-pc', FACTS)).toBe('/ws?on=dds:44:lo&host=robot-pc')
  })

  test('W990 a scan message keeps the tranches, unread domains and servers of the mock domains only', () => {
    const scan = {
      type: 'scan', schema: 2, seconds: 10, interfaces: ['enp5s0', 'lo', 'wlp3s0'], skipped: [], probed: [0, 42, 44, 45],
      quick: { domain: 41, interfaces: ['enp5s0', 'lo'] }, done: false,
      tranches: [
        { address: 'dds:0:enp5s0', domain: 0, interfaces: ['enp5s0'], found_by: ['multicast'], participants: [{ host: 'someone-elses-robot' }] },
        { address: 'dds:41:enp5s0', domain: 41, interfaces: ['enp5s0'], found_by: ['multicast', 'probe'], participants: [{ host: 'tiger-lab' }] },
        { address: 'dds:42:lo', domain: 42, interfaces: ['lo'], found_by: ['probe'], participants: [{ host: 'tiger-lab' }] },
      ],
      unread: [{ domain: 45, processes: [{ pid: 5, process_name: 'python3.12' }] }, { domain: 7, processes: [{ pid: 6, process_name: 'other' }] }],
      servers: [
        { found_by: 'socket table', address: null, pid: 9, process_name: 'fast-discovery-', ports: [11845, 45678] },
        { found_by: 'socket table', address: null, pid: 10, process_name: 'fast-discovery-', ports: [11811] },
        { found_by: 'environment', address: '10.9.8.7:11811', pid: null, process_name: null, ports: [] },
      ],
      not_checked: ['Zenoh'],
    }
    const pruned = JSON.parse(redact(JSON.stringify(pruneScan(scan, MOCK, 11845)), RULES))
    expect(pruned.tranches.map((t: { address: string }) => t.address)).toEqual(['dds:41:eth0', 'dds:42:lo'])
    expect(pruned.unread.map((u: { domain: number }) => u.domain)).toEqual([45])
    expect(pruned.servers.map((s: { pid: number }) => s.pid)).toEqual([9])
    expect(pruned.probed).toEqual([42, 44, 45])
    expect(pruned.interfaces).toEqual(['eth0', 'lo', 'wlan0']) // the count stays; the names are invented
    expect(pruned.not_checked).toEqual(['Zenoh'])
    expect(pruned.quick).toEqual({ domain: 41, interfaces: ['eth0', 'lo'] })
    expect(pruned.done).toBe(false)
    expect((pruneScan({ ...scan, quick: { domain: 0, interfaces: ['enp5s0'] } }, MOCK, 11845) as { quick: unknown }).quick).toBeNull()
    expect(JSON.stringify(pruned)).not.toContain('someone-elses-robot')
    expect(pruneScan({ type: 'snapshot', tranches: 1 }, MOCK, 11845)).toEqual({ type: 'snapshot', tranches: 1 })
  })

  test('W990 the text of a scan keeps the mock rows, lined up for their shown addresses', () => {
    const text = [
      'roslurk: listening 10 s on 233 domains and 15 interfaces; probing dds:41 on enp5s0, lo; probing local domains 0, 42, 44, 45 on lo',
      'roslurk: heard dds:0 on enp5s0 after 0.2 s',
      'roslurk: heard dds:41 on enp5s0 after 2.4 s',
      'TRANCHE                  PROCESSES  HOSTS  VENDORS                    FOUND BY',
      'dds:0:enp5s0,tailscale0         12      3  Cyclone DDS 12             multicast',
      '  bridge[77] on someone-elses-robot  Cyclone DDS',
      'dds:41:enp5s0                    2      1  Cyclone DDS 1, Fast DDS 1  multicast, probe',
      '  pid 1012598 on tiger-lab  Fast DDS',
      '  python3.12[1012600] on tiger-lab  Cyclone DDS',
      'dds:42:lo                        1      1  Cyclone DDS 1              probe',
      '  python3.12[1012676] on tiger-lab  Cyclone DDS',
      'unread: dds:7 is held by other[6]; the lo probe read nothing',
      'unread: dds:45 is held by python3.12[5]; the lo probe read nothing',
      'discovery server: fast-discovery-[9] on udp 11845, 45678; roslurk cannot read its clients',
      'discovery server: fast-discovery-[10] on udp 11811; roslurk cannot read its clients',
      'not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh',
    ].join('\n')
    expect(scanText(text, MOCK, 11845, RULES).split('\n')).toEqual([
      'roslurk: listening 10 s on 233 domains and 15 interfaces; probing dds:41 on eth0, lo; probing local domains 42, 44, 45 on lo',
      'roslurk: heard dds:41 on eth0 after 2.4 s',
      'TRANCHE      PROCESSES  HOSTS  VENDORS                    FOUND BY',
      'dds:41:eth0          2      1  Cyclone DDS 1, Fast DDS 1  multicast, probe',
      '  pid 1012598 on robot-pc  Fast DDS',
      '  python3.12[1012600] on robot-pc  Cyclone DDS',
      'dds:42:lo            1      1  Cyclone DDS 1              probe',
      '  python3.12[1012676] on robot-pc  Cyclone DDS',
      'unread: dds:45 is held by python3.12[5]; the lo probe read nothing',
      'discovery server: fast-discovery-[9] on udp 11845, 45678; roslurk cannot read its clients',
      'not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh',
    ])
    const real = 'roslurk: listening 10 s on 233 domains and 15 interfaces; probing dds:0 on enp5s0, lo; probing local domains 0 on lo'
    expect(scanText(real, MOCK, 11845, RULES)).toBe('roslurk: listening 10 s on 233 domains and 15 interfaces')
  })
})

/**
 * List the fake-source servers once: `playwright.config.ts` starts each from the repository root, and the specs
 * open their URLs.
 */

/**
 * One `roslurk serve --source fake:tests/fixtures/<scenario>` process, or `serve --from tests/fixtures/<from>` for a
 * recording, and what its command line adds. `program` runs in place of `roslurk`, as `pixi run PROGRAM serve ...`.
 */
export type Server = { port: number; scenario?: string; from?: string; options?: string; env?: string; program?: string }

export const SERVERS = {
  small: { port: 8799, scenario: 'scenario_small.json' },
  big: { port: 8798, scenario: 'scenario_300.json' },
  inspect: { port: 8797, scenario: 'scenario_inspect.json', options: ' --rate-msgs 100' },
  // The systems list's server: a saved scan in place of one, a shell on domain 5 with no Cyclone config, and four
  // invented interfaces in place of this host's, so B406's screenshots name no real machine's interfaces.
  systems: {
    port: 8796, scenario: 'scenario_small.json', options: ' --scan-file tests/fixtures/scan_networks.json',
    env: 'env -u CYCLONEDDS_URI ROS_DOMAIN_ID=5 ', program: 'python -I web/e2e/serve.py',
  },
  // The list that fills: a scan file of three lines plays as a running scan, one line every 2 s, with the shell and
  // the interfaces of `systems`.
  early: {
    port: 8790, scenario: 'scenario_small.json', options: ' --scan-file tests/fixtures/scan_early.ndjson --scan-file-pause 2',
    env: 'env -u CYCLONEDDS_URI ROS_DOMAIN_ID=5 ', program: 'python -I web/e2e/serve.py',
  },
  // A saved scan with a Zenoh row behind the router 127.0.0.1:17447, and the shell of `systems` with no RMW named. A
  // fake-source serve opens every address but a demo with its scenario, so no page here opens a Zenoh session.
  zenoh: {
    port: 8788, scenario: 'scenario_small.json', options: ' --scan-file tests/fixtures/scan_zenoh.json',
    env: 'env -u CYCLONEDDS_URI -u RMW_IMPLEMENTATION ROS_DOMAIN_ID=5 ', program: 'python -I web/e2e/serve.py',
  },
  doctor: { port: 8794, scenario: 'scenario_doctor.json' }, // a type clash, a near name, a silent topic
  timeline: { port: 8793, scenario: 'scenario_timeline.json' }, // six nodes, then /demo/doomed gone at 3 s, no loop
  stale: { port: 8791, scenario: 'scenario_stale.json' }, // the talker's process ends at 2.5 s, still announced
  services: { port: 8789, scenario: 'scenario_services.json' }, // a node that serves two services and an action
  goals: { port: 8787, scenario: 'scenario_goals.json' }, // the same action, its status tap playing nine real arrays at 2 Hz, then holding the last
  tf: { port: 8786, scenario: 'scenario_tf.json' }, // two TF trees, amr in / and cell in /cell, a fault of each tf- check
  replay: { port: 8792, from: 'recording_old.ndjson' }, // four frames 60 s apart in May 2026: the late node comes, goes, comes
} as const satisfies Record<string, Server>

const url = ({ port }: Server) => `http://127.0.0.1:${port}/`

export const SMALL = url(SERVERS.small)
export const BIG = url(SERVERS.big)
export const INSPECT = url(SERVERS.inspect)
export const SYSTEMS = url(SERVERS.systems)
export const EARLY = url(SERVERS.early)
export const ZENOH = url(SERVERS.zenoh)
export const DOCTOR = url(SERVERS.doctor)
export const TIMELINE = url(SERVERS.timeline)
export const STALE = url(SERVERS.stale)
export const SERVICES = url(SERVERS.services)
export const GOALS = url(SERVERS.goals)
export const REPLAY = url(SERVERS.replay)
export const TF = url(SERVERS.tf)

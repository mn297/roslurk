import { defineConfig } from '@playwright/test'
import { SERVERS, type Server } from './e2e/servers'

/** Start one fake-source server per scenario, or one replay per recording, from the repository root. Each serves web/dist. */
const serve = ({ port, scenario, from, options = '', env = '', program = 'roslurk' }: Server) => ({
  command: `${env}pixi run ${program} serve ${from ? `--from tests/fixtures/${from}` : `--source fake:tests/fixtures/${scenario}`} --port ${port}${options}`,
  cwd: '..',
  url: `http://127.0.0.1:${port}/api/snapshot`,
  reuseExistingServer: false,
  gracefulShutdown: { signal: 'SIGINT' as const, timeout: 5000 },
})

export default defineConfig({
  testDir: 'e2e',
  timeout: 60_000,
  workers: 1,
  reporter: 'list',
  use: { channel: 'chrome', viewport: { width: 1600, height: 1000 } },
  webServer: Object.values(SERVERS).map(serve),
})

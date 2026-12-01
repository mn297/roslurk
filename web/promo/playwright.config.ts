import { defineConfig } from '@playwright/test'
import { FRAME } from './stage'

/**
 * Run the promo scenes one at a time in installed Chrome, in a window of the GIF's size.
 *
 * `tools/promo.py` starts the servers and names one scene with `-g`; nothing here starts a server.
 */
export default defineConfig({
  testDir: '.',
  testMatch: 'scenes.spec.ts',
  outputDir: '../../build/promo/playwright', // git ignores build/
  timeout: 240_000,
  workers: 1,
  retries: 0,
  reporter: 'list',
  // One colour scheme for the whole set. Dark: a lit line and a doctor's bar stand out most on it.
  use: {
    channel: 'chrome', viewport: { width: FRAME.width, height: FRAME.page + FRAME.bar }, colorScheme: 'dark',
    // Both are needed: with `deviceScaleFactor` alone the screencast still sends frames of 1200 x 750 px.
    deviceScaleFactor: FRAME.scale, launchOptions: { args: [`--force-device-scale-factor=${FRAME.scale}`] },
  },
})

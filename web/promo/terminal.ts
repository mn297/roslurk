/**
 * A terminal for the command-line scene: run real `roslurk` commands, redact their output, and replay it in a page
 * that looks like a terminal, a typed command first and then its lines.
 *
 * The text is what the command printed, standard error and standard output in the order they came. Only the privacy
 * filter changes it. The page is a plain document the recorder serves itself; it is not part of roslurk.
 */
import type { Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { leaks, redact, scanText } from './redact'
import { COLOURS, FONT, RUN, type Filter } from './stage'

/** The address the terminal page loads from; the recorder answers it, so no request leaves the machine. */
export const TERMINAL_URL = 'http://terminal.promo.invalid/'

const terminalHtml = (colours: (typeof COLOURS)[keyof typeof COLOURS]) => `<!doctype html>
<html><head><meta charset="utf-8"><title>terminal</title><style>
  html, body { margin: 0; width: 100%; height: 100%; background: ${colours.screen}; }
  #screen { box-sizing: border-box; width: 100%; height: 100%; padding: 18px 26px; overflow: hidden;
    font: 400 18px/1.4 ${FONT}, monospace; font-variant-ligatures: none; color: ${colours.text};
    white-space: pre-wrap; overflow-wrap: anywhere; }
  .prompt { color: ${colours.prompt}; font-weight: 500; }
  .command { color: ${colours.command}; font-weight: 500; }
  .note { color: ${colours.note}; }
  #cursor { display: inline-block; width: 0.6em; height: 1.05em; margin-left: 1px; vertical-align: text-bottom; background: ${colours.text}; }
</style></head><body><div id="screen"><span id="cursor"></span></div></body></html>`

/** One command as the terminal shows it, with the lines it printed. */
export type Run = { command: string; lines: string[]; exit: number }

/**
 * Run one `roslurk` command line through the shell and return its redacted output, standard error with standard output.
 *
 * The text of `roslurk scan` also loses the systems of other domains than the mock ones. A real value that the
 * filter left in a line stops the scene.
 */
export function runCommand(command: string, filter: Filter): Run {
  const done = spawnSync('sh', ['-c', `${command} 2>&1`], { encoding: 'utf8', timeout: 60_000 })
  if (done.error) throw done.error
  const raw = done.stdout.replace(/\n+$/, '')
  const text = /^roslurk scan\b/.test(command) ? scanText(raw, RUN.domains, RUN.serverPort, filter.rules) : redact(raw, filter.rules)
  const left = leaks(text, filter.facts)
  if (left.length) throw new Error(`the privacy filter left a real value in the output of ${command}: ${left.join(', ')}`)
  return { command, lines: text.split('\n'), exit: done.status ?? -1 }
}

/** Open the terminal page with an empty screen and a prompt. */
export async function openTerminal(page: Page): Promise<void> {
  await page.route(TERMINAL_URL, (route) => route.fulfill({ contentType: 'text/html', body: terminalHtml(COLOURS[RUN.theme]) }))
  await page.goto(TERMINAL_URL)
  await prompt(page)
}

const append = (page: Page, text: string, kind: string) =>
  page.evaluate(({ text, kind }) => {
    const screen = document.getElementById('screen')!
    const cursor = document.getElementById('cursor')!
    const last = cursor.previousSibling
    if (last instanceof HTMLSpanElement && last.className === kind) last.append(text)
    else {
      const span = document.createElement('span')
      span.className = kind
      span.textContent = text
      screen.insertBefore(span, cursor)
    }
    screen.scrollTop = screen.scrollHeight
  }, { text, kind })

const prompt = (page: Page) => append(page, '$ ', 'prompt')

/** Empty the screen and show a prompt at its top, as Ctrl-L does in a terminal. */
export async function clearScreen(page: Page): Promise<void> {
  await page.evaluate(() => {
    const cursor = document.getElementById('cursor')!
    document.getElementById('screen')!.replaceChildren(cursor)
  })
  await prompt(page)
  await page.waitForTimeout(350)
}

/** Type a command at the prompt, one key at a time. */
export async function typeCommand(page: Page, command: string, msPerKey = 34): Promise<void> {
  for (const key of command) {
    await append(page, key, 'command')
    await page.waitForTimeout(msPerKey)
  }
  await page.waitForTimeout(260)
  await append(page, '\n', 'command')
}

/** Print a command's lines under it, `msPerLine` apart, then a new prompt. Lines that start with `roslurk:` are progress lines. */
export async function printLines(page: Page, run: Run, msPerLine = 55): Promise<void> {
  for (const line of run.lines) {
    await append(page, `${line}\n`, line.startsWith('roslurk: ') ? 'note' : 'out')
    await page.waitForTimeout(msPerLine)
  }
  await prompt(page)
}

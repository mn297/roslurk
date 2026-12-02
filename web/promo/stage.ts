/**
 * What every promo scene shares: the privacy filter on all traffic from `serve`, a caption bar under the page, a
 * visible mouse pointer that glides and ripples on a click, and a recording of the page as PNG frames.
 *
 * `tools/promo.py` starts the mock systems and `roslurk serve`, runs one scene through Playwright with the
 * `PROMO_*` variables below, and makes the GIF from the frames this module writes.
 */
import type { CDPSession, Locator, Page } from '@playwright/test'
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createServer, request, type Server } from 'node:http'
import type { AddressInfo } from 'node:net'
import { join } from 'node:path'
import { leaks, machineFacts, pruneScan, redact, rulesOf, unredactAddress, type Facts, type Rule } from './redact'

/**
 * CSS px. The frame is the page at 1200 x 670 with the caption bar under it, and `scale` device px per CSS px.
 *
 * Under 1200 px the page's status bar cuts its counts short. At scale 1 the page's 12 px text is too coarse for a
 * high-density screen, and ffmpeg has no spare pixels to scale the frame down from.
 */
export const FRAME = { width: 1200, page: 670, bar: 80, scale: 2 } as const

/** The family name the recorder gives its own font. No style of roslurk's page names it, so the page keeps its fonts. */
export const FONT = 'promo-mono'

/**
 * Colour the caption bar and the terminal page of the `cli` scene to match the page's theme in each set.
 *
 * The light colours are the page's `light` tokens in `styles.css`: `--bg`, `--box-border`, `--text` and
 * `--text-muted`. The prompt is a darker green than `--state-live`, which gives 3.0:1 on that ground; text needs 4.5:1.
 */
export const COLOURS = {
  light: {
    bar: '#f5f5f4', line: '#d0d0cd', caption: '#1a1a19', step: '#63635f',
    screen: '#f5f5f4', text: '#1a1a19', command: '#1a1a19', note: '#63635f', prompt: '#1a7f37',
  },
  dark: {
    bar: '#14161a', line: '#2a2f3a', caption: '#f1f3f5', step: '#8b949e',
    screen: '#0d1117', text: '#c9d1d9', command: '#f0f6fc', note: '#8b949e', prompt: '#3fb950',
  },
} as const

export type Theme = keyof typeof COLOURS

const need = (name: string) => {
  const value = process.env[name]
  if (!value) throw new Error(`${name} is not set; run the scenes through tools/promo.py`)
  return value
}

/** The settings `tools/promo.py` hands a scene. */
export const RUN = {
  /** The URL of `roslurk serve`, with a closing slash. */
  get url() { return need('PROMO_URL') },
  /** The folder that takes the frames of this scene. */
  get frames() { return need('PROMO_FRAMES') },
  /** The first DDS domain of the mock systems, where `amr` runs. */
  get base() { return Number(need('PROMO_BASE_DOMAIN')) },
  /** The theme of the set being recorded, which the page, the caption bar and the terminal all take. */
  get theme(): Theme {
    const theme = need('PROMO_THEME')
    if (!(theme in COLOURS)) throw new Error(`PROMO_THEME is ${theme}; the themes are ${Object.keys(COLOURS).join(', ')}`)
    return theme as Theme
  },
  /** The folder with the JetBrains Mono files. */
  get fonts() { return need('PROMO_FONTS') },
  /** The DDS domains of the mock systems; the scan's other systems never reach a frame. */
  get domains() { return new Set(need('PROMO_DOMAINS').split(',').map(Number)) },
  /** The UDP port of the mock Discovery Server. */
  get serverPort() { return Number(need('PROMO_SERVER_PORT')) },
  /** The real path prefixes a frame must not show, as `real=shown` pairs joined by `:`. */
  get paths() { return need('PROMO_PATHS').split(':').map((pair) => pair.split('=') as [string, string]) },
}

/** The filter of one recording: this machine's real names and the replacements for them. */
export type Filter = { facts: Facts; rules: Rule[] }

export const machineFilter = (): Filter => {
  const facts = machineFacts(RUN.paths)
  return { facts, rules: rulesOf(facts) }
}

/** Redact one text payload; a `scan` message first loses the systems of other domains. Throw if a real value is left. */
export function filtered(text: string, filter: Filter): string {
  let out = text
  if (/"type": ?"scan"/.test(text)) out = JSON.stringify(pruneScan(JSON.parse(text), RUN.domains, RUN.serverPort))
  out = redact(out, filter.rules)
  const left = leaks(out, filter.facts)
  if (left.length) throw new Error(`the privacy filter left a real value in a payload: ${left.join(', ')}`)
  return out
}

const failed = new WeakMap<Page, string[]>()

/**
 * Relay the scan that `serve` streams, one JSON line per result, and pass each line through the filter as it comes.
 *
 * `page.route` hands a page a whole answer at once, so the rows of a streamed scan would all come at its end. The
 * page's request for the stream goes to this relay instead, which asks `serve` and writes each filtered line on.
 * It returns the relay's URL, with no closing slash.
 */
async function scanRelay(filter: Filter, failures: string[]): Promise<{ url: string; server: Server }> {
  const serve = new URL(RUN.url)
  const server = createServer((asked, answer) => {
    // The page asked `serve` itself, from its own origin; the relay's address in between made Chrome call it cross-site.
    const headers = { ...asked.headers, host: serve.host, 'sec-fetch-site': 'same-origin' }
    delete headers.origin
    const upstream = request(
      { host: serve.hostname, port: serve.port, path: asked.url, headers },
      (got) => {
        answer.writeHead(got.statusCode ?? 502, { 'content-type': got.headers['content-type'] ?? 'text/plain', 'cache-control': 'no-store' })
        let rest = ''
        const pass = (lines: string[]) => {
          try {
            for (const line of lines) if (line.trim() !== '') answer.write(filtered(line, filter) + '\n')
          } catch (error) {
            failures.push(String(error))
            answer.destroy()
            upstream.destroy()
          }
        }
        got.setEncoding('utf8')
        got.on('data', (chunk: string) => {
          const lines = (rest + chunk).split('\n')
          rest = lines.pop() ?? ''
          pass(lines)
        })
        got.on('end', () => {
          pass([rest])
          answer.end()
        })
      },
    )
    upstream.on('error', () => answer.destroy())
    asked.on('close', () => upstream.destroy())
    upstream.end()
  })
  await new Promise<void>((listening) => server.listen(0, '127.0.0.1', listening))
  server.unref()
  return { url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, server }
}

/**
 * Put the filter between `serve` and the page: every `/api/*` answer and every WebSocket message goes through it.
 * The streamed scan goes through `scanRelay`, line by line.
 *
 * The page's own requests go the other way with their real interface names back, so `serve` knows the address. A
 * binary frame carries one message of a mock node; it passes unchanged unless it holds a real value, and then it is
 * dropped.
 */
export async function installFilter(page: Page, filter: Filter): Promise<void> {
  const failures: string[] = []
  failed.set(page, failures)
  const real = (text: string) => {
    const url = new URL(text)
    for (const [key, value] of [...url.searchParams]) url.searchParams.set(key, unredactAddress(value, filter.facts))
    return url.toString()
  }
  const relay = await scanRelay(filter, failures)
  page.once('close', () => relay.server.close())
  await page.route('**/api/**', async (route) => {
    const asked = new URL(real(route.request().url()))
    if (asked.pathname === '/api/scan' && (route.request().headers().accept ?? '').includes('ndjson')) {
      await route.continue({ url: `${relay.url}${asked.pathname}${asked.search}` }).catch(() => {})
      return
    }
    try {
      const response = await route.fetch({ url: asked.toString() })
      await route.fulfill({ response, body: filtered(await response.text(), filter) })
    } catch (error) {
      if (!page.isClosed()) failures.push(String(error))
      if (!page.isClosed()) console.error(`promo: the filter stopped ${route.request().url()}: ${String(error)}`)
      await route.abort().catch(() => {})
    }
  })
  await page.routeWebSocket(/\/ws(\?|$)/, (socket) => {
    // The recorder opens the socket to `serve` itself: `connectToServer` would send the page's shown address.
    const server = new WebSocket(real(socket.url()))
    server.binaryType = 'arraybuffer'
    const waiting: (string | Buffer)[] = []
    server.onopen = () => waiting.splice(0).forEach((message) => server.send(message))
    server.onmessage = (event) => {
      try {
        if (typeof event.data === 'string') socket.send(filtered(event.data, filter))
        else {
          const bytes = Buffer.from(event.data as ArrayBuffer)
          if (leaks(bytes.toString('latin1'), filter.facts).length === 0) socket.send(bytes)
        }
      } catch (error) {
        failures.push(String(error))
        socket.close()
      }
    }
    server.onclose = (event) => void socket.close({ code: event.code === 1005 ? 1000 : event.code, reason: event.reason }).catch(() => {})
    socket.onMessage((message) => {
      const out = typeof message === 'string' ? unredactAddress(message, filter.facts) : message
      if (server.readyState === WebSocket.OPEN) server.send(out)
      else waiting.push(out)
    })
    socket.onClose(() => server.close())
  })
}

/** Throw when the filter dropped a payload during the scene, so a recording with a hole in it is never kept. */
export function checkFilter(page: Page): void {
  const failures = failed.get(page) ?? []
  if (failures.length) throw new Error(failures[0])
}

/**
 * Add the caption bar and the pointer to every document the page loads, and keep the page out of the bar's strip.
 *
 * Playwright's own video shows no mouse pointer, so the page draws one at each `mousemove` and a ripple at each
 * `mousedown`. The bar is a fixed element; the page's root ends above it, so the bar covers nothing. `serve` sends a
 * Content-Security-Policy that refuses a `<style>` element, so every style is set on its element from script. It also
 * refuses a font from another origin, so the font goes in as bytes.
 */
export async function installOverlay(page: Page): Promise<void> {
  const faces = Object.entries({ 400: 'Regular', 500: 'Medium' }).map(([weight, style]) =>
    ({ weight, base64: readFileSync(join(RUN.fonts, `JetBrainsMono-${style}.ttf`)).toString('base64') }))
  await page.addInitScript(({ bar, family, faces, colours }) => {
    for (const { weight, base64 } of faces) {
      document.fonts.add(new FontFace(family, Uint8Array.from(atob(base64), (char) => char.charCodeAt(0)), { weight }))
    }
    const styled = <T extends HTMLElement>(element: T, style: Partial<CSSStyleDeclaration>): T => {
      Object.assign(element.style, style)
      return element
    }
    const fixed: Partial<CSSStyleDeclaration> = { position: 'fixed', pointerEvents: 'none', boxSizing: 'border-box' }
    const start = () => {
      if (document.getElementById('promo-bar')) return
      document.documentElement.style.setProperty('height', `calc(100% - ${bar}px)`, 'important')
      const barEl = styled(document.createElement('div'), {
        ...fixed, left: '0', right: '0', bottom: '0', height: `${bar}px`, zIndex: '2147483646', display: 'flex', alignItems: 'center',
        padding: '0 28px', background: colours.bar, borderTop: `1px solid ${colours.line}`, color: colours.caption,
        font: `500 25px/1.1 ${family}, monospace`, letterSpacing: '-0.02em', whiteSpace: 'nowrap',
      })
      barEl.id = 'promo-bar'
      barEl.append(document.createElement('span'))
      const step = styled(document.createElement('div'), {
        ...fixed, right: '28px', bottom: '0', height: `${bar}px`, zIndex: '2147483647', display: 'flex', alignItems: 'center',
        color: colours.step, font: `400 17px ${family}, monospace`,
      })
      step.id = 'promo-step'
      const pointer = styled(document.createElement('div'), {
        ...fixed, left: '0', top: '0', width: '34px', height: '34px', zIndex: '2147483647', transform: 'translate(-100px, -100px)',
      })
      pointer.id = 'promo-pointer'
      pointer.innerHTML =
        '<svg viewBox="0 0 26 26" width="34" height="34"><path d="M3 2 L3 21 L8.2 16.4 L11.6 24 L15 22.5 L11.7 15 L18.6 15 Z" fill="#ffffff" stroke="#0b1220" stroke-width="1.8" stroke-linejoin="round"/></svg>'
      document.documentElement.append(barEl, step, pointer)
      addEventListener('mousemove', (event) => {
        // The arrow's tip sits at (3, 2) of its 26-unit drawing, which is 34 px wide.
        pointer.style.transform = `translate(${event.clientX - 4}px, ${event.clientY - 3}px)`
      }, true)
      addEventListener('mousedown', (event) => {
        const ripple = styled(document.createElement('div'), {
          ...fixed, left: `${event.clientX - 12}px`, top: `${event.clientY - 12}px`, width: '24px', height: '24px', zIndex: '2147483645',
          borderRadius: '50%', border: '4px solid #f59e0b', background: 'rgba(245, 158, 11, 0.35)',
        })
        document.documentElement.append(ripple)
        ripple.animate([{ transform: 'scale(0.6)', opacity: 1 }, { transform: 'scale(3.6)', opacity: 0 }], { duration: 560, easing: 'ease-out' })
          .finished.then(() => ripple.remove(), () => ripple.remove())
      }, true)
    }
    if (document.readyState === 'loading') addEventListener('DOMContentLoaded', start)
    else start()
  }, { bar: FRAME.bar, family: FONT, faces, colours: COLOURS[RUN.theme] })
}

/** One recording in progress: the page, where its pointer is, and the frames taken so far. */
export class Stage {
  private at = { x: FRAME.width / 2, y: FRAME.page / 2 }
  private step = 0
  private frames: { file: string; time: number }[] = []
  private cdp: CDPSession | null = null
  /** The page's laid-out size in CSS px, and the shift and scale that put it in the frame; null until `widen`. */
  private camera: { width: number; height: number; x: number; y: number; scale: number } | null = null
  readonly captions: string[] = []

  constructor(readonly page: Page, private readonly steps: number) {}

  /** Start to save each frame Chrome paints as a PNG in the frames folder, with the time Chrome painted it. */
  async record(pointer = true): Promise<void> {
    rmSync(RUN.frames, { recursive: true, force: true })
    mkdirSync(RUN.frames, { recursive: true })
    // A font that is still loading would show its fallback in the first frames.
    const loaded = await this.page.evaluate(async (family) => {
      await document.fonts.ready
      return [...document.fonts].filter((face) => face.family === family && face.status === 'loaded').length
    }, FONT)
    if (loaded !== 2) throw new Error(`the page holds ${loaded} of the 2 caption fonts`)
    if (pointer) await this.page.mouse.move(this.at.x, this.at.y) // the pointer shows from its first `mousemove` on
    this.cdp = await this.page.context().newCDPSession(this.page)
    this.cdp.on('Page.screencastFrame', (frame) => {
      const file = `f${String(this.frames.length).padStart(5, '0')}.png`
      writeFileSync(join(RUN.frames, file), Buffer.from(frame.data, 'base64'))
      this.frames.push({ file, time: frame.metadata.timestamp ?? Date.now() / 1000 })
      this.cdp?.send('Page.screencastFrameAck', { sessionId: frame.sessionId }).catch(() => {})
    })
    await this.cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1 })
  }

  /**
   * Stop the recording and write `frames.txt`, the list ffmpeg reads: each frame with the seconds it stayed on screen.
   *
   * Chrome sends a frame only when the page changed, so a still page gives one frame with a long duration.
   */
  async finish(): Promise<void> {
    checkFilter(this.page)
    if (this.cdp === null) throw new Error('the scene never started to record')
    if (this.step !== this.steps) throw new Error(`the scene showed ${this.step} captions and counts ${this.steps}`)
    await this.cdp.send('Page.stopScreencast')
    const end = Date.now() / 1000
    const lines = ['ffconcat version 1.0']
    this.frames.forEach((frame, index) => {
      const next = this.frames[index + 1]?.time ?? end
      lines.push(`file ${frame.file}`, `duration ${Math.max(0.001, next - frame.time).toFixed(4)}`)
    })
    // The concat reader applies a duration only when another entry follows it.
    if (this.frames.length) lines.push(`file ${this.frames[this.frames.length - 1].file}`)
    writeFileSync(join(RUN.frames, 'frames.txt'), lines.join('\n') + '\n')
    writeFileSync(join(RUN.frames, 'captions.json'), JSON.stringify(this.captions, null, 2) + '\n')
  }

  /** Show the caption of the next step in the bar. */
  async caption(text: string): Promise<void> {
    this.step += 1
    this.captions.push(text)
    await this.page.evaluate(({ text, label }) => {
      const span = document.querySelector<HTMLElement>('#promo-bar span')
      const step = document.getElementById('promo-step')
      if (!span || !step) throw new Error('the caption bar is not in the page')
      span.textContent = text
      step.textContent = label
    }, { text, label: `${this.step} / ${this.steps}` })
  }

  /** Wait while the frame stays as it is, so a viewer can read it. */
  hold(ms = 2000): Promise<void> {
    return this.page.waitForTimeout(ms)
  }

  /** Glide the pointer to a point in `ms`, slow at both ends. */
  async glide(x: number, y: number, ms = 600): Promise<void> {
    const from = { ...this.at }
    const started = Date.now()
    // The place follows the clock, not a step count, so a slow machine gives fewer steps and the same speed.
    for (let t = 0; t < 1;) {
      t = Math.min(1, (Date.now() - started) / ms)
      const eased = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2
      await this.page.mouse.move(from.x + (x - from.x) * eased, from.y + (y - from.y) * eased)
      if (t < 1) await this.page.waitForTimeout(12)
    }
    this.at = { x, y }
  }

  /** Put the pointer on an element at once, with no glide: where a scene starts from, before it records. */
  async startAt(target: Locator): Promise<void> {
    this.at = await this.pointOf(target)
    await this.page.mouse.move(this.at.x, this.at.y)
  }

  /**
   * Turn the wheel at the pointer until `target` is `width` px wide on screen, in or out.
   *
   * A card is 280 to 360 px wide at zoom 1, where its text is 12 px. The fit zoom differs from graph to graph, so a
   * scene names the size it wants and not a wheel distance.
   */
  async zoomUntil(target: Locator, width: number): Promise<void> {
    for (let pass = 0; pass < 5; pass++) {
      const box = await target.boundingBox()
      if (!box) throw new Error(`the element ${target} is not on the page`)
      // React Flow multiplies the zoom by 2 ** (-0.002 * deltaY), so the turn that is left follows from the ratio.
      const left = -Math.log2(width / box.width) / 0.002
      if (Math.abs(left) < 15) return
      await this.wheel(left, Math.min(900, 250 + Math.abs(left)))
      await this.page.waitForTimeout(400) // the page draws the new zoom before the next measure
    }
  }

  /** Give the point of an element the pointer aims at: its centre, or an offset from its top left corner. */
  async pointOf(target: Locator, offset?: { x: number; y: number }): Promise<{ x: number; y: number }> {
    const box = await target.boundingBox()
    if (!box) throw new Error(`the element ${target} is not on the page`)
    return offset ? { x: box.x + offset.x, y: box.y + offset.y } : { x: box.x + box.width / 2, y: box.y + box.height / 2 }
  }

  /** Glide the pointer onto an element and rest there. */
  async hover(target: Locator, offset?: { x: number; y: number }, ms = 600): Promise<void> {
    const point = await this.pointOf(target, offset)
    await this.glide(point.x, point.y, ms)
  }

  /** Glide the pointer onto an element, then press and release the left button there. */
  async click(target: Locator, offset?: { x: number; y: number }, ms = 600): Promise<void> {
    await this.hover(target, offset, ms)
    // A mark on the timeline moves left as time passes, up to 60 px a second on a young history, and is 7 px wide.
    // So the pointer measures the element's speed and aims where it will be when the click lands, about 70 ms on.
    const first = await this.pointOf(target, offset)
    if (Math.hypot(first.x - this.at.x, first.y - this.at.y) <= 2) return this.press()
    const started = Date.now()
    await this.page.waitForTimeout(80)
    const second = await this.pointOf(target, offset)
    const pxPerMs = (second.x - first.x) / (Date.now() - started)
    this.at = { x: second.x + pxPerMs * 70, y: second.y }
    await this.page.mouse.click(this.at.x, this.at.y)
  }

  /** Press and release the left button where the pointer is. */
  async press(): Promise<void> {
    await this.page.waitForTimeout(120)
    await this.page.mouse.down()
    await this.page.waitForTimeout(70)
    await this.page.mouse.up()
  }

  /** Press the left button, glide by (dx, dy) and release: a drag of the canvas. */
  async drag(dx: number, dy: number, ms = 900): Promise<void> {
    await this.page.mouse.down()
    await this.glide(this.at.x + dx, this.at.y + dy, ms)
    await this.page.mouse.up()
  }

  /**
   * Drag the canvas until `target`'s top left corner is within 30 px of (x, y).
   *
   * One drag moves the canvas at most 700 px sideways and 300 px up or down, so a far target takes two.
   */
  async dragTo(target: Locator, x: number, y: number): Promise<void> {
    for (let drags = 0; drags < 4; drags++) {
      const box = await target.boundingBox()
      if (!box) throw new Error(`the element ${target} is not on the page`)
      const dx = Math.max(-700, Math.min(700, x - box.x))
      const dy = Math.max(-300, Math.min(300, y - box.y))
      if (Math.hypot(dx, dy) < 30) return
      // The drag starts on the canvas: clear of a side panel, where a drag selects text, and of the mini-map in the
      // bottom right corner, which pans on a drag of its own.
      const pane = await this.page.locator('.react-flow__pane').boundingBox()
      if (!pane) throw new Error('the canvas is not on the page')
      await this.glide(dx < 0 ? pane.x + pane.width - 150 : pane.x + 150, dy < 0 ? pane.y + pane.height - 240 : pane.y + 100, 500)
      await this.drag(dx, dy, 500 + Math.hypot(dx, dy))
      await this.page.waitForTimeout(250)
    }
  }

  /** Turn the mouse wheel in small steps at the pointer: a negative `dy` zooms the canvas in. */
  async wheel(dy: number, ms = 700): Promise<void> {
    const started = Date.now()
    for (let turned = 0, t = 0; t < 1;) {
      t = Math.min(1, (Date.now() - started) / ms)
      await this.page.mouse.wheel(0, dy * t - turned)
      turned = dy * t
      if (t < 1) await this.page.waitForTimeout(28)
    }
  }

  /** Type text into the focused field, one key at a time. */
  async type(text: string, msPerKey = 90): Promise<void> {
    await this.page.keyboard.type(text, { delay: msPerKey })
  }

  /**
   * Lay the page out `width` CSS px wide, at the frame's shape, and shrink it into the frame, so a wide page shows whole.
   *
   * The page's `#root` takes the size and a CSS transform, so the page measures the wider window and lays out for it.
   * The caption bar and the pointer sit outside `#root` and keep their size. `look` then moves this camera.
   */
  async widen(width: number): Promise<void> {
    const height = Math.round((width * FRAME.page) / FRAME.width)
    const scale = FRAME.width / width
    await this.page.evaluate(({ width, height, scale }) => {
      const root = document.getElementById('root')
      if (!root) throw new Error('the page has no #root')
      Object.assign(root.style, { width: `${width}px`, height: `${height}px`, transformOrigin: '0 0', transform: `scale(${scale})` })
      document.body.style.overflow = 'hidden'
    }, { width, height, scale })
    this.camera = { width, height, x: 0, y: 0, scale }
  }

  /** Give the camera scale at which `target` is `width` frame px wide, for a part whose size depends on the graph's zoom. */
  async scaleFor(target: Locator, width: number): Promise<number> {
    const box = await target.boundingBox()
    if (!box || this.camera === null) throw new Error(`the element ${target} is not on the page, or widen has not run`)
    return (width * this.camera.scale) / box.width
  }

  /**
   * Move the camera of `widen` in `ms` until `target` stands `scale` frame px per page px, or show the whole page.
   *
   * `place` puts the target's centre in the frame's centre, or its top left corner near the frame's top left corner.
   * The page's edges never come inside the frame. Chrome draws the text again at the new scale once the move ends.
   */
  async look(target: Locator | null, scale = 1, place: 'centre' | 'start' = 'centre', ms = 500): Promise<void> {
    const camera = this.camera
    if (camera === null) throw new Error('look needs widen first')
    let view = { x: 0, y: 0, scale: FRAME.width / camera.width }
    if (target !== null) {
      const box = await target.boundingBox()
      if (!box) throw new Error(`the element ${target} is not on the page`)
      // The box is in frame px under the camera of now; the page's own px do not move with it.
      const left = (box.x - camera.x) / camera.scale
      const top = (box.y - camera.y) / camera.scale
      const [width, height] = [box.width / camera.scale, box.height / camera.scale]
      const margin = 12 // page px between the target and the frame's edge when `place` is `start`
      const x = place === 'centre' ? FRAME.width / 2 - scale * (left + width / 2) : margin * scale - scale * left
      const y = place === 'centre' ? FRAME.page / 2 - scale * (top + height / 2) : margin * scale - scale * top
      const clamp = (value: number, frame: number, page: number) => Math.min(0, Math.max(frame - scale * page, value))
      view = { x: clamp(x, FRAME.width, camera.width), y: clamp(y, FRAME.page, camera.height), scale }
    }
    await this.page.evaluate(({ x, y, scale, ms }) => {
      const root = document.getElementById('root')!
      root.style.transition = `transform ${ms}ms cubic-bezier(0.45, 0, 0.55, 1)`
      root.style.transform = `translate(${x}px, ${y}px) scale(${scale})`
    }, { ...view, ms })
    await this.page.waitForTimeout(ms + 120)
    this.camera = { ...camera, ...view }
  }
}

/** Open a filtered, captioned page on `query` of `serve` and return its stage; `steps` is the scene's caption count. */
export async function openStage(page: Page, query: string, steps: number): Promise<Stage> {
  await installFilter(page, machineFilter())
  await installOverlay(page)
  await page.goto(`${RUN.url}${query}`)
  return new Stage(page, steps)
}

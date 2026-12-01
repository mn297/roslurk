/**
 * The pixel sizes of the card page: cards, boxes, quiet lists, rows, frame headers and line names, and the height of
 * each row on its card.
 *
 * `buildCards` sizes each element here, both layouts place rows, ports and names by the same numbers, and the canvas
 * draws to them. `styles.css` must draw the same sizes, or a line ends beside its row. Nothing here imports React Flow
 * or elkjs.
 */
import type { Box, Card, Frame, Line, LinkText, QuietList, Row } from './cards'
import { RATE_SLOT } from './rates'
import type { Settings } from './settings'

type Density = Settings['density']

export const CHAR_PX = 6.82 // px per character of 11 px monospace text
const BOLD = 1.08 // bold monospace runs this much wider than the 6.82 px per character of plain text
export const ROW_PX = { normal: 16, compact: 14 } // px, the height of one row by density
export const CARD_HEADER = { plain: 21, withSub: 36 } // px, a card's header without and with its process line
const ROWS_TOP = 8 // px from the header to the first row, and from the last row to the card's foot
const BLOCK_GAP = 5 // px between the in rows and the out rows
const HEAD_PAD = 34 // px a card's header adds to its bold title and its counts
const SUB_PAD = 20 // px a card's process line adds to its text
const ROW_PAD = 30 // px a row adds to its text: 15 px of padding on each side
const MIN_WIDTH = 110 // px, the narrowest card or quiet list
const BOX_HEAD = 24 // px, the header line of a box
const BOX_PAD = 24 // px a box adds to its widest text: 12 px of padding on each side
const BOX_FOOT_GAP = 8 // px between a box's lines and its foot
const BOX_BOTTOM = 6 // px below a box's last line
const QUIET_PAD = 24 // px a quiet list adds to its widest title: 12 px of padding on each side
const QUIET_PAD_Y = 12 // px a quiet list adds to its titles' height: 6 px of padding above and below
export const FRAME_HEADER_PX = 30 // px, the strip at the top of an open frame that holds its header
const FRAME_HEADER_PAD = 44 // px around a frame header's text: 8 and 8 of padding, a 16 px toggle, two 6 px gaps
const NAME_PAD = 8 // px added to the width of a line's name
const NAME_LINE_PX = 14 // px, one text line of a line's name
const PAIR_NAMES_MAX = 4 // link texts a pair line shows before "+<n> more links"

const textWidth = (text: string) => text.length * CHAR_PX
/** px a rate slot adds to a row: 8 px after the type, then 8 characters. */
export const RATE_SLOT_PX = 8 + RATE_SLOT * CHAR_PX

/** px of a row's text: its name, its type 10 px after, each tag 12 px apart, and the rate slot 8 px after the type. */
export const rowWidth = (row: Row) =>
  textWidth(row.label) + (row.type ? 10 + textWidth(row.type) : 0) + (row.rate ? RATE_SLOT_PX : 0) +
  row.tags.reduce((w, tag) => w + 12 + textWidth(tag), 0)

/** Size a card to fit its header, its process line and its widest row, with its rows in two blocks under the header. */
export function cardSize(card: Pick<Card, 'title' | 'counts' | 'sub' | 'rows'>, density: Density): { width: number; height: number } {
  const { rows } = card
  const width = Math.max(
    textWidth(card.title) * BOLD + textWidth(card.counts) + HEAD_PAD,
    card.sub === null ? 0 : textWidth(card.sub) + SUB_PAD,
    Math.max(0, ...rows.map(rowWidth)) + ROW_PAD,
    MIN_WIDTH,
  )
  const header = card.sub === null ? CARD_HEADER.plain : CARD_HEADER.withSub
  const twoBlocks = rows.some((row) => row.side === 'in') && rows.some((row) => row.side === 'out')
  const body = rows.length === 0 ? 0 : ROWS_TOP + rows.length * ROW_PX[density] + (twoBlocks ? BLOCK_GAP : 0) + ROWS_TOP
  return { width: Math.ceil(width), height: header + body }
}

/** Size a box to fit its title, its lines and its foot, one row height per line. */
export function boxSize(box: Pick<Box, 'title' | 'lines' | 'foot'>, density: Density): { width: number; height: number } {
  const rowPx = ROW_PX[density]
  const width = Math.max(...[box.title, ...box.lines, ...box.foot].map(textWidth)) + BOX_PAD
  const height = BOX_HEAD + box.lines.length * rowPx + (box.foot.length ? BOX_FOOT_GAP + box.foot.length * rowPx : 0) + BOX_BOTTOM
  return { width: Math.ceil(width), height }
}

/** Size a quiet list to fit its widest title, one row height per title. */
export function quietSize(list: Pick<QuietList, 'titles'>, density: Density): { width: number; height: number } {
  return {
    width: Math.ceil(Math.max(MIN_WIDTH, ...list.titles.map((t) => textWidth(t) + QUIET_PAD))),
    height: QUIET_PAD_Y + list.titles.length * ROW_PX[density],
  }
}

/** Give the height of each row's middle, from the top of its card, in the order of `card.rows`. */
export function rowCentres(card: Card, density: Density): number[] {
  const rowPx = ROW_PX[density]
  const top = (card.sub === null ? CARD_HEADER.plain : CARD_HEADER.withSub) + ROWS_TOP
  const hasIn = card.rows.some((row) => row.side === 'in')
  return card.rows.map((row, i) => top + i * rowPx + (row.side === 'out' && hasIn ? BLOCK_GAP : 0) + rowPx / 2)
}

/** Give the width in px that an open frame's header needs for its toggle, its bold label and its tail. */
export function frameHeaderWidth(frame: Frame): number {
  return Math.ceil(FRAME_HEADER_PAD + (frame.label.length * BOLD + frame.tail.length) * CHAR_PX)
}

const linkText = (link: LinkText) => [link.label, link.type, ...link.tags.map((tag) => `[${tag}]`)].filter(Boolean).join('  ')

/** Give the text lines of a line's name: the topic on a port line; on a pair line its links, at most four shown. */
export function nameLines(line: Line): string[] {
  if (line.kind !== 'pair') return [line.links[0].label]
  const all = line.links.map(linkText)
  return all.length <= PAIR_NAMES_MAX ? all : [...all.slice(0, PAIR_NAMES_MAX - 1), `+${all.length - PAIR_NAMES_MAX + 1} more links`]
}

/** Give the size in px of a line's name, with the same 6.82 px per character as the cards. */
export function nameSize(lines: readonly string[]): { width: number; height: number } {
  return { width: Math.ceil(Math.max(...lines.map((text) => text.length * CHAR_PX)) + NAME_PAD), height: lines.length * NAME_LINE_PX }
}

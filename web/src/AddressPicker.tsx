/**
 * The header's address picker: a button that names the page's address and opens a pop-up with a text field for any
 * address and a list whose top choices are the systems the scan found.
 *
 * A pick, or Enter on a typed text, hands the address to the page, which switches the graph in place. The page never
 * parses the text: the server refuses one that is no address, and the picker still works. It is never disabled, so a
 * person can switch while a scan runs; the list then shows the last scan's rows.
 */
import { useId, useRef, useState, type KeyboardEvent } from 'react'
import { pickerOptions, type SystemRow } from './systems'

type PickerProps = {
  current: string // the address the page shows
  rows: SystemRow[] // the systems table's rows: the shell row and the last scan's rows
  scanning: boolean
  onPick: (address: string) => void
  onOpen: () => void // the pop-up opened: the page starts its first scan
}

export function AddressPicker({ current, rows, scanning, onPick, onOpen }: PickerProps) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const [active, setActive] = useState(-1) // the option that Enter picks; -1 for none
  const box = useRef<HTMLSpanElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const listId = useId()
  const options = pickerOptions(rows, current, draft)

  const show = () => {
    setOpen(true)
    onOpen()
  }
  const close = (refocus: boolean) => {
    setOpen(false)
    setDraft('')
    setActive(-1)
    if (refocus) button.current?.focus()
  }
  const pick = (address: string) => {
    if (address === current) close(true)
    else onPick(address)
  }
  const onKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((old) => Math.min(Math.max(old + step, 0), options.length - 1))
    } else if (event.key === 'Enter') {
      event.preventDefault()
      const text = draft.trim()
      if (active >= 0 && active < options.length) pick(options[active].address)
      else if (text !== '' && text !== current) onPick(text)
      else close(true)
    } else if (event.key === 'Escape') {
      close(true)
    }
  }

  return (
    <span
      className="roslurk-picker"
      ref={box}
      onBlur={(event) => {
        if (open && !box.current?.contains(event.relatedTarget as Node | null)) close(false)
      }}
    >
      <button
        ref={button}
        type="button"
        className="roslurk-picker-button"
        data-testid="address"
        aria-haspopup="listbox"
        aria-expanded={open}
        title="pick a system, or type an address"
        onClick={() => (open ? close(true) : show())}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown' && !open) {
            event.preventDefault()
            show()
          }
        }}
      >
        {current}
      </button>
      {open && (
        <span className="roslurk-picker-pop">
          <input
            autoFocus
            className="roslurk-picker-field"
            role="combobox"
            aria-label="address"
            aria-expanded
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
            placeholder="type an address, or pick one"
            spellCheck={false}
            value={draft}
            onChange={(event) => {
              setDraft(event.target.value)
              setActive(-1)
            }}
            onKeyDown={onKey}
          />
          <ul className="roslurk-picker-list" id={listId} role="listbox" aria-label="systems" data-testid="address-options">
            {options.map((option, i) => (
              <li
                key={option.address}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={option.address === current}
                data-address={option.address}
                className={i === active ? 'roslurk-picker-active' : undefined}
                onMouseDown={(event) => event.preventDefault()} // the field keeps focus, so the pop-up stays open
                onClick={() => pick(option.address)}
              >
                {option.label}
              </li>
            ))}
            {options.length === 0 && <li className="roslurk-muted" role="presentation">no system matches; Enter opens it</li>}
          </ul>
        </span>
      )}
      {scanning && <span className="roslurk-muted" data-testid="picker-scanning">scanning</span>}
    </span>
  )
}

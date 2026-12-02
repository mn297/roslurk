/**
 * One named block of the inspect panel: its key beside its value, or over it when `wide`.
 *
 * A block that holds a tree, or opens to one, is wide from the start, so it does not change its shape when it opens.
 */
import type { ReactNode } from 'react'

export function Block({ name, wide = false, children }: { name: string; wide?: boolean; children: ReactNode }) {
  return (
    <div className={wide ? 'roslurk-fact roslurk-fact-wide' : 'roslurk-fact'}>
      <span className="roslurk-fact-key">{name}</span>
      <div className="roslurk-fact-value">{children}</div>
    </div>
  )
}

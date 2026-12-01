/** One named block of the inspect panel: its key beside its value, as every fact, rate, message and type block draws. */
import type { ReactNode } from 'react'

export function Block({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="roslurk-fact">
      <span className="roslurk-fact-key">{name}</span>
      <div className="roslurk-fact-value">{children}</div>
    </div>
  )
}

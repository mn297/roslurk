/** Tell each subscriber that a store changed; the base of the page's stores that React reads through `useSyncExternalStore`. */
export class Emitter {
  private listeners = new Set<() => void>()

  /** Add a listener and return the function that removes it, in the form `useSyncExternalStore` takes. */
  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  protected notify() {
    for (const listener of this.listeners) listener()
  }
}

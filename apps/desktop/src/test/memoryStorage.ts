/** A Web Storage stand-in for tests (Node has no localStorage). */
export function memoryStorage(initial: Record<string, string> = {}): Storage {
  const data = new Map(Object.entries(initial))
  const storage = {
    get length() {
      return data.size
    },
    key: (i: number) => [...data.keys()][i] ?? null,
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, String(v)),
    removeItem: (k: string) => void data.delete(k),
    clear: () => data.clear(),
  }
  // Object.keys(localStorage) lists the stored keys, as in a browser.
  return new Proxy(storage, {
    ownKeys: () => [...data.keys()],
    getOwnPropertyDescriptor: (_t, k) =>
      typeof k === 'string' && data.has(k)
        ? { enumerable: true, configurable: true, value: data.get(k) }
        : undefined,
  }) as Storage
}

/** Install a fresh in-memory localStorage (as both `localStorage` and `window.localStorage`). */
export function stubLocalStorage(vi: { stubGlobal: (name: string, value: unknown) => unknown }, initial: Record<string, string> = {}): Storage {
  const storage = memoryStorage(initial)
  vi.stubGlobal('localStorage', storage)
  vi.stubGlobal('window', { localStorage: storage })
  return storage
}

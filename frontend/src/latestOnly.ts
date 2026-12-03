// Keeps only the newest call of an async task. Older calls are aborted and
// resolve to undefined, so a slow old response cannot replace a newer one.
export function createLatestOnly() {
  let current: AbortController | undefined

  return {
    async run<T>(task: (signal: AbortSignal) => Promise<T>): Promise<T | undefined> {
      current?.abort()
      const controller = new AbortController()
      current = controller
      try {
        const result = await task(controller.signal)
        return controller.signal.aborted ? undefined : result
      } catch (error) {
        // Errors of a superseded call (usually AbortError) are not interesting any more.
        if (controller.signal.aborted) return undefined
        throw error
      }
    },
  }
}

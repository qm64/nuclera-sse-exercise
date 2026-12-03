// A hidden tab does not need fresh data. The focus event refreshes when the user returns.
export function shouldPollNow(visibilityState: DocumentVisibilityState): boolean {
  return visibilityState === 'visible'
}

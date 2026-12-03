// The backend owns the rule. This copy only sizes the input counter and the preview.
export const REQUIRED_SEQUENCE_COUNT = 20

// Wait for the user to stop typing, so each key press does not send a request.
export const PREVIEW_DEBOUNCE_MS = 300

export const LIST_POLL_INTERVAL_MS = 5000

// A request with no answer must show an error. Without a limit, a hung list fetch also stops the polls.
export const REQUEST_TIMEOUT_MS = 10000

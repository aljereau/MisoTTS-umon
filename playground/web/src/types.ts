/** A single generated take from /api/jobs/{id} */
export interface Take {
  i: number
  seed: number | null
  wav: string
  /** Speaker similarity score 0–1 (null if not yet scored) */
  similarity: number | null
  matches: boolean | null
  /** Word error rate (null if not yet transcribed) */
  wer: number | null
  /** Silence after last word in seconds — >1.5 = "unfinished tone" */
  terminal: number | null
  transcript: string | null
  /** Duration of take in seconds */
  dur: number
  secs: number
  error: string | null
}

/** Job status from /api/jobs/{id} */
export interface Job {
  status: 'queued' | 'running' | 'done' | 'error'
  takes: Take[]
  /** Index into takes[] of the best matching take */
  best: number | null
  error?: string
}

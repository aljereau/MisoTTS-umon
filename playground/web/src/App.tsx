/**
 * App — Miso Studio composition root.
 *
 * Wires the surviving studio components into the ElevenLabs-style two-column
 * workspace: a left voice sidebar (LogoMark + VoiceList + Add-voice) and a main
 * column (current voice header + StatusPill, GenerateCard, ResultsSection).
 *
 * Data flow / contracts:
 *   - useHealth()  → polls /api/health until the 8B model is warm (StatusPill).
 *   - useVoices()  → loads /api/voices; add/delete go through the dialog + sidebar.
 *   - handleGenerate(spec) → POST /api/generate, then polls /api/jobs/{id} and feeds
 *     the live Job object straight into ResultsSection. Takes are appended
 *     server-side and keyed by take.i downstream, so the audio element of a playing
 *     take is never remounted across polls (see TakeCard's audio invariant).
 *
 * Side effects: network only (fetch to /api/*). No direct DOM/audio handling here.
 */
import { useState, useEffect, useRef, useCallback } from 'react'
import './App.css'
import { useHealth } from '@/hooks/useHealth'
import { useVoices } from '@/hooks/useVoices'
import { VoiceList } from '@/components/VoiceList'
import { AddVoiceDialog } from '@/components/AddVoiceDialog'
import { GenerateCard, type GenerateSpec } from '@/components/GenerateCard'
import { ResultsSection } from '@/components/ResultsSection'
import { StatusPill } from '@/components/StatusPill'
import { LogoMark } from '@/components/LogoMark'
import { NarrationView } from '@/components/NarrationView'
import { ReferencePlayer } from '@/components/ReferencePlayer'
import { ClipHistory } from '@/components/ClipHistory'
import { useClipHistory } from '@/hooks/useClipHistory'
import { cn } from '@/lib/utils'
import type { Job } from '@/types'

function App() {
  const health = useHealth()
  const { voices, loadVoices, deleteVoice } = useVoices()
  const { clips, addClip, removeClip, clearClips } = useClipHistory()

  const [currentVoiceId, setCurrentVoiceId] = useState<string | null>(null)
  const [addOpen, setAddOpen] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [jobNTakes, setJobNTakes] = useState(0)
  const [isGenerating, setIsGenerating] = useState(false)
  const [mainMode, setMainMode] = useState<'quick' | 'script'>('quick')

  // Job-poll timer handle. Held in a ref (not state) so clearing it never causes a
  // re-render, and so a new generation can cancel the previous job's poll loop.
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Load the voice library on mount and auto-select the first voice if none chosen.
  useEffect(() => {
    loadVoices().then((vs) => {
      setCurrentVoiceId((cur) => cur ?? vs[0]?.id ?? null)
    })
  }, [loadVoices])

  // Stop polling when App unmounts.
  useEffect(() => () => { if (pollRef.current) clearTimeout(pollRef.current) }, [])

  // Self-scheduling poll: only fires the next request after the current one lands,
  // so slow generations never stack overlapping fetches. Stops on done/error.
  const pollJob = useCallback(
    (jobId: string, meta: { text: string; voiceId: string; voiceName: string }) => {
      async function tick() {
        try {
          const res = await fetch(`/api/jobs/${jobId}`)
          if (!res.ok) throw new Error(`HTTP ${res.status}`)
          const j: Job = await res.json()
          setJob(j)
          if (j.status === 'done' || j.status === 'error') {
            setIsGenerating(false)
            // Persist the best take to the clip history so the output survives reloads.
            if (j.status === 'done' && j.best != null) {
              const best = j.takes.find((t) => t.i === j.best)
              if (best?.wav) {
                addClip({
                  id: best.wav.split('/').pop() ?? best.wav,
                  voiceId: meta.voiceId,
                  voiceName: meta.voiceName,
                  text: meta.text,
                  wav: best.wav,
                  similarity: best.similarity,
                  kind: 'take',
                  createdAt: Date.now(),
                })
              }
            }
            return
          }
        } catch (e) {
          // Transient poll failure: log and keep trying — the job runs server-side
          // regardless, so we back off and re-poll rather than abandoning it.
          console.error('job poll failed', e)
        }
        pollRef.current = setTimeout(tick, 1200)
      }
      tick()
    },
    [addClip],
  )

  const handleGenerate = useCallback(async (spec: GenerateSpec) => {
    if (pollRef.current) clearTimeout(pollRef.current)
    setIsGenerating(true)
    setJobNTakes(spec.n_takes)
    setJob({ status: 'queued', takes: [], best: null })
    try {
      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(spec),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${res.status}`)
      }
      const { job_id } = await res.json()
      const voiceName = voices.find((v) => v.id === spec.voice_id)?.name ?? spec.voice_id
      pollJob(job_id, { text: spec.text, voiceId: spec.voice_id, voiceName })
    } catch (e) {
      console.error('generate failed', e)
      setIsGenerating(false)
      setJob({
        status: 'error',
        takes: [],
        best: null,
        error: e instanceof Error ? e.message : 'Generate failed',
      })
    }
  }, [pollJob, voices])

  const handleAddSuccess = useCallback(async (voiceId: string) => {
    await loadVoices()
    setCurrentVoiceId(voiceId)
  }, [loadVoices])

  const handleDelete = useCallback(async (id: string) => {
    try {
      await deleteVoice(id)
      const remaining = await loadVoices()
      // If we just deleted the selected voice, fall back to the first remaining one.
      setCurrentVoiceId((cur) => (cur === id ? remaining[0]?.id ?? null : cur))
    } catch (e) {
      console.error('delete voice failed', e)
    }
  }, [deleteVoice, loadVoices])

  const currentVoice = voices.find((v) => v.id === currentVoiceId) ?? null

  return (
    <div className="min-h-screen bg-stone-50">
      {/*
        Sidebar — a mini icon rail (w-16) by default that expands to a full drawer (w-72)
        on hover, overlaying the content (z-40). Space-efficient: the workspace gets the
        width back. Pure CSS hover (no JS state); labels/names are clipped by overflow when
        collapsed and revealed on expand. The `group` enables group-hover on the labels.
      */}
      <aside className="group fixed left-0 top-0 z-40 flex h-screen w-16 flex-col overflow-hidden border-r border-stone-200 bg-white transition-[width] duration-200 ease-out hover:w-72 hover:shadow-2xl">
        <div className="flex h-[68px] items-center gap-3 px-3 border-b border-stone-100">
          <LogoMark />
          <div className="min-w-0 opacity-0 transition-opacity duration-150 group-hover:opacity-100">
            <div className="font-display text-lg leading-none whitespace-nowrap">Miso Studio</div>
            <div className="text-xs text-stone-400 mt-1 whitespace-nowrap">voice playground</div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto overflow-x-hidden py-3">
          <div className="px-3 mb-2 text-[11px] uppercase tracking-wide text-stone-400 font-semibold whitespace-nowrap opacity-0 transition-opacity group-hover:opacity-100">
            Your voices
          </div>
          <VoiceList
            voices={voices}
            currentId={currentVoiceId}
            onSelect={setCurrentVoiceId}
            onDelete={handleDelete}
          />
        </div>

        <div className="p-2 border-t border-stone-100">
          <button
            onClick={() => setAddOpen(true)}
            className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-stone-700 hover:bg-stone-100 transition-colors"
            title="Add voice"
          >
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-stone-300 text-lg leading-none">+</span>
            <span className="font-semibold text-sm whitespace-nowrap opacity-0 transition-opacity group-hover:opacity-100">
              Add voice
            </span>
          </button>
        </div>
      </aside>

      {/* Main — generation workspace (offset by the mini rail) */}
      <main className="pl-16 min-h-screen">
        <div className="mx-auto max-w-[1400px] px-6 lg:px-10 py-7">
          {/* Top bar: voice + reference on the left, mode toggle + status on the right */}
          <div className="flex flex-wrap items-start justify-between gap-3 mb-6">
            <div className="min-w-0 flex-1">
              <h1 className="font-display text-3xl leading-tight truncate">
                {currentVoice ? currentVoice.name : 'No voice selected'}
              </h1>
              {currentVoice ? (
                <ReferencePlayer key={currentVoiceId} voiceId={currentVoice.id} seconds={currentVoice.seconds} />
              ) : (
                <p className="text-sm text-stone-400 mt-1">Add a voice to begin</p>
              )}
            </div>
            <div className="flex items-center gap-3 shrink-0">
              <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-stone-100 text-sm">
                {(['quick', 'script'] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMainMode(m)}
                    className={cn(
                      'px-4 py-1.5 rounded-lg font-semibold transition-colors',
                      mainMode === m ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-700',
                    )}
                  >
                    {m === 'quick' ? 'Quick line' : 'Script'}
                  </button>
                ))}
              </div>
              <StatusPill health={health} />
            </div>
          </div>

          {mainMode === 'quick' ? (
            // Form and results side-by-side on wide screens so you never scroll to see takes.
            <div className="grid grid-cols-1 gap-7 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] xl:items-start">
              <GenerateCard
                voiceId={currentVoiceId}
                isReady={health.ready}
                isGenerating={isGenerating}
                onGenerate={handleGenerate}
              />
              <ResultsSection job={job} nTakes={jobNTakes} threshold={health.threshold} />
            </div>
          ) : (
            <NarrationView
              voiceId={currentVoiceId}
              voiceName={currentVoice?.name ?? null}
              isReady={health.ready}
              threshold={health.threshold}
              onClip={addClip}
            />
          )}

          <ClipHistory
            clips={clips}
            threshold={health.threshold}
            onRemove={removeClip}
            onClear={clearClips}
          />
        </div>
      </main>

      <AddVoiceDialog open={addOpen} onOpenChange={setAddOpen} onSuccess={handleAddSuccess} />
    </div>
  )
}

export default App

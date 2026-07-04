import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Slider } from '@/components/ui/slider'
import { Textarea } from '@/components/ui/textarea'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Collapsible,
  CollapsibleTrigger,
  CollapsibleContent,
} from '@/components/ui/collapsible'
import { Card, CardContent } from '@/components/ui/card'
import { ScriptGenerator } from './ScriptGenerator'
import { styleToTemp, styleLabel } from '@/lib/delivery'

export interface GenerateSpec {
  voice_id: string
  text: string
  temperature: number
  topk: number
  n_takes: number
  seed: number | null
}

interface GenerateCardProps {
  voiceId: string | null
  isReady: boolean
  isGenerating: boolean
  onGenerate: (spec: GenerateSpec) => void
}

/**
 * The main generation form card.
 * Controls: text input, delivery style slider, n-takes slider,
 * advanced collapsible (topk + seed). Emits GenerateSpec on submit.
 */
export function GenerateCard({ voiceId, isReady, isGenerating, onGenerate }: GenerateCardProps) {
  const [text, setText] = useState('Now the part recruiters love.')
  const [style, setStyle] = useState(45)
  const [nTakes, setNTakes] = useState(4)
  const [topk, setTopk] = useState(40)
  const [seed, setSeed] = useState('')
  const [advancedOpen, setAdvancedOpen] = useState(false)

  const canGenerate = isReady && !!voiceId && !isGenerating

  function handleGenerate() {
    if (!voiceId || !canGenerate) return
    onGenerate({
      voice_id: voiceId,
      text,
      temperature: styleToTemp(style),
      topk,
      n_takes: nTakes,
      seed: seed.trim() ? +seed : null,
    })
  }

  return (
    <Card>
      <CardContent className="p-6">
        <ScriptGenerator onGenerated={setText} disabled={!isReady} />
        <Textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={3}
          placeholder="Type what you want the voice to say…"
        />

        <div className="grid grid-cols-[1fr_220px] gap-7 mt-6 items-end">
          {/* Delivery style */}
          <div>
            <div className="flex justify-between items-baseline mb-2.5">
              <Label>Delivery style</Label>
              <span className="text-[13px] font-bold">{styleLabel(style)}</span>
            </div>
            <Slider
              min={0}
              max={100}
              step={1}
              value={[style]}
              onValueChange={([v]) => setStyle(v)}
            />
            <div className="flex justify-between text-[11px] text-stone-400 mt-2">
              <span>Steady &amp; clear</span>
              <span>Lively &amp; expressive</span>
            </div>
          </div>

          {/* How many to try */}
          <div>
            <div className="flex justify-between items-baseline mb-2.5">
              <Label>How many to try</Label>
              <span className="text-[13px] font-bold tnum">{nTakes}</span>
            </div>
            <Slider
              min={1}
              max={8}
              step={1}
              value={[nTakes]}
              onValueChange={([v]) => setNTakes(v)}
            />
            <div className="flex justify-between text-[11px] text-stone-400 mt-2">
              <span>fast</span>
              <span>best match</span>
            </div>
          </div>
        </div>

        <Collapsible open={advancedOpen} onOpenChange={setAdvancedOpen}>
          <div className="mt-5 border-t border-stone-100 pt-4">
            <CollapsibleTrigger className="cursor-pointer text-[13px] font-semibold text-stone-500 select-none hover:text-stone-700">
              Advanced settings
            </CollapsibleTrigger>
            <CollapsibleContent>
              <div className="grid grid-cols-[1fr_220px] gap-7 mt-4 items-end">
                {/* Variety (top-k) */}
                <div>
                  <div className="flex justify-between items-baseline mb-2.5">
                    <Label>Variety</Label>
                    <span className="text-[13px] font-bold tnum">{topk}</span>
                  </div>
                  <Slider
                    min={10}
                    max={100}
                    step={5}
                    value={[topk]}
                    onValueChange={([v]) => setTopk(v)}
                  />
                </div>

                {/* Seed */}
                <div>
                  <Label className="block mb-2.5">
                    Seed <span className="text-stone-400 font-normal">blank = random</span>
                  </Label>
                  <div className="flex gap-2">
                    <Input
                      value={seed}
                      onChange={(e) => setSeed(e.target.value)}
                      placeholder="random"
                      inputMode="numeric"
                    />
                    <button
                      className="px-3 rounded-lg border border-stone-200 bg-white hover:bg-stone-50 transition-colors"
                      onClick={() => setSeed('')}
                      title="randomize / clear seed"
                      type="button"
                    >
                      🎲
                    </button>
                  </div>
                </div>
              </div>
            </CollapsibleContent>
          </div>
        </Collapsible>

        <div className="flex items-center justify-between gap-5 mt-6">
          <div className="text-[13px] text-stone-500">
            Makes a few versions and keeps the one that sounds most like your voice.
          </div>
          <Button
            size="lg"
            onClick={handleGenerate}
            disabled={!canGenerate}
            className="px-7"
          >
            {isGenerating ? 'Generating…' : 'Generate'}
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

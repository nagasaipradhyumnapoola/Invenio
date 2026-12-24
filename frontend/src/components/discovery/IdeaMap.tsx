import { useRef, type RefObject } from 'react'
import { AnimatedBeam } from '@/components/ui/animated-beam'
import { cn } from '@/lib/utils'
import { capitalise, plainVerdict, type Idea } from './types'

interface IdeaMapProps {
  topic: string
  year: number | null
  ideas: Idea[]
  selectedId?: string
  onSelect: (id: string) => void
}

function IdeaRow({ idea, rank, selected, onSelect, container, from }: {
  idea: Idea
  rank: number
  selected: boolean
  onSelect: () => void
  container: RefObject<HTMLDivElement | null>
  from: RefObject<HTMLDivElement | null>
}) {
  const dot = useRef<HTMLSpanElement>(null)
  const score = Math.round(idea.opportunity_score * 100)
  return (
    <li>
      <button
        type="button"
        aria-pressed={selected}
        onClick={onSelect}
        className={cn(
          'grid w-full grid-cols-[auto_1fr_auto] items-center gap-3 rounded-2xl px-3 py-2.5 text-left transition-colors',
          selected ? 'bg-accent shadow-[inset_0_0_0_1px_hsl(var(--ember)/0.55)]' : 'bg-card hover:bg-secondary'
        )}
      >
        <span ref={dot} className={cn('z-10 size-3.5 rounded-full', selected ? 'bg-ember shadow-[0_0_14px_hsl(var(--ember))]' : 'bg-input')} />
        <span className="min-w-0">
          <span className="block truncate font-semibold">{capitalise(idea.target_domain)}</span>
          <span className={"block text-sm text-muted-foreground"}>
            {plainVerdict(idea.skeptic_verdict?.verdict)}
          </span>
        </span>
        <span className="font-display text-xl font-medium tabular-nums" aria-label={`Score ${score} of 100`}>{score}</span>
      </button>
      {/* The chosen idea keeps a moving beam; the others are drawn once, then rest as plain lines. */}
      <AnimatedBeam
        key={selected ? 'on' : 'off'}
        className="hidden 2xl:block"
        containerRef={container}
        fromRef={from}
        toRef={dot}
        duration={selected ? 2.6 : 1.6}
        delay={selected ? 0 : rank * 0.06}
        repeat={selected ? Infinity : 0}
        pathColor="#ffffff"
        pathOpacity={selected ? 0.3 : 0.1}
        pathWidth={selected ? 2.5 : 1}
        gradientStartColor="#e0925c"
        gradientStopColor="#b9483a"
      />
    </li>
  )
}

/** The topic, joined by beams to every field that survived. The rows are also how you pick one. */
export function IdeaMap({ topic, year, ideas, selectedId, onSelect }: IdeaMapProps) {
  const container = useRef<HTMLDivElement>(null)
  const seed = useRef<HTMLDivElement>(null)
  return (
    <div ref={container} className="relative grid items-start gap-4 2xl:grid-cols-[10rem_19rem] 2xl:gap-24">
      <div
        ref={seed}
        className="z-10 hidden aspect-square place-content-center rounded-full bg-own p-4 text-center text-own-foreground 2xl:sticky 2xl:top-24 2xl:grid"
      >
        <span className="break-words font-display text-xl font-medium leading-tight">{capitalise(topic)}</span>
        {year && <span className="mt-1 text-sm font-medium">as of {year}</span>}
      </div>
      <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1" aria-label="Fields that may already solve it, best first">
        {ideas.map((idea, i) => (
          <IdeaRow
            key={idea.id}
            idea={idea}
            rank={i}
            selected={idea.id === selectedId}
            onSelect={() => onSelect(idea.id)}
            container={container}
            from={seed}
          />
        ))}
      </ol>
    </div>
  )
}

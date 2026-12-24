import { cn } from '@/lib/utils'
import { capitalise, plainVerdict, type Idea } from './types'

/** Every field that survived, best first. The rows are also how you pick one. */
export function IdeaMap({ ideas, selectedId, onSelect }: { ideas: Idea[]; selectedId?: string; onSelect: (id: string) => void }) {
  return (
    <ol className="border-b lg:sticky lg:top-24" aria-label="Fields that may already solve it, best first">
      {ideas.map((idea) => {
        const score = Math.round(idea.opportunity_score * 100)
        const selected = idea.id === selectedId
        return (
          <li key={idea.id} className="border-t">
            <button
              type="button"
              aria-pressed={selected}
              onClick={() => onSelect(idea.id)}
              className={cn('grid w-full grid-cols-[1fr_auto] items-baseline gap-4 px-3 py-3 text-left transition-colors', selected ? 'bg-accent' : 'text-muted-foreground hover:text-foreground')}
            >
              <span className="min-w-0">
                <span className="block text-lg font-medium leading-snug">{capitalise(idea.target_domain)}</span>
                <span className="block text-[15px] text-muted-foreground">{plainVerdict(idea.skeptic_verdict?.verdict)}</span>
              </span>
              <span className="font-display text-xl font-medium tabular-nums" aria-label={`Score ${score} of 100`}>{score}</span>
            </button>
          </li>
        )
      })}
    </ol>
  )
}

import { useState } from 'react'
import { ArrowRight, Loader2 } from 'lucide-react'
import { BorderBeam } from '@/components/ui/border-beam'
import { ShimmerButton } from '@/components/ui/shimmer-button'

export const THIS_YEAR = new Date().getFullYear()
const FIRST_YEAR = 1900

interface TopicFormProps {
  initialTopic?: string
  initialYear?: number | null
  busy?: boolean
  onSubmit: (topic: string, year: number | null) => void
}

/** One topic and one year: everything a discovery needs. */
export function TopicForm({ initialTopic = '', initialYear = null, busy = false, onSubmit }: TopicFormProps) {
  const [topic, setTopic] = useState(initialTopic)
  const [year, setYear] = useState(initialYear ?? THIS_YEAR)
  const present = year >= THIS_YEAR

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        if (topic.trim()) onSubmit(topic.trim(), present ? null : year)
      }}
      className="space-y-3"
    >
      <div className="flex flex-col gap-3 sm:flex-row">
        <label htmlFor="topic" className="sr-only">Your research topic</label>
        <div className="relative min-w-0 flex-1 rounded-full">
        <input
          id="topic"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="Your research topic, such as machine learning"
          disabled={busy}
          maxLength={200}
          className="field !min-h-14 !rounded-full !px-6 !text-lg"
        />
        <BorderBeam size={70} duration={9} borderWidth={1.5} colorFrom="#e0925c" colorTo="#b9483a" />
        </div>
        <ShimmerButton
          type="submit"
          disabled={busy || !topic.trim()}
          background="#242424"
          shimmerColor="#e8a06b"
          shimmerSize="0.08em"
          className="min-h-14 shrink-0 gap-2 px-7 text-lg font-medium disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? <Loader2 className="size-5 animate-spin" /> : null}
          {busy ? 'Searching' : 'Find new fields'}
          {!busy && <ArrowRight className="size-5" />}
        </ShimmerButton>
      </div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 px-1">
        <label htmlFor="year" className="min-w-[16rem] font-medium">
          {present ? 'Using everything known today' : `Pretend it is ${year}`}
        </label>
        <input
          id="year"
          type="range"
          min={FIRST_YEAR}
          max={THIS_YEAR}
          value={year}
          disabled={busy}
          onChange={(e) => setYear(Number(e.target.value))}
          className="year-slider min-w-0 flex-1 basis-56"
          aria-valuetext={present ? 'Today' : String(year)}
        />
      </div>
    </form>
  )
}

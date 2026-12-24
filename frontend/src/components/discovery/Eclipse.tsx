import { useId } from 'react'
import { motion } from 'motion/react'
import { cn } from '@/lib/utils'

interface EclipseProps {
  topic: string
  field: string
  /** What appears in the shadow where the two meet. */
  result: string
  topicNote?: string
  className?: string
}

const SLIDE = { duration: 1.6, ease: [0.16, 1, 0.3, 1] } as const
const REVEAL = { delay: 1, duration: 1.2 } as const
/** The overlap of two circles of radius 180 centred at (207, 185) and (393, 185). */
const LENS = 'M300 30.9A180 180 0 0 1 300 339.1A180 180 0 0 1 300 30.9Z'

/** Two fields as two discs. They slide into an eclipse once, and the new field appears at its lit edge. */
export function Eclipse({ topic, field, result, topicNote, className }: EclipseProps) {
  const id = useId()
  const url = (name: string) => `url(#${id}${name})`
  return (
    <figure className={cn('relative aspect-[600/370] w-full [container-type:inline-size]', className)}>
      <svg viewBox="0 0 600 370" className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true">
        <defs>
          <radialGradient id={`${id}pale`} cx="0.3" cy="0.25" r="0.95">
            <stop offset="0" stopColor="#f1f1f1" />
            <stop offset="0.55" stopColor="#c9c9c9" />
            <stop offset="1" stopColor="#8a8a8a" />
          </radialGradient>
          <radialGradient id={`${id}dark`} cx="0.75" cy="0.2" r="1">
            <stop offset="0" stopColor="#3d3d3d" />
            <stop offset="1" stopColor="#1a1a1a" />
          </radialGradient>
          <linearGradient id={`${id}ember`} x1="0" y1="0" x2="0.6" y2="1">
            <stop offset="0" stopColor="#e8a06b" />
            <stop offset="1" stopColor="#b0402f" />
          </linearGradient>
          <filter id={`${id}soft`} x="-60%" y="-30%" width="220%" height="160%">
            <feGaussianBlur stdDeviation="16" />
          </filter>
          <filter id={`${id}rim`} x="-30%" y="-15%" width="160%" height="130%">
            <feGaussianBlur stdDeviation="5" />
          </filter>
          <clipPath id={`${id}lens`}><path d={LENS} /></clipPath>
        </defs>

        <motion.circle cx="207" cy="185" r="180" fill={url('pale')} initial={{ x: -50 }} animate={{ x: 0 }} transition={SLIDE} />
        <motion.circle cx="393" cy="185" r="180" fill={url('dark')} initial={{ x: 50 }} animate={{ x: 0 }} transition={SLIDE} />

        <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={REVEAL}>
          <path d={LENS} fill="none" stroke={url('ember')} strokeWidth="16" opacity="0.4" filter={url('soft')} />
          <path d={LENS} fill="#0f0f0f" />
          <g clipPath={url('lens')}>
            <path d={LENS} fill="none" stroke={url('ember')} strokeWidth="16" opacity="0.65" filter={url('rim')} />
          </g>
          <path d={LENS} fill="none" stroke={url('ember')} strokeWidth="1.5" />
        </motion.g>
      </svg>
      <figcaption className="absolute inset-0 grid grid-cols-[34%_32%_34%] items-center text-center font-display font-medium leading-[1.12] [font-size:clamp(12px,3.3cqw,28px)]">
        <span className="break-words pl-[17%] pr-[6%] text-own-foreground">
          {topic}
          {topicNote && <span className="mt-[0.35em] block font-sans font-normal [font-size:max(12px,0.6em)]">{topicNote}</span>}
        </span>
        <motion.span className={`break-words px-[7%] text-white ${result.length > 24 ? "[font-size:max(12px,0.8em)]" : ""}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={REVEAL}>
          {result}
        </motion.span>
        <span className="break-words pl-[6%] pr-[17%]">{field}</span>
      </figcaption>
    </figure>
  )
}

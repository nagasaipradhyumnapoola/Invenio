import type { ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import { Link } from 'react-router-dom'
import { cn } from '@/lib/utils'

/** Which ink a thing is printed in: the researcher's topic, the other field, or both. */
export type Side = 'topic' | 'other' | 'both'

const SIDE_CLASS: Record<Side, string> = {
  topic: 'bg-own text-own-foreground',
  other: 'bg-other text-other-foreground',
  both: 'border border-ember/60 text-foreground',
}

export function sideOf(domainSide?: string): Side {
  return domainSide === 'B' ? 'other' : domainSide === 'bridge' ? 'both' : 'topic'
}

export function FieldTag({ side, children }: { side: Side; children: ReactNode }) {
  return (
    <span className={cn('inline-block max-w-full truncate rounded-full px-3 py-0.5 text-sm font-medium', SIDE_CLASS[side])}>
      {children}
    </span>
  )
}

export function Page({ title, intro, actions, children }: { title: string; intro?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-6xl pb-24">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-3xl sm:text-4xl">{title}</h1>
          {intro && <p className="mt-2 max-w-2xl text-muted-foreground">{intro}</p>}
        </div>
        {actions}
      </header>
      {children}
    </div>
  )
}

/** The small eclipse mark, used as the logo and in empty screens. */
export function EclipseMark({ className }: { className?: string }) {
  return (
    <svg viewBox="3 0 42 30" className={cn(className)} aria-hidden="true">
      <circle cx="17" cy="15" r="14" fill="hsl(var(--own))" />
      <circle cx="31" cy="15" r="14" fill="hsl(0 0% 24%)" />
      <path d="M24 2.9A14 14 0 0 1 24 27.1A14 14 0 0 1 24 2.9Z" fill="hsl(var(--background))" stroke="hsl(var(--ember))" strokeWidth="1.2" />
    </svg>
  )
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="ember-edge rounded-3xl bg-card px-6 py-14 text-center">
      <EclipseMark className="mx-auto h-14" />
      <h2 className="mt-5 text-2xl">{title}</h2>
      {children && <p className="mx-auto mt-2 max-w-md text-muted-foreground">{children}</p>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  )
}

/** Shown on every page that describes the current topic when there isn't one yet. */
export function NeedsTopic({ title, what }: { title: string; what: string }) {
  return (
    <Page title={title}>
      <Empty title="Start with a topic" action={<Link to="/dashboard" className="btn btn-primary">Explore a topic</Link>}>
        {what}
      </Empty>
    </Page>
  )
}

export function Notice({ tone = 'info', children }: { tone?: 'info' | 'error'; children: ReactNode }) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={cn(
        'rounded-xl px-4 py-3 text-[15px]',
        tone === 'error' ? 'bg-destructive text-destructive-foreground' : 'border border-ember/30 bg-card text-foreground'
      )}
    >
      {children}
    </div>
  )
}

export function OutLink({ href, children, className }: { href?: string | null; children: ReactNode; className?: string }) {
  if (!href || !/^https?:\/\//i.test(href)) return <span className={className}>{children}</span>
  return (
    <a href={href} target="_blank" rel="noreferrer" className={cn('link', className)}>
      {children}
      <ExternalLink className="ml-1 inline size-3.5 align-baseline" aria-label="(opens in a new tab)" />
    </a>
  )
}

import { useEffect, useRef } from 'react'
import { IExecutionLog } from '@/types'

export function CopilotPanel({ logs }: { logs: IExecutionLog[] }) {
  const list = useRef<HTMLOListElement>(null)
  useEffect(() => { list.current?.scrollTo({ top: list.current.scrollHeight }) }, [logs])

  return (
    <section className="flex min-h-0 flex-col rounded-3xl border p-5">
      <h2 className="text-xl">What it is doing</h2>
      <ol ref={list} className="mt-3 max-h-64 flex-1 space-y-3 overflow-y-auto text-[15px] lg:max-h-none" aria-live="polite">
        {logs.map((log) => (
          <li key={log.id} className={log.level === 'error' ? 'font-semibold text-destructive' : ''}>
            <time className="mr-2 tabular-nums text-muted-foreground">{new Date(log.timestamp).toLocaleTimeString()}</time>
            {log.message}
          </li>
        ))}
        {logs.length === 0 && <li className="text-muted-foreground">Starting…</li>}
      </ol>
    </section>
  )
}

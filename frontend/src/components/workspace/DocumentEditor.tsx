import { useState } from 'react'
import Markdown from 'react-markdown'
import { capitalise } from '@/components/discovery/types'
import { IInsight, IReportSection } from '@/types'

const KIND: Record<string, string> = { gap: 'Gap', opportunity: 'Opportunity', correlation: 'Link' }

function Insight({ insight }: { insight: IInsight }) {
  return (
    <li className="border-t py-5">
      <h4 className="text-lg">{insight.title}</h4>
      <p className="mt-1">{insight.description}</p>
      {insight.reasoning && <p className="mt-2 text-muted-foreground">{insight.reasoning}</p>}
      <p className="mt-2 text-[15px] text-muted-foreground">{KIND[insight.type] || capitalise(insight.type)}, confidence {Math.round(insight.confidence * 100)} of 100</p>
    </li>
  )
}

/** The generated report. Edits stay on this screen; exports use the saved original. */
export function DocumentEditor({ sections }: { sections: IReportSection[] }) {
  const [texts, setTexts] = useState(() => sections.map((s) => s.content))
  const [editing, setEditing] = useState<string | null>(null)

  return (
    <div className="grid gap-12 lg:grid-cols-[13rem_minmax(0,1fr)]">
      <nav className="hidden lg:block" aria-label="Report sections">
        <ul className="sticky top-8">
          {sections.map((s) => <li key={s.id}><a href={`#section-${s.id}`} className="block py-1.5 font-medium hover:underline">{s.title}</a></li>)}
        </ul>
      </nav>
      <div className="min-w-0 max-w-3xl space-y-14">
        {sections.map((s, i) => (
          <section key={s.id} id={`section-${s.id}`} className="scroll-mt-20">
            <div className="flex items-baseline justify-between gap-4">
              <h2 className="text-3xl">{s.title}</h2>
              <button type="button" className="link min-h-11 shrink-0" onClick={() => setEditing(editing === s.id ? null : s.id)}>{editing === s.id ? 'Done' : 'Edit'}</button>
            </div>
            {editing === s.id ? (
              <>
                <textarea aria-label={`Text of ${s.title}`} value={texts[i]} onChange={(e) => setTexts(texts.map((t, j) => (j === i ? e.target.value : t)))} className="field mt-3 min-h-80 py-3 leading-relaxed" />
                <p className="mt-1 text-[15px] text-muted-foreground">Edits are not saved or exported yet. Copy anything you want to keep.</p>
              </>
            ) : (
              <div className="mt-3 space-y-4 leading-relaxed [&_a]:font-semibold [&_a]:text-primary [&_a]:underline [&_h1]:text-2xl [&_h2]:pt-4 [&_h2]:text-2xl [&_h3]:pt-2 [&_h3]:text-xl [&_ol]:list-decimal [&_ol]:pl-6 [&_ul]:list-disc [&_ul]:pl-6">
                <Markdown>{texts[i]}</Markdown>
              </div>
            )}
            {s.insights?.length > 0 && <ul className="mt-6">{s.insights.map((insight) => <Insight key={insight.id} insight={insight} />)}</ul>}
          </section>
        ))}
      </div>
    </div>
  )
}

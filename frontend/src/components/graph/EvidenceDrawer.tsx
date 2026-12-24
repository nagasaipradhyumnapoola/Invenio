import { X } from 'lucide-react'
import { IGraphEdge } from '@/types'

export function EvidenceDrawer({ edge, onClose }: { edge: IGraphEdge; onClose: () => void }) {
  return (
    <aside className="absolute inset-y-0 right-0 z-10 w-80 max-w-[85%] overflow-y-auto border-l bg-background p-6" aria-label="Why these are linked">
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-xl">Why these are linked</h2>
        <button onClick={onClose} className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-muted" aria-label="Close"><X className="size-5" /></button>
      </div>
      <p className="mt-1 text-muted-foreground">Strength {Math.round(edge.weight * 100)} of 100</p>
      <ul className="mt-4 space-y-4">
        {edge.evidence.map((ev) => <li key={ev.id} className="border-t pt-4">{ev.description}</li>)}
        {edge.evidence.length === 0 && <li>No evidence was recorded for this link.</li>}
      </ul>
    </aside>
  )
}

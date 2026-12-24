import { useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import {
  BookOpen, Database, FileText, GitBranch, History, LayoutGrid, Lightbulb, Map, Quote, Scale, Settings, Sparkles, Users, Workflow, X, type LucideIcon,
} from 'lucide-react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { Dock, DockIcon } from '@/components/ui/dock'
import { EclipseMark } from '@/components/ui/kit'
import { DOCK_PATHS, NAV_GROUPS } from '@/constants'
import { cn } from '@/lib/utils'
import { useSessionStore } from '@/store/useSessionStore'

const ICONS: Record<string, LucideIcon> = {
  Sparkles, History, Lightbulb, BookOpen, Map, Quote, Scale, Users, Database, GitBranch, Workflow, FileText, Settings,
}
const PAGES = NAV_GROUPS.flatMap((g) => [...g.items] as Array<{ label: string; path: string; icon: string }>)
const DOCKED = DOCK_PATHS.map((path) => PAGES.find((p) => p.path === path)!)

const itemClass = (active: boolean) =>
  cn(
    'relative flex h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 rounded-2xl px-1 text-[13px] font-medium transition-colors sm:w-[5.5rem] sm:flex-none',
    active ? 'bg-accent text-foreground' : 'text-muted-foreground hover:text-foreground'
  )

const Glow = () => <span className="absolute inset-x-5 bottom-0 h-px bg-gradient-to-r from-transparent via-ember to-transparent" />

/** Logo, the topic being explored, and nothing else. */
export function TopBar() {
  const { query, maxYear, radarResult, loading } = useSessionStore()
  return (
    <header className="flex items-center justify-between gap-4 px-5 py-4 sm:px-8">
      <Link to="/" className="flex min-h-11 items-center gap-2.5 font-display text-2xl font-medium"><EclipseMark className="h-7" /> Invenio</Link>
      {(radarResult || loading) && query && (
        <Link to="/dashboard" className="min-w-0 truncate rounded-full border px-4 py-2 text-[15px] text-muted-foreground hover:border-ember/60 hover:text-foreground">
          <span className="font-medium text-foreground">{query}</span>{maxYear ? `, up to ${maxYear}` : ''}
        </Link>
      )}
    </header>
  )
}

export function BottomDock() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const elsewhere = !DOCK_PATHS.includes(pathname)
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <nav aria-label="Main" className="fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-30 mx-auto sm:inset-x-0 sm:w-max">
        <Dock>
          {DOCKED.map((page) => {
            const Icon = ICONS[page.icon]
            return (
              <NavLink
                key={page.path}
                to={page.path}
                className={({ isActive }) => cn(itemClass(isActive), page.path === '/evidence' && 'max-sm:hidden', page.path === '/knowledge-graph' && 'max-sm:hidden')}
              >
                {({ isActive }) => (<><DockIcon><Icon className="size-5" /></DockIcon>{page.label}{isActive && <Glow />}</>)}
              </NavLink>
            )
          })}
          <Dialog.Trigger className={itemClass(elsewhere)}>
            <DockIcon><LayoutGrid className="size-5" /></DockIcon>More{elsewhere && <Glow />}
          </Dialog.Trigger>
        </Dock>
      </nav>

      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/70 backdrop-blur-sm" />
        <Dialog.Content
          aria-describedby={undefined}
          className="ember-edge fixed inset-x-3 bottom-3 z-50 mx-auto max-h-[85vh] max-w-4xl overflow-y-auto rounded-3xl border bg-card p-6 sm:bottom-6 sm:p-8"
        >
          <div className="mb-5 flex items-center justify-between">
            <Dialog.Title className="text-2xl">All pages</Dialog.Title>
            <Dialog.Close className="grid size-11 place-items-center rounded-full hover:bg-muted" aria-label="Close"><X className="size-5" /></Dialog.Close>
          </div>
          <div className="columns-1 gap-8 sm:columns-3">
            {NAV_GROUPS.map((group) => (
              <section key={group.title} className="mb-5 break-inside-avoid">
                <h3 className="mb-1 px-3 font-sans text-sm font-medium tracking-normal text-muted-foreground">{group.title}</h3>
                <ul>
                  {group.items.map((item) => {
                    const Icon = ICONS[item.icon]
                    return (
                      <li key={item.path}>
                        <NavLink
                          to={item.path}
                          onClick={() => setOpen(false)}
                          className={({ isActive }) => cn('flex min-h-11 items-center gap-3 rounded-xl px-3 font-medium hover:bg-accent', isActive ? 'text-foreground' : 'text-muted-foreground hover:text-foreground')}
                        >
                          <Icon className="size-[18px] shrink-0" /> {item.label}
                        </NavLink>
                      </li>
                    )
                  })}
                </ul>
              </section>
            ))}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

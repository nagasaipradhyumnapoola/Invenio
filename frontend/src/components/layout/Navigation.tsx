import { useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { EclipseMark } from '@/components/ui/kit'
import { MAIN_PATHS, NAV_GROUPS } from '@/constants'
import { cn } from '@/lib/utils'
import { useSessionStore } from '@/store/useSessionStore'

const PAGES = NAV_GROUPS.flatMap((g) => [...g.items] as Array<{ label: string; path: string }>)
const MAIN = MAIN_PATHS.map((path) => PAGES.find((p) => p.path === path)!)

const tab = (active: boolean) =>
  cn(
    'inline-flex h-full items-center border-b-2 text-base transition-colors',
    active ? 'border-foreground text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground'
  )

/** The whole navigation: pages as plain words, the rest under More, and the topic they describe. */
export function TopBar() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const { query, maxYear, radarResult, loading } = useSessionStore()
  const hasTopic = Boolean((radarResult || loading) && query)
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <header className="sticky top-0 z-30 border-b bg-background px-5 sm:px-8">
        <div className="mx-auto flex h-16 max-w-[84rem] items-center gap-8">
          <Link to="/" className="flex min-h-11 shrink-0 items-center gap-2.5 font-display text-xl font-medium"><EclipseMark className="h-6" /> Invenio</Link>
          <nav aria-label="Main" className="hidden h-full gap-6 lg:flex">
            {MAIN.map((page) => (
              <NavLink key={page.path} to={page.path} className={({ isActive }) => tab(isActive)}>{page.label}</NavLink>
            ))}
            <Dialog.Trigger className={tab(!MAIN_PATHS.includes(pathname))}>More</Dialog.Trigger>
          </nav>
          {hasTopic && (
            <p className="ml-auto min-w-0 truncate text-[15px] text-muted-foreground">
              <span className="text-foreground">{query}</span>{maxYear ? `, up to ${maxYear}` : ''}
            </p>
          )}
          <Dialog.Trigger className={cn('min-h-11 shrink-0 font-medium lg:hidden', !hasTopic && 'ml-auto')}>Menu</Dialog.Trigger>
        </div>
      </header>

      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/60" />
        <Dialog.Content aria-describedby={undefined} className="fixed inset-x-0 top-0 z-50 max-h-dvh overflow-y-auto border-b bg-background px-5 pb-8 sm:px-8">
          <div className="mx-auto max-w-[84rem]">
            <div className="flex h-16 items-center justify-between">
              <Dialog.Title className="text-xl">All pages</Dialog.Title>
              <Dialog.Close className="min-h-11 font-medium">Close</Dialog.Close>
            </div>
            <div className="grid grid-cols-2 gap-x-8 gap-y-7 pt-3 md:grid-cols-4">
              {NAV_GROUPS.map((group) => (
                <section key={group.title}>
                  <h3 className="mb-1 font-sans text-sm font-normal tracking-normal text-muted-foreground">{group.title}</h3>
                  <ul>
                    {group.items.map((item) => (
                      <li key={item.path}>
                        <NavLink
                          to={item.path}
                          onClick={() => setOpen(false)}
                          className={({ isActive }) => cn('flex min-h-11 items-center text-lg underline-offset-4 hover:underline', isActive && 'underline')}
                        >
                          {item.label}
                        </NavLink>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

import { useLocation } from 'react-router-dom'
import { Sparkles } from 'lucide-react'
import { NAV_ITEMS, NAV_BOTTOM_ITEMS } from '@/constants'
import { useSessionStore } from '@/store/useSessionStore'

function getPageInfo(pathname: string) {
  const allItems = [...NAV_ITEMS, ...NAV_BOTTOM_ITEMS]
  const match = allItems.find(
    (item) => pathname === item.path || pathname.startsWith(item.path + '/')
  )
  return match ?? { label: 'Invenio', description: 'Interdisciplinary Research Discovery' }
}

interface TopNavProps {
  actions?: React.ReactNode
  title?: string
}

export function TopNav({ actions, title }: TopNavProps) {
  const location = useLocation()
  const pageInfo = getPageInfo(location.pathname)
  const displayTitle = title ?? pageInfo.label
  const { radarResult, loading } = useSessionStore()

  return (
    <header
      className="flex items-center justify-between px-6 lg:px-10 shrink-0 z-30 border-b border-white/10"
      style={{
        height: '60px',
        background: 'rgba(8, 12, 20, 0.85)',
        backdropFilter: 'blur(20px)',
      }}
      role="banner"
    >
      <div className="min-w-0">
        <h1 className="text-[15px] font-bold text-slate-100 truncate">{displayTitle}</h1>
        {'description' in pageInfo && (
          <p className="hidden sm:block text-[11px] text-slate-500 truncate leading-none mt-1">
            {pageInfo.description}
          </p>
        )}
      </div>

      <div className="flex items-center gap-3 shrink-0">
        {actions}
        {loading ? (
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-semibold bg-blue-500/15 text-blue-300 border border-blue-500/30">
            <Sparkles className="w-3.5 h-3.5 animate-spin" /> Discovering…
          </span>
        ) : radarResult ? (
          <span className="hidden md:inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-medium bg-emerald-500/10 text-emerald-300 border border-emerald-500/25 truncate max-w-[280px]">
            Active: {radarResult.seed_topic} ({radarResult.possibilities.length} bridges)
          </span>
        ) : null}
      </div>
    </header>
  )
}

import { useState, useEffect } from 'react'
import { Outlet, useNavigate } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { TopNav } from './TopNav'
import { useSessionStore } from '../../store/useSessionStore'
import { X, Lightbulb, Activity, Database } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'

export function WorkspaceLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [inspectorOpen, setInspectorOpen] = useState(false)

  const { activeInspectorNode, setInspectorNode, loadSession } = useSessionStore()
  const navigate = useNavigate()

  useEffect(() => {
    if (activeInspectorNode) {
      setInspectorOpen(true)
    }
  }, [activeInspectorNode])

  const handleFindRelated = async () => {
    const label = activeInspectorNode?.title || activeInspectorNode?.label || activeInspectorNode?.id
    if (!label) return
    setInspectorOpen(false)
    setInspectorNode(null)
    await loadSession(String(label))
    navigate('/dashboard')
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background relative">
      {/* Subtle Ambient Background */}
      <div className="absolute top-0 right-0 w-[700px] h-[700px] bg-gradient-ambient rounded-full blur-[130px] opacity-15 pointer-events-none" />
      <div className="absolute bottom-[-20%] left-[-10%] w-[500px] h-[500px] bg-gradient-blue-violet rounded-full blur-[120px] opacity-10 pointer-events-none" />

      {/* Left Sidebar (only permanent sidebar — clean spacious layout) */}
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed((prev) => !prev)}
      />

      {/* Main Content Area */}
      <div className="flex flex-col flex-1 min-w-0 overflow-hidden relative z-10">
        <TopNav />
        <main className="flex-1 overflow-y-auto overflow-x-hidden px-6 py-6 lg:px-10 lg:py-8" id="main-content">
          <Outlet />
        </main>
      </div>

      {/* On-Demand Context Inspector Drawer (overlay — never squeezes page layout) */}
      <AnimatePresence>
        {inspectorOpen && activeInspectorNode && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => {
                setInspectorOpen(false)
                setInspectorNode(null)
              }}
              className="fixed inset-0 bg-black/40 backdrop-blur-[2px] z-40"
            />
            <motion.aside
              initial={{ opacity: 0, x: 40 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 40 }}
              transition={{ duration: 0.22, ease: 'easeOut' }}
              className="fixed inset-y-0 right-0 w-96 max-w-[92vw] flex flex-col z-50 border-l border-white/10 shadow-2xl"
              style={{
                background: 'rgba(8, 12, 20, 0.96)',
                backdropFilter: 'blur(24px)',
              }}
            >
              <div className="flex items-center justify-between px-5 py-4 border-b border-white/10">
                <h3 className="font-semibold text-sm text-slate-200">Context Inspector</h3>
                <button
                  onClick={() => {
                    setInspectorOpen(false)
                    setInspectorNode(null)
                  }}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white bg-white/5"
                  aria-label="Close inspector"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto p-5 space-y-5">
                <div>
                  <h4 className="text-base font-bold text-white leading-snug mb-2 break-words">
                    {activeInspectorNode.title || activeInspectorNode.label || activeInspectorNode.id || 'Selected Entity'}
                  </h4>
                  <span className="inline-flex items-center rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider bg-blue-500/15 border border-blue-500/30 text-blue-300">
                    {activeInspectorNode.type || activeInspectorNode.group || 'Entity'}
                  </span>
                </div>

                <div className="space-y-2">
                  <h5 className="text-[11px] font-semibold flex items-center gap-1.5 text-slate-400 uppercase tracking-widest">
                    <Database className="w-3.5 h-3.5" /> Details
                  </h5>
                  <div className="rounded-xl p-4 text-xs break-words space-y-3 bg-black/30 border border-white/5">
                    {Object.entries(activeInspectorNode).map(([key, value]) => {
                      if (['id', 'type', 'title', 'label'].includes(key) || typeof value === 'object' || value === null || value === '') {
                        return null
                      }
                      return (
                        <div key={key} className="flex flex-col">
                          <span className="text-slate-500 text-[10px] uppercase tracking-wider mb-0.5">{key.replace(/_/g, ' ')}</span>
                          <span className="text-slate-200 leading-relaxed">{String(value)}</span>
                        </div>
                      )
                    })}
                  </div>
                </div>

                <button
                  onClick={handleFindRelated}
                  className="w-full btn-gradient inline-flex items-center justify-center rounded-xl text-sm font-semibold h-10 px-4 text-white"
                >
                  <Lightbulb className="w-4 h-4 mr-2" /> Explore Interdisciplinary Possibilities
                </button>
              </div>
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </div>
  )
}

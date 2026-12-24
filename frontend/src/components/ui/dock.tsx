import { createContext, useContext, useRef, type ReactNode } from 'react'
import { motion, useMotionValue, useReducedMotion, useSpring, useTransform, type MotionValue } from 'motion/react'
import { cn } from '@/lib/utils'

const PointerX = createContext<MotionValue<number> | null>(null)

/** Magic UI dock: icons swell as the pointer passes. Labels stay visible, so nobody has to guess an icon. */
export function Dock({ className, children }: { className?: string; children: ReactNode }) {
  const pointerX = useMotionValue(Infinity)
  return (
    <PointerX.Provider value={pointerX}>
      <div
        onPointerMove={(e) => e.pointerType === 'mouse' && pointerX.set(e.clientX)}
        onPointerLeave={() => pointerX.set(Infinity)}
        className={cn('flex items-end justify-center rounded-3xl border bg-card/85 p-1.5 shadow-[0_18px_60px_-12px_rgb(0_0_0/0.9)] backdrop-blur-xl', className)}
      >
        {children}
      </div>
    </PointerX.Provider>
  )
}

export function DockIcon({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLSpanElement>(null)
  const still = useReducedMotion()
  const resting = useMotionValue(Infinity)
  const pointerX = useContext(PointerX) ?? resting
  const target = useTransform(pointerX, (x) => {
    const box = ref.current?.getBoundingClientRect()
    if (!box || still || !Number.isFinite(x)) return 1
    const distance = Math.abs(x - box.x - box.width / 2)
    return 1 + 0.45 * Math.max(0, 1 - distance / 130)
  })
  const scale = useSpring(target, { mass: 0.1, stiffness: 160, damping: 14 })
  return <motion.span ref={ref} style={{ scale }} className="grid size-6 origin-bottom place-items-center">{children}</motion.span>
}

import { AnimatePresence, motion } from 'motion/react'
import { useApp } from '../store/app'
import { GlassPanel } from './GlassPanel'

export function Toasts() {
  const toasts = useApp((s) => s.toasts)
  return (
    <div className="pointer-events-none fixed bottom-4 left-1/2 z-50 flex w-[min(420px,calc(100%-1.5rem))] -translate-x-1/2 flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            className="pointer-events-auto"
          >
            <GlassPanel className="rounded-[16px] border border-white/45 px-3.5 py-2.5 text-[13px] text-foreground shadow-[0_8px_24px_rgba(21,26,23,0.1)]">
            {t.message}
            </GlassPanel>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}

import { Radio } from 'lucide-react'
import { motion } from 'motion/react'
import { useState } from 'react'
import type { ApiKey } from '../../types'
import { useApp } from '../../store/app'

export function ConnectionTest({ activeKeys }: { activeKeys: ApiKey[] }) {
  const testKeyConnection = useApp((s) => s.testKeyConnection)
  const toast = useApp((s) => s.toast)
  const [test, setTest] = useState<'idle' | 'run' | 'ok'>('idle')
  const [testMs, setTestMs] = useState<number | null>(null)

  return (
    <section className="rounded-[16px] border border-line bg-surface p-4">
      <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center">
        <button
          type="button"
          disabled={test === 'run'}
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-[12px] bg-primary px-4 text-[13px] font-medium text-primary-fg transition-opacity hover:opacity-90 disabled:opacity-70"
          onClick={() => {
            setTest('run')
            const key = activeKeys[0]
            if (!key) {
              setTest('idle')
              toast('No active key to test', 'warn')
              return
            }
            const started = performance.now()
            testKeyConnection(key.id)
              .then(() => {
                setTestMs(Math.max(1, Math.round(performance.now() - started)))
                setTest('ok')
                toast(`${key.name} connected`)
              })
              .catch(() => setTest('idle'))
          }}
        >
          <Radio className={`h-3.5 w-3.5 ${test === 'run' ? 'text-brand' : ''}`} />
          {test === 'run' ? 'Sniffing MCP endpoint…' : 'Test connection'}
        </button>
      </div>

      {test === 'ok' && (
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-3.5 flex items-center gap-2 rounded-[12px] border border-brand bg-brand-soft px-3.5 py-2.5 text-[13px] text-foreground"
        >
          <span className="h-2 w-2 rounded-full bg-brand" />
          <span>
            <strong className="font-medium">On the scent.</strong> {activeKeys[0]?.name ?? 'The agent'} verified access
            {testMs != null ? (
              <>
                {' '}
                in <span className="font-mono text-[12px]">{testMs}ms</span>
              </>
            ) : null}
            .
          </span>
        </motion.div>
      )}
    </section>
  )
}

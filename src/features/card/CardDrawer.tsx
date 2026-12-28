import { AnimatePresence, motion } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { openDependencies } from '../../lib/deps'
import { prettyKey } from '../../lib/format'
import { type Label } from '../../types'
import { useApp } from '../../store/app'
import { GlassPanel } from '../../components/GlassPanel'
import { AcceptanceList } from './AcceptanceList'
import { CardHeader, CardTabs } from './CardHeader'
import type { CardTab } from './cardTabs'
import { CardOverview } from './CardOverview'
import { CardThread, ThreadComposer } from './CardThread'
import { ContextTab } from './ContextTab'
import { useDrawerChrome } from './useDrawerChrome'

const NO_LABELS: Label[] = []

export function CardDrawer({
  cardId,
  focusReply = false,
  onClose,
}: {
  cardId: string | null
  focusReply?: boolean
  onClose: () => void
}) {
  const card = useApp((s) => s.cards.find((c) => c.id === cardId))
  const comments = useApp((s) => s.comments)
    .filter((c) => c.cardId === cardId)
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
  const actors = useApp((s) => s.actors)
  const patch = useApp((s) => s.patchCard)
  const moveCard = useApp((s) => s.moveCard)
  const claimCard = useApp((s) => s.claimCard)
  const removeCard = useApp((s) => s.removeCard)
  const toggleLabel = useApp((s) => s.toggleLabel)
  const boardLabels = useApp((s) => s.boards.find((b) => b.id === card?.boardId)?.labels ?? NO_LABELS)
  const toast = useApp((s) => s.toast)
  const allCards = useApp((s) => s.cards)
  const deps = useApp((s) => s.dependencies)
  const highlightId = useApp((s) => s.highlightCommentId)
  const setHighlight = useApp((s) => s.setHighlightComment)
  const highlight = highlightId && comments.some((c) => c.id === highlightId) ? highlightId : null

  const [copied, setCopied] = useState(false)
  const [tabState, setTabState] = useState<{ id: string | null; tab: CardTab } | null>(null)
  const tab: CardTab = tabState && tabState.id === cardId ? tabState.tab : focusReply || highlight ? 'thread' : 'overview'
  const openBlocker = card?.laneId !== 'done' && comments.some((c) => c.kind === 'blocker' && !c.resolvedAt)
  const replyRef = useRef<HTMLInputElement | null>(null)
  const highlightRef = useRef<HTMLDivElement | null>(null)
  const drawerRef = useRef<HTMLElement | null>(null)

  const close = useCallback(() => {
    setHighlight(null)
    onClose()
  }, [onClose, setHighlight])

  useDrawerChrome({ open: Boolean(card), drawerRef, onClose: close })

  useEffect(() => {
    if (highlight && tab === 'thread') highlightRef.current?.scrollIntoView({ block: 'center' })
  }, [highlight, tab])

  useEffect(() => {
    if (focusReply && card) {
      window.setTimeout(() => replyRef.current?.focus(), 180)
    }
  }, [focusReply, card])

  const agents = actors.filter((a) => a.kind === 'agent')
  const waitingOn = card ? openDependencies(deps, allCards, card.id) : []

  if (typeof document === 'undefined') return null

  return createPortal(
    <AnimatePresence>
      {card && (
        <div className="fixed inset-0 z-40 flex items-end justify-center md:items-center md:p-6">
          <motion.button
            type="button"
            tabIndex={-1}
            aria-label="Close card"
            className="absolute inset-0 bg-[#151a17]/14 backdrop-blur-[8px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={close}
          />
          <motion.aside
            ref={drawerRef}
            role="dialog"
            aria-modal="true"
            aria-label={`${prettyKey(card.key)} details`}
            className="relative flex h-[min(94svh,100%)] w-full max-w-[720px] flex-col md:h-[min(88svh,720px)]"
            initial={{ y: 48, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 32, opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <GlassPanel
              opaque
              modal
              className="flex h-full max-h-full min-h-0 w-full flex-col overflow-hidden rounded-t-[24px] bg-surface pb-[env(safe-area-inset-bottom)] md:rounded-[26px]"
            >
              <div className="flex justify-center pt-2 md:hidden" aria-hidden>
                <span className="h-1 w-10 rounded-full bg-line" />
              </div>
              <CardHeader
                card={card}
                onTitle={(title) => void patch(card.id, { title })}
                onDelete={() => {
                  if (!window.confirm(`Delete ${prettyKey(card.key)}? This cannot be undone.`)) return
                  void removeCard(card.id).then(close)
                }}
                onClose={close}
              />
              <CardTabs
                card={card}
                comments={comments}
                deps={deps}
                tab={tab}
                openBlocker={openBlocker}
                onTab={(next) => setTabState({ id: cardId, tab: next })}
              />

              <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4 md:px-6 md:py-5" role="tabpanel">
                {tab === 'overview' && (
                  <CardOverview
                    card={card}
                    agents={agents}
                    boardLabels={boardLabels}
                    waitingOn={waitingOn}
                    copied={copied}
                    onDescription={(description) => void patch(card.id, { description })}
                    onMove={(lane) => void moveCard(card.id, lane, 0)}
                    onClaim={(id) => void claimCard(card.id, id)}
                    onToggleLabel={(lb) => void toggleLabel(card.id, lb)}
                    onCopyBranch={() => {
                      void navigator.clipboard.writeText(card.branch ?? '')
                      setCopied(true)
                      toast('Branch copied')
                      window.setTimeout(() => setCopied(false), 1800)
                    }}
                    onPatch={(next) => void patch(card.id, next)}
                  />
                )}
                {tab === 'brief' && (
                  <AcceptanceList items={card.acceptance} onChange={(acceptance) => void patch(card.id, { acceptance })} />
                )}
                {tab === 'context' && <ContextTab card={card} />}
                {tab === 'thread' && (
                  <CardThread
                    card={card}
                    comments={comments}
                    actors={actors}
                    highlight={highlight}
                    highlightRef={highlightRef}
                    replyRef={replyRef}
                  />
                )}
              </div>

              {tab === 'thread' && <ThreadComposer cardId={card.id} />}
            </GlassPanel>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  )
}

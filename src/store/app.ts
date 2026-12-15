import { create } from 'zustand'
import { addComment, listBoardComments, resolveComment } from '../services/comments'
import { listEvents, subscribeEvents } from '../services/events'
import { archiveBoard as archiveBoardRequest, createBoard, deleteBoard as deleteBoardRequest, listBoards, updateBoard } from '../services/boards'
import { claimCard as claimCardApi, createCard, deleteCard as deleteCardRequest, listCards, moveCard as moveCardApi, updateCard } from '../services/cards'
import { createKey, listKeys, revokeKey, setKeyLabels, testKey } from '../services/keys'
import { getMe, listUsers, signInWithGoogle, signOutRequest } from '../services/users'
import { createModule, listModules } from '../services/modules'
import { addDependency, listDependencies, removeDependency } from '../services/dependencies'
import { listTechnologies } from '../services/technologies'
import { addPlanVersion, getPlan } from '../services/plans'
import { listActors } from '../services/actors'
import { ApiError } from '../services/api'
import { type Actor, type Board, type BoardBackground, type ApiKey, type StackItem, type User, type Card, type Comment, type Dependency, type Label, type LabelColor, type LaneId, type Module, type ModuleColor, type Plan, type TrailEvent, MODULE_COLOR_ORDER } from '../types'
import { dependencyError } from '../lib/deps'
import { stackKey } from '../lib/versions'

type Toast = { id: string; message: string; tone?: 'ok' | 'warn' }

type AppState = {
  ready: boolean
  boards: Board[]
  cards: Card[]
  comments: Comment[]
  modules: Module[]
  dependencies: Dependency[]
  events: TrailEvent[]
  actors: Actor[]
  plans: Record<string, Plan>
  users: User[]
  /** The signed-in user. `null` shows the sign-in screen. */
  user: User | null
  apiKeys: ApiKey[]
  /** The comment to highlight when a card is opened from the Trail. */
  highlightCommentId: string | null
  paletteOpen: boolean
  activityOpen: boolean
  focusedCardId: string | null
  toasts: Toast[]
  hydrate: () => Promise<void>
  signIn: () => Promise<void>
  signOut: () => Promise<void>
  /** The signed-in person's own actor id (what the server stamps on their changes). */
  meActorId: () => string | null
  /** Re-read one board from the server (cards, trail, keys, plan, ...). Calls close together share one read. */
  refreshBoard: (boardId: string) => void
  /** Follow one board's live trail (or none). Opening a board also re-reads it. */
  watchBoard: (boardId: string | null) => void
  setHighlightComment: (id: string | null) => void
  setPaletteOpen: (open: boolean) => void
  setActivityOpen: (open: boolean) => void
  setFocusedCard: (id: string | null) => void
  toast: (message: string, tone?: Toast['tone']) => void
  dismissToast: (id: string) => void
  addBoard: (name: string, background: BoardBackground, idempotencyKey?: string) => Promise<Board>
  patchBoard: (id: string, patch: Partial<Board>) => Promise<void>
  archiveBoard: (id: string, archived: boolean) => Promise<void>
  deleteBoard: (id: string) => Promise<void>
  addCard: (boardId: string, title: string, laneId?: LaneId) => Promise<Card>
  patchCard: (id: string, patch: Partial<Card>) => Promise<void>
  moveCard: (id: string, laneId: LaneId, index: number, reason?: string | null) => Promise<void>
  claimCard: (id: string, actorId: string | null) => Promise<void>
  removeCard: (id: string) => Promise<void>
  toggleLabel: (id: string, label: Label) => Promise<void>
  addModule: (boardId: string, name: string, color?: ModuleColor) => Promise<Module | null>
  setCardModule: (cardId: string, moduleId: string | null) => Promise<void>
  addCardDependency: (cardId: string, dependsOnCardId: string) => Promise<string | null>
  removeCardDependency: (cardId: string, dependsOnCardId: string) => Promise<void>
  addLabel: (boardId: string, name: string, color: LabelColor) => Promise<boolean>
  renameLabel: (boardId: string, labelId: string, name: string) => Promise<boolean>
  removeLabel: (boardId: string, labelId: string) => Promise<void>
  postComment: (cardId: string, body: string, kind: Comment['kind'], reason?: string | null) => Promise<Comment>
  resolveBlocker: (commentId: string) => Promise<void>
  savePlan: (boardId: string, markdown: string, hint: string, stack: StackItem[]) => Promise<number>
  editStackItem: (boardId: string, item: StackItem, name: string, why: string) => Promise<boolean>
  createApiKey: (boardId: string, input: { name: string; allLabels: boolean; labelIds: string[] }) => Promise<{ key: ApiKey; raw: string }>
  revokeApiKey: (id: string) => Promise<void>
  testKeyConnection: (id: string) => Promise<void>
  saveKeyLabels: (id: string, allLabels: boolean, labelIds: string[]) => Promise<void>
}

const swapById = <T extends { id: string }>(list: T[], item: T) => list.map((x) => (x.id === item.id ? item : x))
const refreshTimers = new Map<string, ReturnType<typeof setTimeout>>()
/** The one live stream, for the board being viewed. Browsers allow ~6 connections per host, so one per board would starve the app. */
let stream: { boardId: string; close: () => void } | null = null

export const useApp = create<AppState>((set, get) => {
  /** Re-reads everything one board shows. The server is the source of truth for cascades (blockers, labels, ...). */
  const reloadBoard = async (boardId: string) => {
    const [board, cards, modules, events, plan, apiKeys, dependencies, actors] = await Promise.all([
      listBoards().then((all) => all.find((b) => b.id === boardId) ?? null),
      listCards(boardId),
      listModules(boardId),
      listEvents(boardId),
      getPlan(boardId),
      listKeys(),
      listDependencies(),
      listActors(),
    ])
    const comments = await listBoardComments(boardId)
    const s = get()
    const oldIds = new Set(s.cards.filter((c) => c.boardId === boardId).map((c) => c.id))
    set({
      boards: board ? swapById(s.boards, board) : s.boards.filter((b) => b.id !== boardId),
      cards: [...s.cards.filter((c) => c.boardId !== boardId), ...cards],
      modules: [...s.modules.filter((m) => m.boardId !== boardId), ...modules],
      events: [...s.events.filter((e) => e.boardId !== boardId), ...events].sort((a, b) => b.at.localeCompare(a.at)),
      comments: [...s.comments.filter((c) => !oldIds.has(c.cardId)), ...comments],
      plans: { ...s.plans, [boardId]: plan },
      apiKeys,
      dependencies,
      actors,
    })
  }

  const refreshBoard = (boardId: string) => {
    clearTimeout(refreshTimers.get(boardId))
    refreshTimers.set(
      boardId,
      setTimeout(() => void reloadBoard(boardId).catch(() => {}), 120),
    )
  }

  return {
    ready: false,
    boards: [],
    cards: [],
    comments: [],
    modules: [],
    dependencies: [],
    events: [],
    actors: [],
    plans: {},
    users: [],
    user: null,
    apiKeys: [],
    highlightCommentId: null,
    paletteOpen: false,
    activityOpen: false,
    focusedCardId: null,
    toasts: [],

    hydrate: async () => {
      const user = await getMe()
      if (!user) {
        set({ ready: true, user: null })
        return
      }
      const [boards, actors] = await Promise.all([listBoards(), listActors()])
      const cardSets = await Promise.all(boards.map((b) => listCards(b.id)))
      const cards = cardSets.flat()
      const [commentSets, eventSets, moduleSets, planSets, dependencies, apiKeys, users] = await Promise.all([
        Promise.all(boards.map((b) => listBoardComments(b.id))),
        Promise.all(boards.map((b) => listEvents(b.id))),
        Promise.all(boards.map((b) => listModules(b.id))),
        Promise.all(boards.map((b) => getPlan(b.id))),
        listDependencies(),
        listKeys(),
        listUsers(),
      ])
      const plans: Record<string, Plan> = {}
      boards.forEach((b, i) => {
        plans[b.id] = planSets[i]
      })
      set({
        ready: true,
        user,
        boards,
        actors,
        cards,
        comments: commentSets.flat(),
        modules: moduleSets.flat(),
        dependencies,
        events: eventSets.flat().sort((a, b) => b.at.localeCompare(a.at)),
        plans,
        apiKeys,
        users,
      })
    },

    signIn: async () => signInWithGoogle(),

    signOut: async () => {
      await signOutRequest().catch(() => {})
      get().watchBoard(null)
      set({ user: null, boards: [], cards: [], comments: [], modules: [], dependencies: [], events: [], actors: [], plans: {}, apiKeys: [], users: [] })
    },

    meActorId: () => {
      const { actors, user } = get()
      return actors.find((a) => a.kind === 'human' && a.userId === user?.id)?.id ?? null
    },

    refreshBoard,

    watchBoard: (boardId) => {
      if (stream?.boardId === boardId) return
      stream?.close()
      stream = null
      if (!boardId) return
      // Anything another tab or an agent does shows up here without a reload.
      const close = subscribeEvents(boardId, (e) => {
        if (!get().events.some((x) => x.id === e.id)) set({ events: [e, ...get().events] })
        refreshBoard(boardId)
      })
      stream = { boardId, close }
      refreshBoard(boardId)
    },

    setHighlightComment: (id) => set({ highlightCommentId: id }),
    setPaletteOpen: (open) => set({ paletteOpen: open }),
    setActivityOpen: (open) => set({ activityOpen: open }),
    setFocusedCard: (id) => set({ focusedCardId: id }),
    dismissToast: (id) => set({ toasts: get().toasts.filter((t) => t.id !== id) }),
    toast: (message, tone = 'ok') => {
      const id = crypto.randomUUID()
      set({ toasts: [...get().toasts, { id, message, tone }] })
      setTimeout(() => get().dismissToast(id), 3200)
    },

    addBoard: async (name, background, idempotencyKey) => {
      const board = await createBoard(name, background, idempotencyKey)
      if (get().boards.some((b) => b.id === board.id)) return board
      set({ boards: [...get().boards, board], plans: { ...get().plans, [board.id]: { boardId: board.id, versions: [] } } })
      refreshBoard(board.id)
      return board
    },

    patchBoard: async (id, patch) => {
      const board = await updateBoard(id, patch)
      set({ boards: swapById(get().boards, board) })
      refreshBoard(id)
    },

    archiveBoard: async (id, archived) => {
      const board = await archiveBoardRequest(id, archived)
      set({ boards: swapById(get().boards, board) })
      refreshBoard(id)
    },

    deleteBoard: async (id) => {
      await deleteBoardRequest(id)
      const s = get()
      const gone = new Set(s.cards.filter((c) => c.boardId === id).map((c) => c.id))
      set({
        boards: s.boards.filter((b) => b.id !== id),
        cards: s.cards.filter((c) => c.boardId !== id),
        modules: s.modules.filter((m) => m.boardId !== id),
        events: s.events.filter((e) => e.boardId !== id),
        comments: s.comments.filter((c) => !gone.has(c.cardId)),
        apiKeys: s.apiKeys.filter((k) => k.boardId !== id),
      })
    },

    addCard: async (boardId, title, laneId = 'backlog') => {
      const labels = get().boards.find((b) => b.id === boardId)?.labels.filter((l) => l.name === 'dev') ?? []
      const card = await createCard(boardId, { title, laneId, labels })
      set({
        cards: [...get().cards, card],
        boards: get().boards.map((b) => (b.id === boardId ? { ...b, nextCardNumber: b.nextCardNumber + 1 } : b)),
      })
      refreshBoard(boardId)
      return card
    },

    patchCard: async (id, patch) => {
      const card = await updateCard(id, patch)
      set({ cards: swapById(get().cards, card) })
      refreshBoard(card.boardId)
    },

    toggleLabel: async (id, label) => {
      const card = get().cards.find((c) => c.id === id)
      if (!card) return
      const labels = card.labels.some((l) => l.id === label.id)
        ? card.labels.filter((l) => l.id !== label.id)
        : [...card.labels, label]
      await get().patchCard(id, { labels })
    },

    addModule: async (boardId, name, color) => {
      const clean = name.trim().replace(/\s+/g, ' ').slice(0, 32)
      if (!clean) return null
      const mine = get().modules.filter((m) => m.boardId === boardId)
      const existing = mine.find((m) => m.name.toLowerCase() === clean.toLowerCase())
      if (existing) return existing
      const mod = await createModule(boardId, clean, color ?? MODULE_COLOR_ORDER[mine.length % MODULE_COLOR_ORDER.length])
      set({ modules: [...get().modules, mod] })
      refreshBoard(boardId)
      return mod
    },

    setCardModule: async (cardId, moduleId) => {
      const card = get().cards.find((c) => c.id === cardId)
      if (!card || card.moduleId === moduleId) return
      await get().patchCard(cardId, { moduleId })
    },

    addCardDependency: async (cardId, dependsOnCardId) => {
      const { dependencies, cards } = get()
      const error = dependencyError(dependencies, cards, cardId, dependsOnCardId)
      if (error) return error
      try {
        const dep = await addDependency({ cardId, dependsOnCardId })
        set({ dependencies: [...get().dependencies.filter((d) => !(d.cardId === cardId && d.dependsOnCardId === dependsOnCardId)), dep] })
        const card = cards.find((c) => c.id === cardId)
        if (card) refreshBoard(card.boardId)
        return null
      } catch (e) {
        if (e instanceof ApiError) return e.message
        throw e
      }
    },

    removeCardDependency: async (cardId, dependsOnCardId) => {
      await removeDependency({ cardId, dependsOnCardId })
      set({
        dependencies: get().dependencies.filter((d) => !(d.cardId === cardId && d.dependsOnCardId === dependsOnCardId)),
      })
      const card = get().cards.find((c) => c.id === cardId)
      if (card) refreshBoard(card.boardId)
    },

    addLabel: async (boardId, name, color) => {
      const board = get().boards.find((b) => b.id === boardId)
      const clean = name.trim().toLowerCase().slice(0, 24)
      if (!board || !clean) return false
      if (board.labels.some((l) => l.name === clean)) {
        get().toast(`Label "${clean}" already exists`, 'warn')
        return false
      }
      // Label ids are global on the server, so they carry the board id.
      const slug = clean.replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || crypto.randomUUID().slice(0, 8)
      await get().patchBoard(boardId, { labels: [...board.labels, { id: `${boardId}-${slug}`, name: clean, color }] })
      return true
    },

    renameLabel: async (boardId, labelId, name) => {
      const board = get().boards.find((b) => b.id === boardId)
      const clean = name.trim().toLowerCase().slice(0, 24)
      if (!board || !clean) return false
      if (board.labels.some((l) => l.id !== labelId && l.name === clean)) {
        get().toast(`Label "${clean}" already exists`, 'warn')
        return false
      }
      await get().patchBoard(boardId, { labels: board.labels.map((l) => (l.id === labelId ? { ...l, name: clean } : l)) })
      return true
    },

    removeLabel: async (boardId, labelId) => {
      const board = get().boards.find((b) => b.id === boardId)
      if (!board) return
      // The server drops the label from every card and key scope in the same transaction.
      await get().patchBoard(boardId, { labels: board.labels.filter((l) => l.id !== labelId) })
    },

    moveCard: async (id, laneId, index, reason = null) => {
      const card = get().cards.find((c) => c.id === id)
      if (!card) return
      const updated = await moveCardApi(id, laneId, index, reason)
      set({ cards: swapById(get().cards, updated) })
      refreshBoard(card.boardId)
    },

    claimCard: async (id, actorId) => {
      const card = await claimCardApi(id, actorId)
      set({ cards: swapById(get().cards, card) })
      refreshBoard(card.boardId)
    },

    removeCard: async (id) => {
      const existing = get().cards.find((c) => c.id === id)
      await deleteCardRequest(id)
      if (!existing) return
      set({
        cards: get().cards.filter((c) => c.id !== id),
        comments: get().comments.filter((c) => c.cardId !== id),
        dependencies: get().dependencies.filter((d) => d.cardId !== id && d.dependsOnCardId !== id),
      })
      refreshBoard(existing.boardId)
    },

    postComment: async (cardId, body, kind, reason = null) => {
      const why = kind === 'decision' ? reason?.trim() || null : null
      const comment = await addComment(cardId, { body, kind, reason: why })
      set({ comments: [...get().comments, comment] })
      // A blocker on an In progress card moves it to Blocked; the server does that, so read it back.
      const card = get().cards.find((c) => c.id === cardId)
      if (card) refreshBoard(card.boardId)
      return comment
    },

    resolveBlocker: async (commentId) => {
      const comment = await resolveComment(commentId)
      set({ comments: swapById(get().comments, comment) })
      const card = get().cards.find((c) => c.id === comment.cardId)
      if (card) refreshBoard(card.boardId)
    },

    savePlan: async (boardId, markdown, hint, stack) => {
      const version = await addPlanVersion(boardId, markdown, hint, stack)
      set({ plans: { ...get().plans, [boardId]: await getPlan(boardId) } })
      refreshBoard(boardId)
      return version
    },

    editStackItem: async (boardId, item, name, why) => {
      const latest = get().plans[boardId]?.versions.at(-1)
      const clean = name.trim().replace(/\s+/g, ' ').slice(0, 40)
      if (!latest || !clean) return false
      const note = why.trim().slice(0, 140) || null
      const renamed = clean.toLowerCase() !== item.name.toLowerCase()
      const hit = renamed ? (await listTechnologies()).find((t) => t.name.toLowerCase() === clean.toLowerCase()) : undefined
      const next: StackItem = renamed
        ? { ...item, name: hit?.name ?? clean, category: hit?.category ?? item.category, catalogId: hit?.id ?? null, why: note }
        : { ...item, why: note }
      if (!renamed && (item.why ?? null) === note) return false
      if (renamed && latest.stack.some((s) => s.position !== item.position && stackKey(s) === stackKey(next))) {
        get().toast(`${next.name} is already in the stack`, 'warn')
        return false
      }
      const stack = latest.stack.map((s) => (s.position === item.position ? next : s))
      const hint = renamed ? `Stack: ${item.name} → ${next.name}` : `Stack: why for ${item.name}`
      await addPlanVersion(boardId, latest.markdown, hint, stack)
      set({ plans: { ...get().plans, [boardId]: await getPlan(boardId) } })
      refreshBoard(boardId)
      return true
    },

    createApiKey: async (boardId, input) => {
      const { key, actor, raw } = await createKey(boardId, input)
      set({ apiKeys: [...get().apiKeys, key], actors: [...get().actors, actor] })
      refreshBoard(boardId)
      return { key, raw }
    },

    revokeApiKey: async (id) => {
      const key = await revokeKey(id)
      set({ apiKeys: swapById(get().apiKeys, key) })
      refreshBoard(key.boardId)
    },

    testKeyConnection: async (id) => {
      const key = await testKey(id)
      set({ apiKeys: swapById(get().apiKeys, key) })
      refreshBoard(key.boardId)
    },

    saveKeyLabels: async (id, allLabels, labelIds) => {
      const key = await setKeyLabels(id, allLabels, labelIds)
      set({ apiKeys: swapById(get().apiKeys, key) })
    },
  }
})

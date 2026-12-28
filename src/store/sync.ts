import { listBoardComments } from '../services/comments'
import { listEvents } from '../services/events'
import { listBoards } from '../services/boards'
import { listCards } from '../services/cards'
import { listKeys } from '../services/keys'
import { getMe, listUsers } from '../services/users'
import { listModules } from '../services/modules'
import { listDependencies } from '../services/dependencies'
import { getPlan } from '../services/plans'
import { listActors } from '../services/actors'
import type { AppState } from './app'

const swapById = <T extends { id: string }>(list: T[], item: T) => list.map((x) => (x.id === item.id ? item : x))

export async function loadSession(): Promise<Partial<AppState>> {
  const user = await getMe()
  if (!user) return { ready: true, user: null }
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
  const plans: AppState['plans'] = {}
  boards.forEach((b, i) => {
    plans[b.id] = planSets[i]
  })
  return {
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
  }
}

/** Re-reads everything one board shows. The server is the source of truth for cascades (blockers, labels, ...). */
export async function loadBoard(boardId: string, current: AppState): Promise<Partial<AppState>> {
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
  const oldIds = new Set(current.cards.filter((c) => c.boardId === boardId).map((c) => c.id))
  return {
    boards: board ? swapById(current.boards, board) : current.boards.filter((b) => b.id !== boardId),
    cards: [...current.cards.filter((c) => c.boardId !== boardId), ...cards],
    modules: [...current.modules.filter((m) => m.boardId !== boardId), ...modules],
    events: [...current.events.filter((e) => e.boardId !== boardId), ...events].sort((a, b) => b.at.localeCompare(a.at)),
    comments: [...current.comments.filter((c) => !oldIds.has(c.cardId)), ...comments],
    plans: { ...current.plans, [boardId]: plan },
    apiKeys,
    dependencies,
    actors,
  }
}

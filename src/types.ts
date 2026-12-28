export type LaneId = 'backlog' | 'todo' | 'in_progress' | 'blocked' | 'review' | 'done'

export type ActorKind = 'human' | 'agent'

export type LabelColor = 'blue' | 'purple' | 'green' | 'orange' | 'red' | 'pink' | 'gray'

/** `light-dark()` follows the app's light or dark mode. */
export const LABEL_COLORS: Record<LabelColor, { bg: string; fg: string; dot: string }> = {
  blue: { bg: 'light-dark(#dce9f7, #1c3145)', fg: 'light-dark(#1d4e80, #a9d0f5)', dot: '#3f8fd6' },
  purple: { bg: 'light-dark(#ede2f5, #36243f)', fg: 'light-dark(#5b2a78, #dcb6ee)', dot: '#a85cc9' },
  green: { bg: 'light-dark(#dff2e8, #1a3a2c)', fg: 'light-dark(#0f5c40, #9adfc0)', dot: '#2fa070' },
  orange: { bg: 'light-dark(#fbe6d0, #42290f)', fg: 'light-dark(#7a3f08, #f3bd85)', dot: '#c06e16' },
  red: { bg: 'light-dark(#fae3e0, #46241f)', fg: 'light-dark(#8a241d, #f5b0a8)', dot: '#c0392b' },
  pink: { bg: 'light-dark(#f9e0ec, #42202f)', fg: 'light-dark(#8a2459, #f3b0cf)', dot: '#d0568f' },
  gray: { bg: 'light-dark(#e6e4dc, #2f3532)', fg: 'light-dark(#3f4642, #c3c9c2)', dot: '#7b817c' },
}

export type EventType =
  | 'plan_version'
  | 'card_created'
  | 'card_moved'
  | 'claimed'
  | 'unclaimed'
  | 'blocker'
  | 'decision'
  | 'branch_pushed'
  | 'comment'
  | 'locked_move'
  | 'connection_tested'
  | 'card_updated'
  | 'blocker_resolved'
  | 'board_updated'
  | 'card_deleted'

/** A person who signs in. Human actors point at one; agents do not. */
export type User = {
  id: string
  email: string
  name: string
  avatarUrl: string | null
}

export type Actor = {
  id: string
  name: string
  kind: ActorKind
  initials: string
  /** Set for humans, null for agents. */
  userId: string | null
}

export type ModuleColor = 'brand' | 'todo' | 'backlog' | 'progress' | 'review' | 'danger' | 'subtle'

/** Module colours reuse the theme's semantic tokens, so they follow the theme and never hard-code a hex. */
export const MODULE_COLORS: Record<ModuleColor, string> = {
  brand: 'var(--brand)',
  todo: 'var(--lane-todo)',
  backlog: 'var(--lane-backlog)',
  progress: 'var(--lane-in_progress)',
  review: 'var(--lane-review)',
  danger: 'var(--danger)',
  subtle: 'var(--subtle)',
}
export const MODULE_COLOR_ORDER = Object.keys(MODULE_COLORS) as ModuleColor[]

/** A part of the plan. Owned by a board; cards point at it by id. */
export type Module = {
  id: string
  boardId: string
  name: string
  color: ModuleColor
  order: number
}

/** card_dependencies: `cardId` waits on `dependsOnCardId`. */
export type Dependency = {
  cardId: string
  dependsOnCardId: string
}

export type CardLink = {
  id: string
  label: string
  url: string
}

export type Label = {
  id: string
  name: string
  color: LabelColor
}

/** One acceptance criterion. A checklist item that can be ticked, edited and reordered. */
export type AcceptanceItem = {
  id: string
  text: string
  order: number
  done: boolean
  /** Optional note left when the check was ticked, e.g. a partial verification. */
  note?: string | null
  /** 1-based check number. */
  n?: number
}

export type Card = {
  id: string
  key: string
  boardId: string
  laneId: LaneId
  title: string
  description: string
  acceptance: AcceptanceItem[]
  moduleId: string | null
  links: CardLink[]
  labels: Label[]
  claimedBy: string | null
  claimedAt: string | null
  branch: string | null
  /** The id of the plan section this card was created from (`<!-- sec:xxxx -->` in the plan). Set by agents. */
  planSectionId: string | null
  /** `${boardId}:${planSectionId}`. Makes agent card creation safe to repeat. */
  idempotencyKey: string | null
  /** Fractional, so a card dropped between two others takes the midpoint and nothing is renumbered. */
  position: number
  createdAt: string
  later: boolean
  ownerTask: boolean
  reviewNote: string | null
  reviewUrl: string | null
}

export type Comment = {
  id: string
  cardId: string
  actorId: string
  body: string
  createdAt: string
  kind: 'message' | 'blocker' | 'decision'
  pinned: boolean
  /** Decisions only: the one-line why. */
  reason: string | null
  /** Blockers only: set when someone marks it resolved. */
  resolvedAt: string | null
  resolvedBy: string | null
}

export type TrailEvent = {
  id: string
  boardId: string
  cardId: string | null
  actorId: string
  type: EventType
  at: string
  reason: string | null
  summary: string
  detail: string | null
  /** The comment this event is about, so the Trail can open the card on it. */
  commentId: string | null
  version?: number
}

export type Board = {
  id: string
  name: string
  /** Card keys are `${keyPrefix}-${n}`, e.g. SL-12. Unique per board. */
  keyPrefix: string
  background: string
  /** Theme used while this board is open. */
  themeId: string
  /** Background image behind glass chrome. Null when unset. */
  backgroundImage: string | null
  /** When true, agents apply plan and comment pings. When false, they ask first. */
  agentAutoPull: boolean
  gitRemote: string | null
  labels: Label[]
  ownerId: string
  /** The number the next card gets (SL-15). Never reused. */
  nextCardNumber: number
  createdAt: string
  /** When the board was archived. Null for an active board. */
  archivedAt: string | null
}

/** An entry in src/data/technologies.json. Read-only. */
export type CatalogTech = {
  id: string
  name: string
  category: string
  /** A lucide icon name or a simple-icons slug. Empty when there is no good match. */
  icon: string
}

/** One technology in a plan version's stack. Stored on the version, so history stays honest. */
export type StackItem = {
  position: number
  name: string
  category: string
  /** The catalog entry it came from, or null for a custom entry. */
  catalogId: string | null
  /** One line on why it was chosen. */
  why: string | null
}

export type PlanVersion = {
  version: number
  authorId: string
  stack: StackItem[]
  markdown: string
  hint: string
  createdAt: string
}

export type Plan = {
  boardId: string
  versions: PlanVersion[]
}

/** An API key for one agent on one board. The raw key is shown once, then only `sl_live_••••last4`. */
export type ApiKey = {
  id: string
  boardId: string
  /** The agent actor this key acts as, so the Trail shows which agent did what. */
  actorId: string
  name: string
  last4: string
  allLabels: boolean
  labelIds: string[]
  lastUsedAt: string | null
  revokedAt: string | null
  createdAt: string
}

/** What a key has already read: the last comment and the last plan version it has seen on a card. */
export type ReadCursor = {
  keyId: string
  cardId: string | null
  lastCommentId: string | null
  lastPlanVersion: number
}

export type AgentNotifications = {
  /** Unread comments on the card this key has claimed. */
  comments: Comment[]
  /** A newer plan version exists than the one this key last saw. */
  plan_updated: boolean
  updates?: boolean
}

export type AgentChanges = {
  rule_set?: 'updated'
  plan?: 'updated'
  since_version: number
  rule_set_version?: number
  rule_set_hint?: string
}

/** Every agent-facing service function returns this. `notifications` is left out when there is nothing to say. */
export type AgentResult<T> = {
  data: T
  notifications?: AgentNotifications
  changes?: AgentChanges
}

export const LANES: { id: LaneId; name: string }[] = [
  { id: 'backlog', name: 'Backlog' },
  { id: 'todo', name: 'To do' },
  { id: 'in_progress', name: 'In progress' },
  { id: 'blocked', name: 'Blocked' },
  { id: 'review', name: 'Review' },
  { id: 'done', name: 'Done' },
]

export const BOARD_BACKGROUNDS = [
  'warm',
  'mint',
  'dusk',
  'paper',
  'peach',
] as const

export type BoardBackground = (typeof BOARD_BACKGROUNDS)[number]

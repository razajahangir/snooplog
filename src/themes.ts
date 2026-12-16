import { createContext, createElement, useContext, useEffect, type ReactNode } from 'react'

export type ThemeMode = 'light' | 'dark'

export type ThemeTokens = {
  background: string
  foreground: string
  muted: string
  subtle: string
  panel: string
  surface: string
  hover: string
  line: string
  accent: string
  primary: string
  'primary-fg': string
  brand: string
  'brand-fg': string
  danger: string
  'brand-soft': string
  'danger-soft': string
  bubble: string
  code: string
  scroll: string
  'lane-backlog': string
  'lane-todo': string
  'lane-in_progress': string
  'lane-blocked': string
  'lane-review': string
  'lane-done': string
}

export type Theme = {
  id: string
  name: string
  mode: ThemeMode
  blurb: string
  image?: boolean
  tokens: ThemeTokens
}

/** One look until themes come back one by one. Warm paper + mint, shared by glass and fields. */
export const defaultTheme: Theme = {
  id: 'paper-mint',
  name: 'Paper Mint',
  mode: 'light',
  blurb: 'Warm paper, glass chrome.',
  image: true,
  tokens: {
    background: '#f3efe4',
    foreground: '#151a17',
    muted: '#3f4642',
    subtle: '#5c635e',
    panel: '#f7f3ea',
    surface: '#faf7f0',
    hover: '#ebe5d6',
    line: '#d2cbb8',
    accent: '#151a17',
    primary: '#151a17',
    'primary-fg': '#faf7f0',
    brand: '#127a55',
    'brand-fg': '#ffffff',
    'brand-soft': '#d8efe4',
    danger: '#b3322a',
    'danger-soft': '#fae3e0',
    bubble: '#efe9dc',
    code: '#efe9dc',
    scroll: '#b5ae9c',
    'lane-backlog': '#7a70d1',
    'lane-todo': '#3f8fd6',
    'lane-in_progress': '#d9822b',
    'lane-blocked': '#c0392b',
    'lane-review': '#a85cc9',
    'lane-done': '#2fa070',
  },
}

export const themes: Theme[] = [defaultTheme]
export const THEME_STORAGE_KEY = 'theme'
export const defaultThemeId = defaultTheme.id

export function getTheme(_id?: string | null): Theme {
  return defaultTheme
}

const BOARD_SCRIM =
  'linear-gradient(165deg, color-mix(in srgb, white 18%, transparent), color-mix(in srgb, var(--background) 12%, transparent) 50%, transparent)'
const DEFAULT_WASH =
  'radial-gradient(90% 70% at 12% 38%, #c9b8a0 0%, transparent 62%), radial-gradient(70% 55% at 88% 18%, #f0e1c4 0%, transparent 58%), radial-gradient(80% 50% at 72% 92%, #8fa093 0%, transparent 60%), linear-gradient(165deg, #d9d2c6 0%, #c5cdc8 48%, #b7c0b4 100%)'

export function applyTheme(theme: Theme = defaultTheme) {
  const root = document.documentElement
  root.setAttribute('data-theme', theme.id)
  root.setAttribute('data-mode', theme.mode)
  for (const [key, value] of Object.entries(theme.tokens)) {
    root.style.setProperty(`--${key}`, value)
  }
  root.style.setProperty(
    '--panel',
    `color-mix(in srgb, ${theme.tokens.panel} 42%, transparent)`,
  )
  root.style.setProperty('--glass-tint', 'color-mix(in srgb, white 24%, transparent)')
  root.style.setProperty('--glass-modal-tint', 'color-mix(in srgb, white 56%, transparent)')
  if (!root.style.getPropertyValue('--board-image')) {
    root.style.setProperty('--board-image', DEFAULT_WASH)
    root.style.setProperty('--board-scrim', 'none')
  }
}

/** Always the default look. A board photo sits under the glass when set. */
export function applyBoardChrome(theme: Theme, image: string | null) {
  applyTheme(defaultTheme)
  const root = document.documentElement
  const show = Boolean(image)
  root.style.setProperty('--board-image', show ? `url("${image}")` : DEFAULT_WASH)
  root.style.setProperty('--board-scrim', show ? BOARD_SCRIM : 'none')
  void theme
}

type ThemeContextValue = {
  theme: Theme
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

export function ThemeProvider({ children }: { children: ReactNode }) {
  useEffect(() => {
    if (document.documentElement.dataset.boardChrome === '1') return
    applyTheme(defaultTheme)
  }, [])

  return createElement(ThemeContext.Provider, { value: { theme: defaultTheme } }, children)
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider')
  return ctx
}

if (typeof document !== 'undefined') applyTheme(defaultTheme)

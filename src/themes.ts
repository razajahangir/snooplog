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
    code: '#e4ddd0',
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

/** Light photos keep their color. Dark ones get a stronger paper veil so ink still clears. */
const LIGHT_SCRIM =
  'linear-gradient(180deg, color-mix(in srgb, var(--background) 46%, transparent), color-mix(in srgb, var(--background) 32%, transparent))'
const DARK_SCRIM =
  'linear-gradient(180deg, color-mix(in srgb, var(--background) 68%, transparent), color-mix(in srgb, var(--background) 58%, transparent))'
const BOARD_WASH: Record<string, string> = {
  warm: '#efe6d2',
  mint: '#d6eee2',
  dusk: '#dcd8f3',
  paper: '#e9e6db',
  peach: '#f6dcc3',
}
const DEFAULT_WASH =
  'radial-gradient(90% 70% at 12% 38%, #c9b8a0 0%, transparent 62%), radial-gradient(70% 55% at 88% 18%, #f0e1c4 0%, transparent 58%), radial-gradient(80% 50% at 72% 92%, #8fa093 0%, transparent 60%), linear-gradient(165deg, #d9d2c6 0%, #c5cdc8 48%, #b7c0b4 100%)'

/** Warm is the default board color, so it keeps the signature wash. Other picks tint that wash. */
function washFor(id: string | null | undefined) {
  const color = id && id !== 'warm' ? BOARD_WASH[id] : undefined
  if (!color) return DEFAULT_WASH
  return `radial-gradient(80% 62% at 14% 0%, ${color} 0%, transparent 58%), ${DEFAULT_WASH}`
}

let photoSample = 0

function sampleLuminance(src: string) {
  return new Promise<number>((resolve) => {
    const img = new Image()
    img.onload = () => {
      const canvas = document.createElement('canvas')
      canvas.width = 16
      canvas.height = 16
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      if (!ctx) {
        resolve(0)
        return
      }
      ctx.drawImage(img, 0, 0, 16, 16)
      try {
        const data = ctx.getImageData(0, 0, 16, 16).data
        let sum = 0
        const n = data.length / 4
        for (let i = 0; i < data.length; i += 4) {
          sum += 0.2126 * (data[i] / 255) + 0.7152 * (data[i + 1] / 255) + 0.0722 * (data[i + 2] / 255)
        }
        resolve(n ? sum / n : 1)
      } catch {
        resolve(0)
      }
    }
    img.onerror = () => resolve(0)
    img.src = src
  })
}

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

/** Always the default look. A chosen wash tints the page. A dark photo firms up the scrim and the chrome. */
export function applyBoardChrome(theme: Theme, image: string | null, wash?: string | null) {
  applyTheme(defaultTheme)
  const root = document.documentElement
  const show = Boolean(image)
  const sample = ++photoSample
  root.style.setProperty('--board-image', show ? `url("${image}")` : washFor(wash))
  delete root.dataset.boardPhoto
  if (!show || !image) {
    root.style.setProperty('--board-scrim', 'none')
    return
  }
  // Assume a dark photo until the sample comes back, so ink is never flashed on black.
  root.dataset.boardPhoto = 'dark'
  root.style.setProperty('--board-scrim', DARK_SCRIM)
  void sampleLuminance(image).then((lum) => {
    if (sample !== photoSample) return
    if (lum >= 0.45) {
      root.dataset.boardPhoto = 'light'
      root.style.setProperty('--board-scrim', LIGHT_SCRIM)
    }
  })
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

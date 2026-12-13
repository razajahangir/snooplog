import {
  createContext,
  createElement,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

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
  /** One line under the name in the picker. */
  blurb: string
  /** Paper themes can take a background image. */
  image?: boolean
  tokens: ThemeTokens
}

const lightLanes = {
  'lane-backlog': '#7a70d1',
  'lane-todo': '#3f8fd6',
  'lane-in_progress': '#d9822b',
  'lane-blocked': '#c0392b',
  'lane-review': '#a85cc9',
  'lane-done': '#2fa070',
} satisfies Partial<ThemeTokens>

const darkLanes = {
  'lane-backlog': '#b3a6f2',
  'lane-todo': '#8ec0f5',
  'lane-in_progress': '#f0b36a',
  'lane-blocked': '#f09a92',
  'lane-review': '#e0b0ee',
  'lane-done': '#7dcea0',
} satisfies Partial<ThemeTokens>

export const themes: Theme[] = [
  {
    id: 'paper-mint',
    name: 'Paper Mint',
    mode: 'light',
    blurb: 'Warm paper. Takes a background image.',
    image: true,
    tokens: {
      background: '#f7f5ef',
      foreground: '#151a17',
      muted: '#3f4642',
      subtle: '#5c635e',
      panel: '#fbfaf6',
      surface: '#ffffff',
      hover: '#ecebe3',
      line: '#c9c7bc',
      accent: '#151a17',
      primary: '#151a17',
      'primary-fg': '#faf8f3',
      brand: '#127a55',
      'brand-fg': '#ffffff',
      'brand-soft': '#dff2e8',
      danger: '#b3322a',
      'danger-soft': '#fae3e0',
      bubble: '#eeece3',
      code: '#eeece3',
      scroll: '#aaa89d',
      ...lightLanes,
    },
  },
  {
    id: 'ledger',
    name: 'Ledger',
    mode: 'light',
    blurb: 'Cool daylight and blue ink.',
    tokens: {
      background: '#f3f6f8',
      foreground: '#1a2330',
      muted: '#3d4a5c',
      subtle: '#5c6b7d',
      panel: '#fbfcfd',
      surface: '#ffffff',
      hover: '#e6eef3',
      line: '#c5d0db',
      accent: '#1a2330',
      primary: '#1a2330',
      'primary-fg': '#f7f9fb',
      brand: '#1d6b8a',
      'brand-fg': '#ffffff',
      'brand-soft': '#d7eef5',
      danger: '#b42318',
      'danger-soft': '#fde8e6',
      bubble: '#e7eef3',
      code: '#e7eef3',
      scroll: '#9aabba',
      ...lightLanes,
    },
  },
  {
    id: 'clay',
    name: 'Clay',
    mode: 'light',
    blurb: 'Fired clay, dark ink.',
    tokens: {
      background: '#f6f1ea',
      foreground: '#2a211c',
      muted: '#5c4e45',
      subtle: '#7a6a60',
      panel: '#fbf8f4',
      surface: '#ffffff',
      hover: '#efe6dc',
      line: '#d9cdc0',
      accent: '#2a211c',
      primary: '#2a211c',
      'primary-fg': '#faf6f1',
      brand: '#a65d32',
      'brand-fg': '#ffffff',
      'brand-soft': '#f6e4d6',
      danger: '#a33b32',
      'danger-soft': '#f8e4e0',
      bubble: '#efe6dc',
      code: '#efe6dc',
      scroll: '#b5a496',
      ...lightLanes,
    },
  },
  {
    id: 'lamp',
    name: 'Lamp',
    mode: 'dark',
    blurb: 'A warm lamp on a dark desk.',
    tokens: {
      background: '#1c1916',
      foreground: '#f3ece4',
      muted: '#cfc3b6',
      subtle: '#a8988a',
      panel: '#24201c',
      surface: '#2c2723',
      hover: '#3a342e',
      line: '#4e463e',
      accent: '#f3ece4',
      primary: '#f3ece4',
      'primary-fg': '#1c1916',
      brand: '#3dbe8a',
      'brand-fg': '#06281a',
      'brand-soft': '#1a3d30',
      danger: '#f0b0a8',
      'danger-soft': '#3d2624',
      bubble: '#342e29',
      code: '#342e29',
      scroll: '#6e655c',
      ...darkLanes,
    },
  },
  {
    id: 'ink',
    name: 'Ink',
    mode: 'dark',
    blurb: 'Night ink on cold paper.',
    tokens: {
      background: '#12161c',
      foreground: '#e7eef6',
      muted: '#c5d0dc',
      subtle: '#9aabbd',
      panel: '#181e26',
      surface: '#1e2630',
      hover: '#2a3442',
      line: '#3d4b5c',
      accent: '#e7eef6',
      primary: '#e7eef6',
      'primary-fg': '#12161c',
      brand: '#7eb6f0',
      'brand-fg': '#041422',
      'brand-soft': '#1a3348',
      danger: '#ffb4ab',
      'danger-soft': '#3d2626',
      bubble: '#243040',
      code: '#243040',
      scroll: '#5e6d7e',
      ...darkLanes,
    },
  },
  {
    id: 'pine',
    name: 'Pine',
    mode: 'dark',
    blurb: 'Dark pine, pale moss.',
    tokens: {
      background: '#121916',
      foreground: '#e7f2ec',
      muted: '#c2d4c9',
      subtle: '#97b0a3',
      panel: '#18211c',
      surface: '#1e2923',
      hover: '#2a3830',
      line: '#3e5248',
      accent: '#e7f2ec',
      primary: '#e7f2ec',
      'primary-fg': '#121916',
      brand: '#7dcea0',
      'brand-fg': '#062014',
      'brand-soft': '#1c3a2c',
      danger: '#f0b0a8',
      'danger-soft': '#3a2624',
      bubble: '#24302a',
      code: '#24302a',
      scroll: '#5e7268',
      ...darkLanes,
    },
  },
]

export const THEME_STORAGE_KEY = 'theme'
export const defaultThemeId = 'paper-mint'

export function getTheme(id: string | null): Theme {
  return themes.find((t) => t.id === id) ?? themes[0]
}

export function applyTheme(theme: Theme) {
  const root = document.documentElement
  root.setAttribute('data-theme', theme.id)
  root.setAttribute('data-mode', theme.mode)
  for (const [key, value] of Object.entries(theme.tokens)) {
    root.style.setProperty(`--${key}`, value)
  }
}

const BOARD_SCRIM =
  'linear-gradient(color-mix(in srgb, var(--background) 36%, transparent), color-mix(in srgb, var(--background) 36%, transparent))'

/** Theme for the open board, plus a paper-theme background image when that theme allows one. */
export function applyBoardChrome(theme: Theme, image: string | null) {
  applyTheme(theme)
  const root = document.documentElement
  const show = Boolean(theme.image && image)
  root.style.setProperty('--board-image', show ? `url("${image}")` : 'none')
  root.style.setProperty('--board-scrim', show ? BOARD_SCRIM : 'none')
}

type ThemeContextValue = {
  theme: Theme
  setThemeId: (id: string) => void
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [themeId, setThemeId] = useState(
    () => localStorage.getItem(THEME_STORAGE_KEY) ?? defaultThemeId,
  )
  const theme = useMemo(() => getTheme(themeId), [themeId])

  useEffect(() => {
    localStorage.setItem(THEME_STORAGE_KEY, theme.id)
    // A board can own the chrome. Its layout effect sets this before paint.
    if (document.documentElement.dataset.boardChrome === '1') return
    applyTheme(theme)
  }, [theme])

  return createElement(
    ThemeContext.Provider,
    { value: { theme, setThemeId } },
    children,
  )
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider')
  return ctx
}

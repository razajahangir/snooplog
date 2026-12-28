import { create } from 'zustand'

export type ThemeMode = 'light' | 'dark'

/** The boot script in index.html reads the same key, so the first paint is already in the right mode. */
const STORAGE_KEY = 'snooplog.theme'
const darkQuery = window.matchMedia('(prefers-color-scheme: dark)')

function savedMode(): ThemeMode | null {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    return saved === 'light' || saved === 'dark' ? saved : null
  } catch {
    return null
  }
}

/** The mode picked in the app wins. Until one is picked, follow the device. */
function currentMode(): ThemeMode {
  return savedMode() ?? (darkQuery.matches ? 'dark' : 'light')
}

type ThemeState = {
  mode: ThemeMode
  setMode: (mode: ThemeMode) => void
}

/** Light or dark for the whole app, on every board. The colors live in index.css under `data-mode`. */
export const useTheme = create<ThemeState>((set) => ({
  mode: currentMode(),
  setMode: (mode) => {
    try {
      localStorage.setItem(STORAGE_KEY, mode)
    } catch {
      // ignore storage errors
    }
    set({ mode })
  },
}))

function paintMode(mode: ThemeMode) {
  document.documentElement.dataset.mode = mode
}

paintMode(useTheme.getState().mode)
useTheme.subscribe((s) => paintMode(s.mode))

// Follow the device until a mode is picked, and keep other open tabs in step.
darkQuery.addEventListener('change', () => {
  if (!savedMode()) useTheme.setState({ mode: currentMode() })
})
window.addEventListener('storage', (e) => {
  if (e.key === STORAGE_KEY || e.key === null) useTheme.setState({ mode: currentMode() })
})

let photoSample = 0

/** Average brightness of a photo from 0 to 1, or null when it cannot be read. */
function sampleLuminance(src: string) {
  return new Promise<number | null>((resolve) => {
    const img = new Image()
    img.onload = () => {
      const canvas = document.createElement('canvas')
      canvas.width = 16
      canvas.height = 16
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      if (!ctx) {
        resolve(null)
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
        resolve(n ? sum / n : null)
      } catch {
        resolve(null)
      }
    }
    img.onerror = () => resolve(null)
    img.src = src
  })
}

/**
 * A board's chosen color tints the page and its photo sits behind it, in both modes.
 * `data-board-photo` says how bright the photo is; index.css picks the veil that keeps text readable.
 */
export function applyBoardChrome(image: string | null, wash?: string | null) {
  const root = document.documentElement
  const sample = ++photoSample
  root.style.setProperty('--board-wash', wash ? `var(--wash-${wash}, var(--background))` : 'var(--background)')
  root.style.setProperty('--board-image', image ? `url("${image}")` : 'none')
  if (!image) {
    delete root.dataset.boardPhoto
    return
  }
  // The strong veil stays on until the sample comes back, so text is never flashed on a clashing photo.
  root.dataset.boardPhoto = 'pending'
  void sampleLuminance(image).then((lum) => {
    if (sample !== photoSample || lum === null) return
    root.dataset.boardPhoto = lum >= 0.45 ? 'light' : 'dark'
  })
}

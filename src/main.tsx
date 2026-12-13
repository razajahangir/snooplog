import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { ApiError } from './services/api'
import { useApp } from './store/app'

// A failed request (a rule the server enforces, a lost connection) becomes a toast instead of a silent console error.
window.addEventListener('unhandledrejection', (e) => {
  if (e.reason instanceof ApiError) {
    e.preventDefault()
    useApp.getState().toast(e.reason.message, 'warn')
  }
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

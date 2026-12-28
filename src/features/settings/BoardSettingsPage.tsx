import { Navigate, useParams, useSearchParams } from 'react-router-dom'

const LEGACY_TABS: Record<string, string> = {
  general: '',
  workflow: '',
  board: '',
  agent: 'agent',
  rules: 'rules',
  danger: 'danger',
}

/** Old /board settings URLs land on the unified Settings page. */
export function BoardSettingsPage() {
  const { boardId = '' } = useParams()
  const [params] = useSearchParams()
  const mapped = LEGACY_TABS[params.get('tab') ?? ''] ?? ''
  const search = mapped ? `?tab=${mapped}` : ''
  return <Navigate to={`/b/${boardId}/settings${search}`} replace />
}

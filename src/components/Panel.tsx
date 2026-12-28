import type { HTMLAttributes } from 'react'

/** A solid surface that floats above the page: menus, toasts, dialogs. `modal` lifts it higher. */
export function Panel({ className = '', modal = false, ...rest }: HTMLAttributes<HTMLDivElement> & { modal?: boolean }) {
  return <div className={`panel ${modal ? 'panel-modal' : ''} ${className}`} {...rest} />
}

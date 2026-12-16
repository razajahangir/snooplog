import { useId } from 'react'
import { brand } from '../brand'

export function LogoMark({ className = 'h-7 w-7', animate = true }: { className?: string; animate?: boolean }) {
  const uid = useId().replace(/:/g, '')
  const bgId = `${uid}-bg`
  const auraId = `${uid}-aura`
  const rimId = `${uid}-rim`
  const furId = `${uid}-fur`
  const blushId = `${uid}-blush`

  return (
    <span
      className={`inline-grid shrink-0 place-items-center ${
        animate
          ? 'group/logo transition-transform duration-200 hover:scale-[1.03] motion-reduce:transition-none'
          : ''
      } ${className}`}
    >
      <svg
        viewBox="0 0 32 32"
        className="h-full w-full drop-shadow-[0_1px_3px_rgb(0_0_0/0.18)]"
        aria-hidden
      >
        <defs>
          <linearGradient id={bgId} x1="4" y1="2" x2="28" y2="30" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--mark-tile-0)" />
            <stop offset="100%" stopColor="var(--mark-tile-1)" />
          </linearGradient>
          <radialGradient id={auraId} cx="64%" cy="40%" r="58%">
            <stop offset="0%" stopColor="var(--mark-accent)" stopOpacity="0.28" />
            <stop offset="65%" stopColor="var(--mark-accent)" stopOpacity="0.05" />
            <stop offset="100%" stopColor="var(--mark-accent)" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={rimId} x1="16" y1="0" x2="16" y2="32" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--mark-rim)" stopOpacity="0.22" />
            <stop offset="55%" stopColor="var(--mark-rim)" stopOpacity="0.06" />
            <stop offset="100%" stopColor="var(--mark-accent)" stopOpacity="0.24" />
          </linearGradient>
          <radialGradient id={furId} cx="38%" cy="32%" r="70%">
            <stop offset="0%" stopColor="var(--mark-fur-0)" />
            <stop offset="100%" stopColor="var(--mark-fur-1)" />
          </radialGradient>
          <radialGradient id={blushId} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--mark-accent)" stopOpacity="var(--mark-blush)" />
            <stop offset="100%" stopColor="var(--mark-accent)" stopOpacity="0" />
          </radialGradient>
        </defs>

        <rect x="0.5" y="0.5" width="31" height="31" rx="8.5" fill={`url(#${bgId})`} />
        <rect x="0.5" y="0.5" width="31" height="31" rx="8.5" fill={`url(#${auraId})`} />
        <rect x="0.5" y="0.5" width="31" height="31" rx="8.5" fill="none" stroke={`url(#${rimId})`} strokeWidth="1" />

        {/* Floppy ears */}
        <ellipse
          cx="7.2"
          cy="16.4"
          rx="3.6"
          ry="5.4"
          fill={`url(#${furId})`}
          className="origin-[7.2px_12px] transition-transform duration-200 group-hover/logo:-rotate-6 motion-reduce:transform-none"
        />
        <ellipse
          cx="24.8"
          cy="16.4"
          rx="3.6"
          ry="5.4"
          fill={`url(#${furId})`}
          className="origin-[24.8px_12px] transition-transform duration-200 group-hover/logo:rotate-6 motion-reduce:transform-none"
        />
        <ellipse cx="7.2" cy="17.2" rx="2.1" ry="3.4" fill="var(--mark-accent)" fillOpacity="var(--mark-ear)" />
        <ellipse cx="24.8" cy="17.2" rx="2.1" ry="3.4" fill="var(--mark-accent)" fillOpacity="var(--mark-ear)" />

        {/* Round white head */}
        <ellipse cx="16" cy="15.6" rx="8.2" ry="7.6" fill={`url(#${furId})`} />

        {/* Soft blush */}
        <ellipse cx="10.4" cy="17.6" rx="1.7" ry="1.1" fill={`url(#${blushId})`} />
        <ellipse cx="21.6" cy="17.6" rx="1.7" ry="1.1" fill={`url(#${blushId})`} />

        {/* Cute snooping eyes */}
        <ellipse cx="12.4" cy="14.4" rx="1.55" ry="1.85" fill="var(--mark-ink)" />
        <ellipse cx="19.6" cy="14.4" rx="1.55" ry="1.85" fill="var(--mark-ink)" />
        <circle
          cx="12.85"
          cy="13.85"
          r="0.55"
          fill="var(--mark-shine)"
          className="transition-transform duration-200 group-hover/logo:translate-y-[0.35px] motion-reduce:transform-none"
        />
        <circle
          cx="20.05"
          cy="13.85"
          r="0.55"
          fill="var(--mark-shine)"
          className="transition-transform duration-200 group-hover/logo:translate-y-[0.35px] motion-reduce:transform-none"
        />

        {/* Snout + nose */}
        <ellipse cx="16" cy="18.4" rx="3.4" ry="2.55" fill="var(--mark-fur-0)" />
        <ellipse cx="16" cy="18.4" rx="3.4" ry="2.55" fill="var(--mark-accent)" fillOpacity="var(--mark-snout)" />
        <ellipse cx="16" cy="17.35" rx="1.55" ry="1.15" fill="var(--mark-ink)" />
        <ellipse cx="15.55" cy="16.95" rx="0.45" ry="0.3" fill="var(--mark-shine)" fillOpacity="0.55" />

        {/* Tiny smile */}
        <path
          d="M14.2 19.35c.9.85 2.7.85 3.6 0"
          fill="none"
          stroke="var(--mark-ink)"
          strokeWidth="0.85"
          strokeLinecap="round"
        />
      </svg>
    </span>
  )
}

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <LogoMark className="h-7 w-7" />
      {!compact && <span className="wordmark">{brand.name}</span>}
    </span>
  )
}

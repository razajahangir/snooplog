import { LogoMark } from './Logo'

const PRINTS = 8

/** Full-screen loader: paw prints walk in a circle around the logo. */
export function Loader() {
  return (
    <main className="grid min-h-dvh place-items-center bg-canvas">
      <div role="status" className="paw-loader relative grid h-32 w-32 place-items-center">
        <span className="sr-only">Loading</span>
        <LogoMark animate={false} className="h-11 w-11" />
        <svg viewBox="-64 -64 128 128" className="absolute inset-0 h-full w-full fill-brand" aria-hidden>
          {Array.from({ length: PRINTS }, (_, i) => (
            // Every other print sits a little further out, like left and right feet.
            <g key={i} transform={`rotate(${(360 / PRINTS) * i}) translate(0 ${i % 2 ? -44 : -52}) rotate(90) scale(0.5)`}>
              <g className="paw-print" style={{ animationDelay: `${i * 0.2}s` }}>
                <ellipse cy="5" rx="9" ry="7.5" />
                <ellipse cx="-11" cy="-5" rx="3.6" ry="5" transform="rotate(-24 -11 -5)" />
                <ellipse cx="-4" cy="-11" rx="3.6" ry="5.2" transform="rotate(-8 -4 -11)" />
                <ellipse cx="4" cy="-11" rx="3.6" ry="5.2" transform="rotate(8 4 -11)" />
                <ellipse cx="11" cy="-5" rx="3.6" ry="5" transform="rotate(24 11 -5)" />
              </g>
            </g>
          ))}
        </svg>
      </div>
    </main>
  )
}

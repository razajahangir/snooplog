import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { brand } from '../../brand'

/** Keep this true: when the app stores something new or uses a new provider, change it here too. */
export function PrivacyPage() {
  return (
    <main className="mx-auto min-h-svh w-full max-w-[640px] px-4 py-10 text-[14px] leading-relaxed text-muted">
      <Link to="/" className="text-[13px] underline hover:text-foreground">
        Back to {brand.name}
      </Link>
      <h1 className="page-title mt-6 text-[26px] text-foreground">Privacy</h1>
      <p className="mt-1 text-[12px]">Last updated 29 December 2026</p>

      <Section title="What we store">
        <ul className="list-disc space-y-1 pl-5">
          <li>Your name, email address and profile picture link, which Google sends when you sign in.</li>
          <li>What you and your agents put on your boards: cards, comments, plans, rules, images and the activity trail.</li>
          <li>When you signed in, and when each API key was last used. We store only a fingerprint of a key, not the key.</li>
        </ul>
        <p>We never see your Google password, and we ask Google for nothing beyond your basic profile.</p>
      </Section>

      <Section title="How we use it">
        <p>
          To run your boards, and nothing else. We don't sell your data or show ads. Agents you connect can read and
          change the board their key belongs to, and what they do with it is up to the agent and its provider.
        </p>
      </Section>

      <Section title="Cookies and your browser">
        <p>
          One cookie keeps you signed in for up to 30 days, and a second one is used while you sign in. Your browser
          also remembers whether you chose dark mode and whether the sidebar is open.
        </p>
      </Section>

      <Section title="Companies that help run it">
        <ul className="list-disc space-y-1 pl-5">
          <li>Google: sign-in and the fonts on this site.</li>
          <li>Cloudflare: delivers the site, passes on requests and counts visits.</li>
          <li>Render: runs the server.</li>
          <li>Turso: stores the database.</li>
          <li>
            Sentry: receives crash reports. They say what broke and on which page, without your name, email or what you
            typed.
          </li>
        </ul>
        <p>Like any website, these companies see your IP address when your browser connects to them.</p>
      </Section>

      <Section title="Deleting your data">
        <p>
          Choose Delete account in the account menu. Your account and boards are removed from the live database at once.
          Copies in our backups disappear within 30 days.
        </p>
      </Section>

      {brand.contactEmail && (
        <Section title="Questions">
          <p>
            Write to{' '}
            <a href={`mailto:${brand.contactEmail}`} className="underline hover:text-foreground">
              {brand.contactEmail}
            </a>
            , also to ask for a copy of your data.
          </p>
        </Section>
      )}
    </main>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-7 space-y-2">
      <h2 className="text-[16px] font-semibold text-foreground">{title}</h2>
      {children}
    </section>
  )
}

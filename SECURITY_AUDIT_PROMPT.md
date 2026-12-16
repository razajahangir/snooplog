# Paste-ready security audit prompt (Hinglish)

Copy everything below the line into another LLM. Read-only audit only — no code changes.

---

Tum ek **read-only security auditor** ho. Branch audit karo: `fix/production-gaps` at `/home/razajahangir/Projects/snooplog`. Code mat badlo, patches mat likho, commands se files edit mat karo — sirf review + report.

## Project context

Snooplog ek product board / plan / agent trail app hai:

- **Backend:** FastAPI in `server/app/` (REST `/api`, MCP `/mcp`, SSE streams)
- **Frontend:** React in `src/`
- **MCP:** agents API keys se tools call karte hain (plan, cards, comments, status, …)
- **Git remote on boards:** monitoring ke liye; branch names record hote hain — **server `git ls-remote` nahi chalata**
- **Rule sets:** default agent rules + per-board overrides
- **Google OAuth:** abhi production live nahi; local test ke liye `DEV_LOGIN` / `/api/auth/dev-login` **jaan-bujh kar** rakha gaya hai

Focus primarily `server/app/` (auth, api, services, mcp, db, models, limits, safe_input, git_branch, main, events). Frontend sirf jab XSS/CSS injection stored content se related ho.

## Is branch pe pehle se fix ho chuka (re-audit karo — regression / incomplete fix dhoondo)

1. **Per-user default rule sets** — global singleton hata; `user_default_rule_sets` + migration `007_user_default_rule_sets.sql`. Ek user ka `PUT /api/rule-set` doosre tenant ke boards / `rule_set_version` bump nahi kare.
2. **Label scoping** — `boards._replace_labels`: sirf isi board ke label IDs update; foreign/unknown IDs pe naya UUID (pehle `ON CONFLICT (id)` se cross-board overwrite possible tha).
3. **Git remote SSRF** — `validate_git_remote`: public **https://** only; private / loopback / link-local / metadata (incl. DNS resolve) block. **`verify_branch_on_remote` / `ls-remote` hata diya** — branches format-check (`check_branch_name`) ke baad store. Private repos credentials ke bina verify nahi ho sakte, isliye monitoring-only.
4. **Blocker workflow** — `move_card` / `_assert_may_leave_blocked`: Blocked se nikalne pe sirf **claiming agent** (`claimed_by`) ya **human**; doosra agent reject. Humans UI se free.
5. **MCP/REST size caps** — shared `app/limits.py`: plan markdown **100KB**, comment **10KB**, card description **5KB**; models + services. True **body byte-count** check → **400** `too_large` DB/write-lock se pehle (Content-Length + chunked path).
6. **LLM/agent input verification** — `app/safe_input.py`: null bytes, script/handler patterns, nesting depth max **10**; MCP Annotated types + REST request models + service layer.
7. **Hardening batch** — label-scoped keys `save_plan` nahi kar sakte (`all_labels` chahiye); background_image data-URL only; SQL column allowlists; create_card pe branch format; logout cookie attrs; prod me OpenAPI off (`COOKIE_SECURE=true`); TrustedHost; MCP https origins jab secure; idempotency claim-before-create; SSE 25 streams/board; OAuth `email_verified is False` reject; avatar `https://` only; CSP (+ HSTS jab secure); MCP 300 req/min per key.

## Explicit out of scope / intentional

- **`DEV_LOGIN` / `/api/auth/dev-login`:** user ne kaha **touch mat karo, flag mat karo, fix mat propose karo**. Google auth se pehle user khud hataega. Is finding ko report me “accepted risk / out of scope” likho, remediation mat do.

## Deferred (jaan-bujh kar abhi nahi kiya) — context ke liye; naya critical/high ho to alag se bolo

- API key **pepper/HMAC** — hash change se existing keys tootengi; migration/re-issue chahiye  
- Logout **saari devices** — product choice; per-session revoke alag UX  
- Human claim **kisi bhi lane** — intentional vs agent rules  
- Trusted **`X-Forwarded-For`** — spoof risk without trusted-proxy config  
- Session binding / shorter TTL  
- Agent error messages me label/module names  
- Canonical OAuth `redirect_uri` env — TrustedHost se partial mitigate  

Git subprocess minimal-env: **N/A** — `server/app` me ab subprocess/git calls nahi.

## Tumhara kaam (read-only)

1. Branch `fix/production-gaps` / current tree padho; upar wale fixes verify karo — bypass, incomplete validation, TOCTOU, race, regression.
2. Hunt karo: **SSRF**, **auth/session bypass**, **tenant/board/key scope bypass**, **injection** (SQL/command/CSS/XSS), **DoS** (body, locks, SSE, MCP), **info disclosure**, **races/TOCTOU**, **missing validation**, aur **fixes se introduce** hue bugs.
3. Report prioritize by severity (Critical / High / Medium / Low). Har finding: short title, **file + line**, impact, attack sketch (high-level), suggested fix direction — **code mat likho jo apply ho**.
4. Fixed items jo theek lage: ek short “verified OK” list.
5. DEV_LOGIN ko remediation target mat banao.

Output language: clear Hinglish ya English — jo precise ho. End me severity-sorted checklist.

**Phir se: koi file edit, commit, ya “fix apply” mat karo. Sirf audit report.**

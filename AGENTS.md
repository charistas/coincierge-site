# Coincierge Site Guidance

## Project Snapshot

- Static GitHub Pages site for `https://coinciergebook.app`.
- Purpose: public launch, support, privacy, and App Store review site for Coincierge.
- Pages: `index.html`, `privacy.html`, `support.html`, `.well-known/security.txt`, `llms.txt`, `robots.txt`, `sitemap.xml`.
- Runtime code is plain HTML, CSS, and a small `assets/site.js` helper for email-link generation, current year text, and reveal animations.
- Deployment is GitHub Pages behind Cloudflare with custom domain `coinciergebook.app`.

## Product Truth

- Coincierge is a phone-first iOS app from Two Desks where a household records income, expenses, accounts and net wealth together. It also works for one person on one iPhone.
- The public promise is: Your household's money, in one place.
- The expected app checkout is `../../Coincierge/` relative to this site; use a user-provided alternate location if needed. If it is unavailable, report the source gap before changing dependent claims.
- Before changing a product claim, check the app checkout's `docs/product/features.md` and `docs/product/principles.md`. A feature that is agreed but not built must not be described as available.

## Product And Privacy Constraints

- The app is in private testing with no public release date. Do not state or imply a date until the owner sets one.
- Pricing wording stays narrow: planned to be free, with no ads and no in-app purchases. Never promise "free forever" (app decision 065). The one lasting promise the site makes is that exporting and backing up records will never be paid for; `requiredPageText` pins that sentence on the home page, so changing it is a deliberate decision. The privacy wording must not say we never see records: people can send us screenshots or figures in support email or TestFlight feedback.
- Calm by default: no urgency, no guilt, no "overdue" framing, no scores or streak language.
- Coincierge is a record-keeping tool. Never present it as financial, tax or investment advice, and keep the footer disclaimer.
- Never associate the product with cryptocurrency; other businesses use the name Coincierge in that field.
- Never hardcode two members or a couple. Say household, member, the people you live with.
- The site has no accounts, no forms, no newsletter signup, and no analytics script. App support is `support@coinciergebook.app` (Cloudflare Email Routing); the studio is `hello@twodesks.app`. Public feedback goes to the Fider board at `https://feedback.coinciergebook.app`, which is disclosed in `privacy.html`.
- Tips go through `https://buymeacoffee.com/twodesks`; payments happen there.
- The app contains no analytics, ads or trackers, and its only network request outside iCloud is the European Central Bank reference-rate file. If that changes, update `privacy.html` first.
- Do not claim Cloudflare Web Analytics is active unless it is intentionally enabled and the privacy policy is updated.

## Screenshots

- Screenshots show the app's sample household (the Galanis household fixture), never real data.
- They are simulator captures resized to `424x920`, with a WebP beside each PNG. Sources and commands are in `README.md`.

## Development

Use port `8002` for local preview:

```bash
python3 -m http.server 8002
```

Open `http://localhost:8002`.

## Verification

Install dependencies after cloning or when `package-lock.json` changes. On the owner's laptop use `socket npm ci` and route any nested registry operations through Socket; never bypass a blocked scan. Checked-in `npm run` scripts using local tools remain valid.
Install Playwright's Chromium browser with `npm run install:browsers` before the first browser test run on a fresh machine.

Run the full local gate before handoff:

```bash
npm test
```

Useful focused checks:

```bash
npm run verify
npm run test:browser
```

The browser check starts a local static server, runs desktop `1280x900` and mobile `390x844` rendering checks, writes screenshots under `test-results/screenshots/`, and runs axe accessibility smoke tests. Review screenshots when layout, copy length, imagery, or CSS changes.

## Editing Rules

- Keep the site static; do not add React, Vite, Tailwind, or a bundler.
- Headings use a Fraunces subset that covers basic Latin only. Keep symbols such as the euro sign, dashes and middle dots out of headings.
- Keep page metadata aligned across canonical URL, Open Graph, Twitter tags, `sitemap.xml`, `robots.txt`, and `llms.txt`.
- If public copy changes, check `privacy.html`, `support.html` and `llms.txt` for matching claims, and `site.config.json` for required text.
- Keep `_config.yml` excluding agent, test, and tooling files from GitHub Pages while including `.well-known`; do not add `.nojekyll`.
- Keep `social-card.png` at `1200x630`. After changing `social-card.svg`, its images, its font or the renderer, run `npm run card`, then update every digest in `site.config.json` `socialCard` and the `?v=` version in each page's `og:image` and `twitter:image` in the same commit. Never edit a digest alone.
- `.site-root-marker` must contain `coincierge-site` and stay excluded from GitHub Pages. The local test server still serves it, and the browser tests refuse to run against a server whose root lacks it, so they cannot pass against another folder or a stale server.
- `site.config.json` `claimFamilies` lists public claims the site must not make: permanent-free promises, data-safety overclaims, bank connections, financial advice or outcomes, superlatives and an App Store release. They are checked across the pages (text, metadata, labels and comments), `llms.txt`, the social card, `security.txt` and CSS `content` strings. A match is allowed when `not`, `no`, `never`, `without` or `n't` comes earlier in the same sentence, so honest disclaimers pass. Every published text file must be scanned or have a pinned `claimScanCoverage` exemption, every setting in `site.config.json` is required, internal files must stay unpublished, and pages may load only `assets/site.js`, with no structured data. Add a reviewed `claimExemptions` entry only for a deliberate exception, and extend the self-test cases in `tools/verify_static_site.py` when you change a family.
- Keep Cloudflare notes in `cloudflare-security.md` current if DNS, headers, CSP, or Cloudflare injection behavior changes.

## Cloudflare Gotchas

- The live site may include Cloudflare-injected security behavior that is not present locally.
- Do not add a strict CSP while Cloudflare is injecting or rewriting live HTML.
- After deploy, fetch the live domain and verify headers, contact links, privacy wording, and any Cloudflare-injected scripts.

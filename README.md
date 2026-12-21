# Coincierge Website

Static website for [coinciergebook.app](https://coinciergebook.app), the launch, support and privacy site for Coincierge, a household finance app for iPhone from Two Desks.

## Local Development

Use port `8002` so it does not collide with the Tendi (`8000`) and Two Desks (`8001`) previews.

```bash
python3 -m http.server 8002
```

Open [http://localhost:8002](http://localhost:8002).

## Deployment

Deployed via GitHub Pages with custom domain `coinciergebook.app` through Cloudflare.

Do not assume Cloudflare-injected behavior from local preview. After deploy, re-fetch the live domain and verify headers, contact links, and privacy wording.

## Verification

Install test dependencies and Playwright's Chromium browser once:

```bash
npm ci
npm run install:browsers
```

Run the full local gate before handoff:

```bash
npm test
```

This runs static metadata/link/content checks, the social-card pin, the public-claim rules and their self-test, a check that the test server is serving this folder, plus Playwright browser rendering and axe accessibility smoke tests. Screenshots are written to `test-results/screenshots/` for desktop `1280x900` and mobile `390x844` review.

## Asset Provenance

Copied from the sibling Tendi website in `../tendi-site/`:

- `assets/fonts/Fraunces-opsz-wght-latin.woff2` and `assets/fonts/OFL.txt`. Fraunces is licensed under the SIL Open Font License. The subset covers `U+000D,U+0020-007E,U+00A0,U+00A9,U+2019,U+2026`.

From the app checkout in `../../Coincierge/`:

- `assets/app-icon.png` (512px) and `assets/favicon.png` (96px), resized from `Coincierge/Assets.xcassets/AppIcon.appiconset/AppIcon-Light.png`.

Screenshots are iOS Simulator captures of the app's sample household, taken on 19 December 2026 at `1178x2556`:

| Site file | Screen |
|---|---|
| `screenshot-home` | Home, November |
| `screenshot-accounts` | Accounts |
| `screenshot-insights` | Insights, November 2026 |
| `screenshot-entry` | New expense sheet |
| `screenshot-coming-up` | Home with To confirm and Coming up |
| `screenshot-net-wealth` | Net wealth over time |

Each was resized and converted with:

```bash
magick source.png -resize '424x920!' -strip assets/screenshot-NAME.png
cwebp -quiet -q 84 assets/screenshot-NAME.png -o assets/screenshot-NAME.webp
```

The originals are not kept in this repository; retake them from the app's sample household when the design changes.

`styles.css` started from the Tendi site's stylesheet with Coincierge's colours, which come from the app's `ColorTokens.swift`.

The social preview PNG is generated from `social-card.svg`:

```bash
node tools/render_social_card.mjs
```

Inspect it after regeneration to confirm the app icon and screenshot rendered.

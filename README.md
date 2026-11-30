# passwateroperator.com

Static marketing + SEO site for the Water Operator Prep app (`../water_prep`).

```
python build.py                            # regenerates ./public (needs Pillow)
python -m http.server -d public 8000       # preview at http://localhost:8000
```

`build.py` reads questions, concept cards and the formula sheet from
`../water_prep/assets/data`, so rebuild after content changes. Only questions from
the app's **free set** (same `apportion` / lowest-id rule as `freeQuestionIds`)
are published, and each appears on one page only. Commit `public/` together with
the source.

## Pages

| URL | Target search |
|---|---|
| `/` | water operator exam prep |
| `/water-treatment-operator-exam/` + 5 topic pages | water treatment operator practice test / exam |
| `/water-distribution-operator-exam/` + 4 topic pages | water distribution operator practice test / exam |
| `/water-operator-practice-test/` | free water operator practice test |
| `/water-operator-math/` | water operator math, pounds formula, detention time |
| `/water-operator-formula-sheet/` | water operator formula sheet |
| `/support/`, `/privacy/` | App Store support + privacy URLs |

## Settings (top of `build.py`)

- `APP_STORE`: set to the App Store URL when the app is live → buttons switch from
  "Coming soon" to "Download", and the JSON-LD gets `downloadUrl`.
- `PRICE_ONE`, `PRICE_BOTH`, `CONTACT`, `SITE_UPDATED` (sitemap lastmod).

## Hosting: Cloudflare Pages

1. Push this folder to a GitHub repo.
2. Cloudflare → Workers & Pages → Create → Pages → Connect to Git → pick the repo.
   Framework: None · Build command: *(empty)* · Output directory: `public`.
3. Custom domains → add `passwateroperator.com` and `www.passwateroperator.com`.
4. Redirect `www` → apex: Rules → Redirect Rules → "Redirect from WWW to root" template.
5. Google Search Console → add Domain property (DNS verification is automatic on
   Cloudflare) → submit `https://passwateroperator.com/sitemap.xml`. Same in Bing
   Webmaster Tools (it can import from GSC).

## App Store Connect

- Support URL: `https://passwateroperator.com/support/`
- Privacy Policy URL: `https://passwateroperator.com/privacy/`
- Marketing URL: `https://passwateroperator.com/`

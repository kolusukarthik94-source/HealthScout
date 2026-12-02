# HealthScout design system

Updated 3 November 2026. This specification replaces the earlier chromium/silver and decorative-motion guidance. Scope: shared visual tokens, patient/staff sign-in, the hospital workspace, and the public offline directory.

## Purpose and direction

HealthScout helps people find hospital information and lets approved staff manage their hospital's reports and appointments. Use the supplied navy, sand, orange and teal gradient identity, readable local typography and compact, clearly grouped tasks. Source dates, unknown availability, and demonstration labels are part of the interface, not decoration. A public listing is not a live bed report.

Retain FastAPI, Jinja2, vanilla CSS/JavaScript and bundled Manrope/DM Sans. No npm build, new UI framework, externally loaded fonts, or new messaging feature is required.

## Shared tokens

`frontend/static/css/design-tokens.css` is the palette and scale source for both the app and the standalone offline page. `premium.css` maps these tokens to existing application names; `offline.css` maps them to the offline components. Both stylesheets must load after the token file. `gradient-theme.css` loads last in both pages and applies the supplied palette to existing components. The offline service-worker allowlist includes it.

| Role | Token | Light | Dark |
| --- | --- | --- | --- |
| Page | `--hs-page` | #fffaf0 | #101923 |
| Surface | `--hs-surface` | #ffffff | #192735 |
| Main text | `--hs-ink` | #1e293b | #f5f3e9 |
| Supporting text | `--hs-muted` | #526174 | #c2cdd8 |
| Quiet divider | `--hs-line` | #d7e0e7 | #34495c |
| Input boundary | `--hs-control-border` | #7b8999 | #8199af |
| Action text | `--hs-action` | #1e4b69 | #9fdcd3 |
| Selected surface | `--hs-tint` | #e8f1f7 | #233e4b |
| Focus ring | `--hs-focus` | #236782 | #ffd06b |

The supplied `styles.css` horizon and spectrum gradients are preserved as `--hs-gradient-horizon` and `--hs-gradient-spectrum`. Hero panels and primary buttons add a navy overlay so their labels remain readable. Heading gradients have separate light/dark colors; decorative metric accents use the original spectrum. Page backgrounds use cream/blue in light mode and navy/slate in dark mode. Cards have soft elevation, translucent navigation and a small hover lift. Emergency controls retain their red treatment.

Measured surface pairs (light/dark): main text 14.63 / 13.65, supporting text 6.32 / 9.41, action text 9.27 / 9.87, input boundaries 3.57 / 5.14. Recalculate if colors change; these are palette checks, not a full accessibility audit. Overlay panel text was sampled across the supplied gradient segments (minimum 6.18:1).

## Typography, layout and shape

- Manrope headings, DM Sans body; system fallbacks remain usable while local fonts load. Body 16px and line-height 1.6. Forms use 16px on small touch screens to avoid input zoom.
- Headings scale with `clamp`; auth title approximately 36–58px, form heading 28–32px. Keep paragraphs near 45–65 characters per line. Compact metadata may use 12px; don't shrink essential form labels to resolve overflow.
- Shared spacing: 4, 8, 12, 16, 24, 32, 48px. Controls use a 10px radius; cards use 16px. Use the shared soft shadow for primary cards and keep data rows flat.
- Main app container stays at 1360px; workspace at its existing 1160px; offline at 1280px. Use `minmax(0,1fr)` for flexible columns and wrap long names. Existing breakpoints remain; validate near 680/760px transitions as well as phones, tablets and desktop.
- Use the existing `_ui_icons.html` SVG macro. Decorative icons are hidden from assistive technology. Never use an emoji as a new structural control.

## Components and behavior

- Primary buttons complete the current task; secondary buttons open related tasks; underlined text actions handle reversible utilities. Minimum interactive target 44px; form submissions and hospital switching use 48–52px.
- Patient, registration and staff forms share a progressive password visibility control. Password managers and paste remain enabled. Visibility is announced with `aria-pressed`, translated into English/Telugu/Hindi, and reset on submit/history restore. If JavaScript fails, native password inputs and forms still work.
- Failed authentication focuses the existing server error. Keep errors readable and recoverable; do not convert failed requests into simulated success.
- Changing the workspace hospital select does not navigate. The explicit Open workspace button submits the existing GET form. Tabs wrap on small screens, remain links, and indicate the current page. Stale census actions remain disabled by existing rules.
- Offline result counts are a polite atomic live region. Clear search & filters resets query, state, radius and location and returns focus to search. Show more transfers focus to the first newly exposed hospital, including on the final page. Hospital call links have comfortable targets. Beds remain Unknown.
- Native details/summary, selects, forms and links provide keyboard behavior. The existing mobile menu opens with Enter and closes with Escape, restoring focus to its trigger. Focus uses a 3px ring with a 4px offset; do not clip it at tab containers.

## Motion and performance

Use the existing GSAP/Lenis integration where already present. Do not add a motion library. Short CSS feedback entrances use a 4px rise and opacity .7→1 over 240ms; control feedback uses 140ms. Essential content is visible without animation. No new perpetual decorative motion. Reduced-motion media rules disable motion, and new entrances run only under `prefers-reduced-motion: no-preference`.

The gradient adaptation uses local CSS and adds no runtime dependency. No imagery or media was needed. Offline cache releases must bump the cache name, fetch install assets with `cache: reload`, revalidate runtime public assets, and preserve the public-only allowlist. Never cache authentication pages, patient records, live reports, or POST responses.

## Resource decisions

| Resource | Decision |
| --- | --- |
| UI UX Pro Max | Installed skill used for accessible authentication, native controls, targets and consistent theme guidance; translated into existing components. |
| Ponytail | Existing AGENTS.md and official project guidance used for focused changes, preserved validation and targeted regression checks. |
| Animista | Reviewed CSS entrance approach; wrote a small original feedback transition using the app's motion scale. No generated CSS copied. |
| CSS-Tricks | Homepage and Grid article returned HTTP 403. Used MDN's minmax documentation for flexible grids. |
| Uiverse | Assumed uiverse.io as requested. Reviewed button gallery; retained and refined existing native buttons instead of importing a competing style. No community code copied. |
| SkillUI | Official CLI documentation checked (`skillui --dir … --out …`). No installed executable or connected tool found; no extraction claimed. Used local CSS inspection. |
| ChatAnimate | Evaluated; no conversation video needed for these task screens and no export supplied. Not integrated. |
| Finsweet | Client-First's variables, spacing and semantic structure principles informed token consolidation. This is not Webflow; no Attributes scripts or class-system migration. |
| Sitepeel | Official site evaluated; no connected MCP tools or exports available. Used direct browser evidence for responsive behavior without uploading the private workspace. |

No code or assets were copied from Animista or Uiverse, so no new third-party redistribution notices were required. Existing bundled licenses remain intact.

## Supplied CSS adaptation · 3 November 2026

Adapted the user-provided WhatsApp attachment `styles.css`: horizon/spectrum gradients, pastel background, glass navigation, soft card shadows and hover elevation. Kept bundled Manrope and DM Sans for reliable offline typography. The attachment’s resume-builder selectors, global resets, resume-only print rules and continuously moving backgrounds do not apply to HealthScout and are excluded. Existing removals (demo sign-in helpers, home FAQ/district list, home/directory demo banner and emergency route calculator/sources accordion) remain removed. Offline cache release is v11-gradient-buttons and includes the shared gradient stylesheet.

Button update: regular primary/secondary buttons use pastel blue, lavender, pink, cream and mint inspired by https://share.google/Qan1ttVD9XVAer7hJ. Emergency controls use red/plum-to-black inspired by https://share.google/Yos0Dn0X0gk9SpvNU. These are CSS interpretations of static palette images, not copied image assets. Background position transitions for 650ms on hover/focus, with reduced-motion disabled. Dark text on pastel buttons, white text on emergency buttons.

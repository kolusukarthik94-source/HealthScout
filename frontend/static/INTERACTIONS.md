# HealthScout · Interaction Layer

An **additive** polish layer for your existing HealthScout frontend. Two files. No dependency. No build step. No markup changes required.

| File | Size | What it is |
| :---- | ----: | :---- |
| `interactions.css` | 20 KB | Hover, motion and design effects |
| `interactions.js` | 19 KB | Runtime that discovers your existing elements |

Verified with automated browser-simulation tests: **21/21 checks pass** in three modes — desktop (fine pointer), touch (coarse pointer) and `prefers-reduced-motion`.

---

## Install — 3 steps

### 1\. Copy the two files

```
HealthScout/frontend/static/css/interactions.css
HealthScout/frontend/static/js/interactions.js
```

### 2\. Add the stylesheet — `frontend/templates/base.html`

Put it **last**, after `theme.css`, so it layers on top:

```html
    <link rel="stylesheet" href="/static/css/live-updates.css?v=dynamic-20261027">
    <!-- NEW: interaction layer — must load last -->
    <link rel="stylesheet" href="/static/css/interactions.css?v=ui-1">
</head>
```

### 3\. Add the script — same file, near the bottom

Put it **before** `motion.js`, so both can coexist:

```html
    <script src="/static/js/interactions.js?v=ui-1" defer></script>
    <script src="/static/js/motion.js?v=medimitra-single-20261027" defer></script>
```

**Restart the server and hard-refresh (⌘⇧R).** That's it — every effect below auto-attaches to your existing markup.

---

## What you get

### Hover

- **Cards lift** −4px with a deeper shadow and a crimson border tint (`.hosp-card`, `.ops-card`, `.care-card`, `.report-card`, `.access-card`, `.gateway-card`, `.stat-card`, `.triage-card`)  
- **Pointer spotlight** — a soft crimson glow that follows your cursor across a card  
- **Accent edge** — a 3px crimson bar wipes in along the top edge  
- **Home shortcut tiles** — icon nudges up and tints, arrow slides right  
- **Specialty buttons** — lift, and the emoji scales up  
- **Chips and tags** (district links, helpline chips, `.scheme-tag`) — lift and tint  
- **Table rows** — subtle crimson wash  
- **Primary buttons** — lift, crimson glow, and a one-shot sheen sweep  
- **Nav links** — animated underline replaces the plain background pill  
- **Logo badge** — rotates 90° on brand hover

### Click & press

- **Ripple** from the exact click point on every `.btn`  
- **Press scale** 0.975 on buttons  
- **Gentle magnetic pull** — buttons drift up to 4px toward the cursor

### Motion

- **Scroll progress bar** pinned to the top of the window  
- **Back-to-top button** with a live progress ring (appears after 520px)  
- **Staggered scroll reveal** — sections and cards fade up, 55ms apart, capped at 7  
- **Navbar auto-hide** — slides away scrolling down, returns scrolling up  
- **Number morph** — bed counters count 5 → 4 and flash a `−1` delta badge  
- **Status flash** — a booking card pulses when its status changes

### Design / structure

- **Status pills** (`.hs-status`) with proper semantic colours: amber pulsing `PENDING` → green `CONFIRMED` → blue `COMPLETED` → grey `CANCELLED`/`EXPIRED`  
- **Skeleton shimmer** (`.hs-skeleton`) for loading regions  
- **Focus rings** — visible, consistent, keyboard-only  
- **Smooth anchor scrolling** with automatic navbar offset  
- **Dark theme** — every new token has a dark counterpart

---

## Optional: semantic status pills

`interactions.js` already flashes your **existing** `.care-pill` and `.ops-pill` elements when their text changes. For the full colour system, use this markup — it's a drop-in for the pill in `my_bookings.html` and `operations.html`:

```html
<span class="hs-status" data-hs-status data-status="{{ app.status.value }}">
    {{ app.status.value|capitalize }}
</span>
```

The `data-status` attribute drives the colour, so when staff confirm a booking and the live update swaps `pending` → `confirmed`, the pill animates from amber to green on its own.

---

## Tuning

All knobs live in one block at the top of `interactions.css`:

```css
:root {
    --hs-dur-1: 140ms;   /* micro  – press, colour          */
    --hs-dur-2: 240ms;   /* standard – hover lift           */
    --hs-dur-3: 380ms;   /* entrance – reveal, transition   */
    --hs-lift-1: translateY(-2px);
    --hs-lift-2: translateY(-4px);
}
```

Change them once and the whole app follows. Want a stronger lift? Set `--hs-lift-2: translateY(-7px)`. Want it calmer? Bump the durations.

---

## Accessibility & safety

- **Nothing animates under `prefers-reduced-motion: reduce`.** Hover states stay, movement goes. Reveals render fully visible immediately.  
- **Hover effects are gated behind `@media (hover: hover) and (pointer: fine)`** — touch devices never get stuck-hover.  
- **No-JS safe**: the reveal system only hides content once JS confirms it's running (the `.hs-js` flag on `<html>`), so a JS failure can never blank a page.  
- **Idempotent**: safe to re-initialise. Required, in fact — it re-scans automatically after View Transitions navigation and 15-second live updates.  
- **No storage, no network, no tracking.** Nothing is written to `localStorage` and nothing is sent anywhere.  
- Keyboard focus rings are preserved and strengthened.

---

## Coexistence with `motion.js`

Both files are independent and both stay. `motion.js` keeps owning: View Transitions page navigation, the original count-up, the search clear button and the emergency radius drawer.

`interactions.js` adds the layer above it and re-initialises itself whenever `motion.js` swaps the page content, so the new effects survive navigation.

To hand control over explicitly from your own code:

```js
window.dispatchEvent(new Event('hs:navigated'));   // forces a re-scan
```

---

## Public API

```js
window.HSInteractions.init()             // re-scan and enhance (idempotent)
window.HSInteractions.flash(element)     // pulse an element once
window.HSInteractions.morphTo(element, 4) // animate a counter to 4
window.HSInteractions.reduced            // true when reduced-motion is on
```

---

## Browser support

| Feature | Chrome / Edge | Safari | Firefox |
| :---- | :---- | :---- | :---- |
| Hover, ripple, reveal, counters | ✅ | ✅ | ✅ |
| Pointer spotlight | ✅ | ✅ | ✅ |
| `hs-totop` progress ring | ✅ | ✅ | ✅ |
| View Transitions (from `motion.js`) | ✅ 111+ | ✅ 18+ | ⚠️ falls back |

Everything degrades gracefully — no polyfills needed, no console errors on older browsers.

---

## Uninstall

Delete the two `<link>`/`<script>` lines and remove the two files. Nothing else in your project is touched.

---

## Test results

```
MODE: full motion / fine pointer      → 21/21 passed
MODE: reduced-motion / fine pointer   → 21/21 passed
MODE: full motion / touch             → 21/21 passed
```

Run them yourself with `node test_ui.js` (add `REDUCED=1` or `COARSE=1`).
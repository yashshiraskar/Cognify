# Cognify Design System

> **Visual direction:** Dark Editorial Luxury — inspired directly by the supplied reference screenshots (matte obsidian canvas, high-contrast uppercase serif display typography with italic accents, crisp pure-white primary CTAs, deep forest emerald and burgundy editorial showcase panels, hairline borders, and circular arrow triggers).

This document maps directly to `apps/web/` (Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, Lucide, Recharts) as specified in the Cognify Product Plan (`Section 5`, `Section 15`, `Section 21`).

---

## 1. Visual Foundations

### Color Tokens

| Token | Hex / Value | Role |
|---|---|---|
| `--bg-canvas` | `#151515` | Primary page canvas (warm matte obsidian, never harsh `#000000`) |
| `--bg-frame` | `#0F0F0F` | Elevated device/app preview frames & modal shells |
| `--bg-surface` | `#1C1C1C` | Cards, showcase containers, sidebar rail |
| `--bg-surface-elevated` | `#232323` | Inputs, secondary buttons, hovered rows, nested mini-cards |
| `--bg-surface-hover` | `#2A2A2A` | Active hover surface |
| `--border-subtle` | `rgba(255, 255, 255, 0.07)` | Default card and divider hairlines |
| `--border-strong` | `rgba(255, 255, 255, 0.14)` | Focused inputs, active tabs, circular arrow buttons |
| `--text-primary` | `#F5F5F2` | Headlines, primary UI text, wordmark (warm ivory-white) |
| `--text-secondary` | `#B8B8B2` | Navigation links, card labels, active copy |
| `--text-muted` | `#8F8F89` | Subheadlines, helper copy, metadata, timestamps |
| `--cta-primary-bg` | `#FFFFFF` | Primary button fill (`Start Analysis`, `Run Pipeline`) |
| `--cta-primary-fg` | `#111111` | Primary button text |

### Signature Editorial Accent Backdrops (from Reference Showcase Panels)

| Token | Hex | Meaning in Cognify |
|---|---|---|
| `--accent-emerald` | `#22362B` | Deep Forest Emerald — Shared evidence, verified claims, `High` confidence, Judge recommendation showcase |
| `--accent-emerald-bright` | `#6FB08B` | Subtle text/icon/dot accent on dark surfaces for `verified` / `High` |
| `--accent-burgundy` | `#471F28` | Deep Oxblood Burgundy — Devil's Advocate objections, conflict map, `high` severity risk showcase |
| `--accent-burgundy-bright` | `#D47A8C` | Subtle text/icon/dot accent on dark surfaces for `unresolved` / `failed` / `Low` |
| `--accent-brass` | `#2B261E` / `#C4A974` | Muted Warm Brass — Financial Analyst calculations, `estimate` / `Medium` confidence, `partial` / `degraded` warnings |
| `--accent-slate` | `#24262A` / `#9AA3B2` | Cool Slate — `assumption` / `opinion` labels, `queued` / `cancelled` states |

> **Discipline rule:** Keep the workspace ~90% matte monochrome charcoal & ivory. Reserve Emerald and Burgundy for **editorial showcase backdrops, semantic status dots, left accent rules, and claim evidence labels** — never bright neon gradients or saturated SaaS blues/purples.

---

## 2. Typography

| Role | Family | Weight & Style | Tracking / Line-height | Example |
|---|---|---|---|---|
| **Brand Wordmark** | `Cormorant Garamond` | `400`, uppercase | `0.14em` / `1.0` | `COGNIFY` |
| **Display Hero (`h1`)** | `Cormorant Garamond` | `400`–`500`, uppercase | `-0.02em` / `0.94` | `DECIDE WITH` *`VERIFIED`* `CLARITY` |
| **Section Title (`h2`)** | `Cormorant Garamond` | `400`, uppercase | `0.01em` / `1.05` | `HOW IT WORKS` |
| **Card / Report Title (`h3`)** | `Cormorant Garamond` | `500`, title or upper | `-0.01em` / `1.12` | `Profitability First` |
| **UI & Body** | `Inter` | `400`–`600` | `-0.005em` / `1.55` | Navigation, forms, claims, tables |
| **Data / IDs / Citations** | `JetBrains Mono` | `400`–`500` | `0.01em` / `1.4` | `[S1]`, `#C4`, `$0.18`, `4.2s`, `p95` |

### The Signature Italic Accent Rule
Echoing the reference hero (`DISCOVER STAYS *MADE* SIMPLE`), display hero headlines pair crisp uppercase serif lines with **exactly one italicized word** (`<em>`) for visual rhythm and quiet luxury.

---

## 3. Shape, Elevation & Iconography

- **Border Radius:** Clean architectural corners — NOT bubbly pills:
  - Cards & showcase panels: `6px`–`8px`
  - Device/preview frames: `12px`
  - Buttons & inputs: `4px`
  - Status badges / evidence pills: `999px` (tiny pill tags like `● HIGH CONF`, matching `● 10/$50` in the reference)
  - Card navigation arrow triggers: `32px × 32px` circular (`999px`) outline button with `→`
- **Elevation:** Flat tonal stepping (`#151515` → `#1C1C1C` → `#232323`) with hairline borders (`rgba(255,255,255,0.07)`). Heavy soft drop shadows only on the two overlapping hero preview frames and slide-over drawers/modals.
- **Atmospheric Watermark:** Subtle `3.5%`–`4.5%` opacity fine-line SVG filigree (armillary compass & branching decision arcs) behind the hero and auth panel, evoking the ornamental line art in the reference hero without hurting legibility.
- **Icons:** 1.5px stroke monochrome icons matching Lucide conventions.

---

## 4. Core Component Inventory (Mapped to `components/shared/`)

| Component | Visual Spec |
|---|---|
| `AppShell` | Landing: minimal top bar (`COGNIFY` left, 5 centered links, 2 right auth links). Signed-in app: 240px left sidebar rail (`#111111` border-right hairline), collapsible drawer below `960px`. |
| `Button` | Primary: `#FFFFFF` bg, `#111111` text, `4px` radius. Secondary: `#242424` bg, subtle border, `#F2F2EE` text. Ghost: transparent. Danger: `#471F28` bg with `#F0A8B6` text. |
| `CircularArrowButton` | `32px` circle, `rgba(255,255,255,0.16)` border, subtle dark translucent fill, `→` icon shifts right `2px` on hover. |
| `ConfidenceBadge` | **Rule-based only (`LOW` / `MEDIUM` / `HIGH`)** — never a fake percentage! Displays deterministic dot + label + evidence ratio (e.g., `● HIGH · 9/11 sourced`). |
| `ClaimCard` | Displays Claim ID (`#C1`), claim text, semantic evidence badge (`VERIFIED`, `ASSUMPTION`, `ESTIMATE`, `OPINION`), agent attribution, and clickable citation chips (`[S1]`) that open the Source Evidence Drawer. |
| `ConflictCard` | Burgundy left rule (`#471F28` panel). Pairs Devil's Advocate objection (severity `high`/`medium`/`low`, target claim ID, status `open`/`addressed`/`unresolved`) alongside Judge's evidence-based ruling. |
| `AgentTimeline` | Fixed pipeline graph (`Planner → Research → [Financial \| Strategist] → Devil's Advocate → Revision → Judge → Verifier → Report`) with live elapsed times, prompt versions, output counts, and explicit skipped/failed states. |
| `EditorialShowcasePanel` | Horizontal feature card from Landing "How It Works": dark `#1A1A1A` outer box, left serif title + muted copy + bordered button, right inset **Emerald (`#22362B`)**, **Burgundy (`#471F28`)**, or **Slate (`#262420`)** panel holding 3 overlapping mini-cards. |
| `SourceDrawer` | Right-side slide-over showing stored source title, domain, URL, excerpt (`≤ 1,000 chars`), retrieved timestamp, and linked claim IDs. |
| `StateBanner` | Dedicated visual treatments for `queued`, `running`, `partial`/`degraded`, `unverified`, `failed`, `cancelled`, `limit_reached`, `offline/reconnecting`, and `skeleton` loading. |

---

## 5. Responsive Rules & Page Coverage

- **Breakpoints:** Desktop `≥ 1120px`, Tablet `768px–1119px`, Mobile `< 768px`.
- **Navigation:** Top links condense to clean menu button on mobile; App sidebar turns into slide-over drawer.
- **Reports:** Multi-column executive layout collapses to single column with collapsible sections; wide Options Comparison tables scroll horizontally with sticky first column.
- **History:** Tabular desktop rows transform into stacked analysis cards on mobile.
- **Interactive States:** Every data page supports **loading (skeleton)**, **empty (with one clear next action)**, **inline error (with retry)**, and **success**.

### Prototype Route Map (`design/index.html`)

| Route | Key Features Demonstrated |
|---|---|
| `/` | Hero with filigree + dual overlapping live preview frames, `HOW IT WORKS` Emerald/Burgundy/Slate showcases, Interactive Sample Report teaser, Honest Limitations band |
| `/dashboard` | Serif KPI stats, active running banner, recent analyses cards, daily quota progress, quick start |
| `/analyses/new` | Question (20–4,000 chars), category, depth (`Quick`/`Standard`/`Deep`), agent toggles with required locks, project selector, **2-step clarifying questions** |
| `/analyses/[id]` | **Interactive State Switcher** (`Running`, `Completed`, `Unverified`, `Partial`, `Failed`, `Cancelled`, `Queued`, `Limit Reached`, `Reconnecting`, `Skeleton`), Live Pipeline Timeline, Full Report, Conflict Map, Source Evidence Drawer, Options Table, Financial Calc |
| `/history` | Live search, category/status filters, save toggle, rename modal, delete confirmation modal |
| `/projects` | Project cards, context summary viewer/editor, delete keeps analyses notice |
| `/analytics` | Date range (`7d`/`30d`/`90d`), dark editorial SVG charts (runs, p50/p95 latency, tokens & cost vs cap, agent reliability) |
| `/settings` | Profile, default depth & locked default agents, read-only server-set daily limit, account deletion with typed `DELETE` confirmation |
| `/login` / `/signup` | Minimal split dark editorial auth view |
| `/design-system` | Live swatch tokens, typography scale, buttons, badges, claim chips, accent panels |

---

## 6. Tailwind v4 Theme Snippet (Ready for Phase 5 `apps/web/src/app/globals.css`)

```css
@theme inline {
  --color-canvas: #151515;
  --color-frame: #0f0f0f;
  --color-surface: #1c1c1c;
  --color-surface-elevated: #232323;
  --color-surface-hover: #2a2a2a;
  --color-ivory: #f5f5f2;
  --color-muted: #8f8f89;
  --color-emerald-panel: #22362b;
  --color-emerald-ink: #6fb08b;
  --color-burgundy-panel: #471f28;
  --color-burgundy-ink: #d47a8c;
  --color-brass-panel: #2b261e;
  --color-brass-ink: #c4a974;
  --font-serif: var(--font-cormorant-garamond), "Cormorant Garamond", Georgia, serif;
  --font-sans: var(--font-inter), "Inter", system-ui, sans-serif;
  --font-mono: var(--font-jetbrains-mono), "JetBrains Mono", monospace;
}
```


# VDO Downloader — Design System & Style Guide

## 1. Mission & Intent
Create a structured, token-driven, content-first user interface for **VDO Downloader** that delivers maximum speed, precision, and WCAG 2.2 AA accessibility. The tool operates in **Operate Mode** (high-efficiency utility), eliminating generic "AI slop" patterns (floating blurred blobs, gradient text, fuzzy glow halos, emoji-based icon hacks, and marketing fluff cards) in favor of crisp craftsmanship, clear typographic hierarchy with Google's **Athiti** Thai typography, a refined **Purple** technical accent, and rock-solid state feedback.

---

## 2. Brand & Surface
- **Product**: VDO Downloader
- **Surface**: Desktop & Mobile Web Application
- **Mode**: Operate (single-purpose high-speed media extractor)
- **Voice & Tone**: Direct, reliable, technical, purposeful (Thai & English support)
- **Brand Mark**: `lucide-arrow-down-to-line` geometric SVG emblem in purple container

---

## 3. Style Foundations & Design Tokens

### Typography
- **Primary Font Stack**: `'Athiti', 'Manrope', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`
  - `Athiti`: Google Fonts Thai typography with weights:
    - `.athiti-extralight` (200)
    - `.athiti-light` (300)
    - `.athiti-regular` (400)
    - `.athiti-medium` (500)
    - `.athiti-semibold` (600)
    - `.athiti-bold` (700)
  - `Manrope`: Clean geometry for Latin characters & headings
- **Monospace Stack**: `'JetBrains Mono', 'SF Mono', Consolas, monospace` (for file sizes, bitrates, URLs, timecodes)
- **Type Scale**:
  - `font.size.xs`: `12px` (micro badges, metadata labels, platform links)
  - `font.size.sm`: `13px` (secondary hints, file sizes, format specs)
  - `font.size.base`: `14px` (body text, input text, select options)
  - `font.size.md`: `15px` (button text, card titles)
  - `font.size.lg`: `18px` (section titles, video title in info card)
  - `font.size.xl`: `22px` (modal / card main status)
  - `font.size.2xl`: `30px` (hero heading — clean, solid, un-gradiented)
- **Line Heights**: `tight: 1.25`, `snug: 1.4`, `normal: 1.55`

### Color Palette (Lab / Hex Semantic Tokens)
- **Surface**:
  - `--color-surface-base`: `#090a0f` (deep precision dark obsidian)
  - `--color-surface-card`: `#12141a` (grounded card surface)
  - `--color-surface-card-hover`: `#161922`
  - `--color-surface-elevated`: `#1a1e28`
  - `--color-surface-input`: `#0d0f15`
- **Text & Contrast (WCAG 2.2 AA compliant)**:
  - `--color-text-primary`: `#f9fafb` (contrast ratio > 16:1 on base)
  - `--color-text-secondary`: `#d1d5db` (contrast ratio > 10.5:1 on base)
  - `--color-text-muted`: `#9ca3af` (contrast ratio > 6.2:1 on base)
  - `--color-text-inverse`: `#090a0f`
- **Borders & Dividers**:
  - `--color-border-subtle`: `rgba(255, 255, 255, 0.08)`
  - `--color-border-default`: `rgba(255, 255, 255, 0.14)`
  - `--color-border-hover`: `rgba(255, 255, 255, 0.28)`
  - `--color-border-focus`: `#a78bfa`
- **Primary Accent & Status (Refined Purple)**:
  - `--color-accent-primary`: `#7c3aed` (vibrant technical purple)
  - `--color-accent-text`: `#a78bfa` (high contrast > 7.5:1 on dark surfaces)
  - `--color-accent-hover`: `#6d28d9`
  - `--color-accent-active`: `#5b21b6`
  - `--color-accent-subtle`: `rgba(124, 58, 237, 0.15)`
  - `--color-success`: `#34d399` (clean emerald)
  - `--color-success-bg`: `rgba(16, 185, 129, 0.12)`
  - `--color-success-btn`: `#047857` (contrast > 4.8:1 with white)
  - `--color-error`: `#f87171` (crimson)
  - `--color-error-bg`: `rgba(239, 68, 68, 0.12)`
  - `--color-focus-ring`: `#a78bfa`

### Spacing Scale
- `space-1`: `2px`
- `space-2`: `4px`
- `space-3`: `6px`
- `space-4`: `8px`
- `space-5`: `12px`
- `space-6`: `16px`
- `space-7`: `20px`
- `space-8`: `24px`
- `space-9`: `32px`
- `space-10`: `48px`

### Radius & Elevation
- `radius-xs`: `4px` (tags, badges)
- `radius-sm`: `6px` (controls, buttons, inputs)
- `radius-md`: `10px` (inner cards, thumbnails)
- `radius-lg`: `14px` (outer structural containers)
- **Shadow**: Subtle 1px boundary + single-tier elevation `0 4px 20px -2px rgba(0, 0, 0, 0.5)`. No fuzzy multi-color ambient halos.

---

## 4. Component Rules & Anatomy

### 1. Header & Platform Status
- **Logo**: Lucide `arrow-down-to-line` inside purple accent badge with typography `VDO Downloader`.
- **Platform Navigation**: Minimal, clean plain-text list separated by `|` (`YouTube | Facebook | Instagram | TikTok | X / Twitter`), without distracting colored background chips or switching border colors.

### 2. URL Input Bar & Hero Stage (Adaptive & Mobile-Responsive)
- **Desktop (>= 641px)**:
  - Contiguous horizontal row (`.input-row`): URL input field with clipboard paste button beside the primary "วิเคราะห์ลิงก์" (Analyze) action button.
- **Mobile (<= 640px)**:
  - **80% Mobile Viewport Height Fold (`.hero-stage`)**: Header + Hero stage calibrated to occupy ~80% of the mobile viewport (`80svh` / `80dvh`), distributing headline, subtitle, and input card generously with larger touch targets and spacious paddings.
  - Ergonomic stacked layout:
    - Row 1: Full-width input container (`.input-field-wrap`, min-height: `58px`) embedding link icon, text field (`16.5px` font to prevent iOS zoom), and touch paste button (`min-height: 42px`).
    - Row 2: Full-width (`100%`) primary purple button (`min-height: 58px`, `font-size: 19px`, Athiti Bold 700) providing comfortable thumb tap target.
  - Live detected platform feedback tag in monospace.

### 3. Media Metadata & Config Card (Responsive Grid)
- Video thumbnail adapting from 240px side-column on desktop to 100% fluid 16:9 banner on mobile.
- Format & Quality Selectors transitioning to 1-column vertical stack on mobile screens for effortless dropdown interaction.
- Primary CTA button expanding to 100% touch target on mobile viewports.

### 4. Progress & Telemetry Bar
- Deterministic progress bar with smooth CSS transitions in purple accent.
- Status text, percentage, download rate (`MB/s`), and ETA in monospace typography.

### 5. Success & Delivery Card (Adaptive Actions)
- Dedicated file verification card.
- Action buttons stack vertically on mobile screens for clear tap targets (`min-height: 46px`).

---

## 5. Prohibited Implementations ("Anti-Patterns")
1. **No Gradient Text**: Never use `-webkit-text-fill-color: transparent` or multi-stop gradients on headings or copy.
2. **No Ambient Blur Blobs**: No floating `filter: blur(100px)` animated decorative spheres.
3. **No Colored Glowing Halo Shadows**: No `box-shadow: 0 0 40px ...` or neon backlights.
4. **No Emoji as Icon System**: Never use 🚀, 🎬, 📱, 🏆, ⚠️ as standalone UI icons. All icons must be unified SVGs.
5. **No Ghost Card Doubling**: Do not combine heavy 2px borders with multi-layer colored glow shadows.
6. **No Inter-Only Fallback for Thai**: Use Google's **Athiti** with full weight hierarchy for Thai language presentation.

---

## 6. Accessibility & QA Checklist (WCAG 2.2 AA)
- [x] Primary and secondary text contrast >= 4.5:1 against dark backgrounds.
- [x] Large text contrast >= 3:1.
- [x] Visible, high-contrast keyboard `:focus-visible` indicators on every interactive element.
- [x] Full screen reader support (`aria-live`, `aria-label`, `role="progressbar"`).
- [x] No motion sickness triggers (respect `prefers-reduced-motion`).
- [x] Responsive layout without text truncation bugs from 320px to 1920px.

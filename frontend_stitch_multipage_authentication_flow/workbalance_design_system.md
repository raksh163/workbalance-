---
name: "WorkBalance Calm Operations"
description: "A calm, human-centric dark-mode design system for employee workload distribution, skill matching, and task allocation."
---

## Overview

WorkBalance Calm Operations is built for operations managers, department leads, administrators, and team members who want clarity without spreadsheet fatigue. The interface pairs a deep slate-charcoal canvas with elevated dark-teal-tinted cards, luminous seafoam-teal primary actions, and clear, non-alarmist semantic bands for workload health. The personality is calm, transparent, and supportive—never sterile or punitive.

## Colors

The palette anchors on a luminous **Seafoam Teal** primary (`#80D5CB`) for primary actions and active navigation, set against a deep **Slate Charcoal** surface (`#101414`) and elevated dark cards (`#0B0F0E` / `#181C1C`). Workload health bands use dedicated, accessible container-and-ink pairs so percentages and status chips always remain legible in dark mode.

- **Primary:** Luminous seafoam teal (`#80D5CB`) with deep forest ink (`#003733`) for primary CTAs, active tabs, and focus rings.
- **Workload Bands:** Dedicated dark-mode semantic pairs for **Underutilized** (`< 40%`, sky), **Balanced** (`40%–79%`, emerald), **Near Capacity** (`80%–100%`, warm amber), and **Overloaded** (`> 100%`, soft coral error).
- **Color + Label Rule:** Never rely on color alone for workload status or skill match; always pair color with a text badge or icon.

```yaml
colors:
  underutilized: "#0369A1"
  underutilized-container: "#E0F2FE"
  on-underutilized-container: "#0C4A6E"
  balanced: "#047857"
  balanced-container: "#D1FAE5"
  on-balanced-container: "#064E3B"
  near-capacity: "#B45309"
  near-capacity-container: "#FEF3C7"
  on-near-capacity-container: "#78350F"
  light:
    primary: "#005C55"
    on-primary: "#FFFFFF"
    primary-container: "#0F766E"
    on-primary-container: "#A3FAEF"
    secondary: "#466460"
    on-secondary: "#FFFFFF"
    secondary-container: "#C5E6E1"
    on-secondary-container: "#173532"
    tertiary: "#7F4025"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#9C573A"
    on-tertiary-container: "#FFE5DB"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F7FAF8"
    on-background: "#181C1C"
    surface: "#F7FAF8"
    surface-dim: "#D7DBD9"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F1F4F3"
    surface-container: "#EBEFED"
    surface-container-high: "#E5E9E7"
    surface-container-highest: "#E0E3E1"
    on-surface: "#181C1C"
    surface-variant: "#D9E5E2"
    on-surface-variant: "#3E4947"
    outline: "#6E7977"
    outline-variant: "#BDC9C6"
    inverse-surface: "#2D3130"
    inverse-on-surface: "#EEF1F0"
    inverse-primary: "#80D5CB"
  dark:
    primary: "#80D5CB"
    on-primary: "#003733"
    primary-container: "#0F766E"
    on-primary-container: "#A3FAEF"
    secondary: "#ACCDC8"
    on-secondary: "#173532"
    secondary-container: "#304E4B"
    on-secondary-container: "#C8E9E4"
    tertiary: "#FFB598"
    on-tertiary: "#552007"
    tertiary-container: "#9C573A"
    on-tertiary-container: "#FFE5DB"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#101414"
    on-background: "#E0E3E1"
    surface: "#101414"
    surface-dim: "#101414"
    surface-bright: "#363A39"
    surface-container-lowest: "#0B0F0E"
    surface-container-low: "#181C1C"
    surface-container: "#1C2020"
    surface-container-high: "#262B2A"
    surface-container-highest: "#313635"
    on-surface: "#E0E3E1"
    surface-variant: "#3E4947"
    on-surface-variant: "#BDC9C6"
    outline: "#889391"
    outline-variant: "#3E4947"
    inverse-surface: "#E0E3E1"
    inverse-on-surface: "#2D3130"
    inverse-primary: "#006A63"
    underutilized: "#7DD3FC"
    underutilized-container: "#0C4A6E"
    on-underutilized-container: "#E0F2FE"
    balanced: "#6EE7B7"
    balanced-container: "#064E3B"
    on-balanced-container: "#D1FAE5"
    near-capacity: "#FCD34D"
    near-capacity-container: "#78350F"
    on-near-capacity-container: "#FEF3C7"
```

## Typography

**Red Hat Display** gives page headings and KPI numbers a crisp, modern geometric presence, while **Lato** brings humanist warmth and high legibility to dense task tables, skill chips, and form controls. **Source Code Pro** is reserved for task IDs, complexity point ratios, and percentage formulas (`tabular-nums`).

```yaml
typography:
  display-lg:
    fontFamily: "Red Hat Display"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Red Hat Display"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Red Hat Display"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Red Hat Display"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.1px
  title-lg:
    fontFamily: "Red Hat Display"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Lato"
    fontSize: 16px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Lato"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Lato"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Lato"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Lato"
    fontSize: 14px
    fontWeight: 700
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Lato"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Lato"
    fontSize: 11px
    fontWeight: 700
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop screens (`1280px`) use a persistent left sidebar (`248px`) paired with a top utility header and a 12-column fluid main content grid (`max-w-[1440px]`, `24px` page padding, `16px`–`24px` gutters). Auth screens (`Login`, `Set Password`, `Logged Out`) use a centered single-card layout on the deep slate surface with no app navigation. All spacing follows a strict `4px` / `8px` base step.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established primarily through tonal surface stepping (`surface-container-lowest` `#0B0F0E` → `surface` `#101414` → `surface-container-low` `#181C1C` → `surface-container` `#1C2020`) and subtle `1px` `outline-variant` borders (`#3E4947`). Drop shadows are kept ultra-light and reserved for floating overlays, dropdowns, and modals rather than standard dashboard cards.

## Shapes

Friendly, approachable geometry: `12px` (`md`) for cards and panels, `8px` (`DEFAULT`) for buttons, inputs, and table action controls, and `9999px` (`full`) for status pills, skill chips, and workload progress bars.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Interactions feel immediate and calm. Button hovers, status dropdowns, and tab switches resolve within `150ms`, while drawers or confirmation dialogs enter over `220ms` with a smooth decelerating curve. Only `transform`, `opacity`, and color properties animate.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone:** Clear, supportive, and factual ("Recommended: 60% projected load", "No employee meets 100% skill match"). Avoid corporate jargon or punitive phrasing.
- **Capitalisation:** Sentence case for headings, buttons, and table headers (`Create task`, `Assign recommended`, `Sign out`).
- **Action Labels:** Always start with a specific verb (`Assign task`, `Send invite link`, `Update status`, `Sign out`).
- **Numbers & Units:** Complexity is always `X / 5 pts`, capacity is `active / capacity pts`, and workload is rounded whole percentages (`60%`) with `tabular-nums`.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`

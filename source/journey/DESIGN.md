---
version: "alpha"
name: Common Indices
description: Final brand and UX specification for Common Indices, 2027 Master Edition.
colors:
  ink: "#0B0D10"
  body: "#2C323B"
  paper: "#FFFFFF"
  mist: "#F3F5F7"
  mute: "#48505B"
  hair: "#D8DDE3"
  get: "#03543F"
  get-tint: "#ECFDF5"
  post: "#1035A6"
  post-tint: "#EFF6FF"
  patch: "#78350F"
  patch-tint: "#FFFBEB"
  delete: "#8E1B12"
  delete-tint: "#FEF2F2"
typography:
  display:
    fontFamily: Space Grotesk
    fontSize: 54px
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: -0.028em
  heading:
    fontFamily: Space Grotesk
    fontSize: 22px
    fontWeight: 600
    letterSpacing: -0.028em
    lineHeight: 1.22
  body:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.62
  label:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: 500
    lineHeight: 1.45
  machine:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.6
rounded:
  all: 0px
spacing:
  rule: 1px
  touch: 44px
  row: 20px
  field: 68px
motion:
  arrival:
    duration: 220ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  exit:
    duration: 150ms
    timingFunction: cubic-bezier(0.4, 0, 1, 1)
  interaction:
    duration: 120ms
components:
  wordmark:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.display}"
    rounded: "{rounded.all}"
  summary:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.body}"
    typography: "{typography.body}"
    rounded: "{rounded.all}"
  secondary:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.mute}"
    typography: "{typography.label}"
    rounded: "{rounded.all}"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.all}"
  primary-action:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.label}"
    rounded: "{rounded.all}"
  result-hover:
    backgroundColor: "{colors.mist}"
    textColor: "{colors.ink}"
    typography: "{typography.heading}"
    rounded: "{rounded.all}"
  code:
    backgroundColor: "{colors.mist}"
    textColor: "{colors.ink}"
    typography: "{typography.machine}"
    rounded: "{rounded.all}"
  get:
    backgroundColor: "{colors.get-tint}"
    textColor: "{colors.get}"
    typography: "{typography.label}"
    rounded: "{rounded.all}"
  post:
    backgroundColor: "{colors.post-tint}"
    textColor: "{colors.post}"
    typography: "{typography.label}"
    rounded: "{rounded.all}"
  patch:
    backgroundColor: "{colors.patch-tint}"
    textColor: "{colors.patch}"
    typography: "{typography.label}"
    rounded: "{rounded.all}"
  delete:
    backgroundColor: "{colors.delete-tint}"
    textColor: "{colors.delete}"
    typography: "{typography.label}"
    rounded: "{rounded.all}"
---

# Common Indices · 2027

## Purpose

The [2027 Master Edition](brand/common-indices-master-brand-audit-and-ux-blueprint.pdf) is the final brand and UX reference for **Common Indices**. It supersedes earlier HTML guides, shared drafts and illustrated card studies. This file describes the target experience. The audit on pages 7–8 is historical. Examples of latency, availability, access, quotas and downloads in the mockups illustrate placement only.

**Every open API and public dataset, searchable in plain English.**

Use “What data do you need today?” on Home. The mission is “Making the world’s open knowledge accessible to anyone with a question.” Reserve the developer tagline on page 2 for surfaces with evidence of endpoint and schema verification.

Start with one question. Explain what the source gives someone and what it costs to use. Let readers inspect data, copy code or cite a source without losing the question. Build human explanations and agent metadata from the same record. Keep technical precision available without requiring fluency in API terms.

## Identity

Use the full name **Common Indices**. Set the [Register Mark](source/journey/mark.svg) beside the name. Three staggered bars share a vertical axis, 1.5px wide at the reference size. Allow one bar height of clear space, with a minimum 132px horizontal lockup. Use the mark alone for small surfaces and favicons at 16, 24 and 40px. Mirror it for right-to-left reading. Use Carbon Ink on white or reverse to white on Carbon Ink. Keep the digital mark flat.

Pages 3–4 define Indices Search, Indices Sheets, Indices Verify and Indices Open. These are product names. Label a function as available only when it works.

## Color

Use the [interface tokens](source/journey/register.css) with pages 12–13. Use white for the canvas, Carbon Ink for controls and headings, Slate Ink for descriptions and Muted Steel for secondary copy. Ledger Mist separates samples, active rows and code. Reserve the pale hairline for structure. Use a strong visible focus indicator. Keep navigation monochrome.

| Signal | Text on tint | Meaning when supported by evidence |
| --- | --- | --- |
| Emerald | `#03543F` on `#ECFDF5` | GET, successful response or confirmed keyless access |
| Cobalt | `#1035A6` on `#EFF6FF` | POST, creation or a working spreadsheet export |
| Amber | `#78350F` on `#FFFBEB` | PUT, PATCH, sign-up, attribution or a condition to check |
| Vermilion | `#8E1B12` on `#FEF2F2` | DELETE, failed request or rate limit |

Pair each color with text. Access, availability and price are independent. A no-key listing can still have usage restrictions. A successful call reports what happened for one request at one time.

## Typography

Use Space Grotesk 600–700 at 36–54px for display type, with −0.028em tracking. Set plain summaries in Inter 400–500 at 16px with a 1.62 line height. Reserve JetBrains Mono at 12–14px with tabular numerals for machine values and keyboard shortcuts. The minimum label size is 12px. See the [local font licenses](fonts/README.md). Use system fallbacks for Devanagari, Arabic, CJK and Cyrillic. Preserve original provider spellings and keyboard composition.

## Layout

Use a white canvas, square edges, 1px rules and space to separate ideas. Keep illustration off Home, active Search and Details. Avoid decorative shadows, gradients, pulsing indicators, emoji navigation and invented counts.

**Home · page 9.** Center the lockup above one generous field. Show a visible Search button, a slash shortcut and four plain-language queries that return useful results. Keep pack browsing, schema access and submission at the edges. Put accurately labeled catalog totals and utility links in the footer. On desktop, focus the field on entry and fit the full view within 1440 × 900.

## Discovery

**Active search · page 10.** Dock suggestions directly to the field. Group quick filters, plain-language completions and direct matches. Label each group, show keyboard cues and keep selection visible as the list scrolls. Keep any recent searches local and removable. Offer a broader query and a way to request missing data when there are no matches.

**Results · page 11.** Show the query and count before the list. Place one topic illustration on the right of this header, fading into white. Change it with the topic and scale or hide it below 640px. Omit it if the topic is uncertain. Keep it decorative and out of individual rows.

Use full-width rows divided by hairlines. Show a readable title, one useful sentence, publisher, access conditions and available actions. Align actions on the right and stack them on phones. Preserve the query, filters, Everyone or Dev selection, position and keyboard focus through navigation. Explain the ordering. Distinguish measured failures from missing evidence.

## Details

**Details · Open-Meteo pattern.** On the interactive listing, keep Back, name, a short outcome and one useful next action together. Place four facts under the name. Make each fact explain its scope. Separate Common Indices’ free, non-monetized service from provider pricing, rate limits and licensing.

Use one numbered navigation for the whole record. Begin with **First impression**. Pair an interactive view of the evidence with its JSON or native format. Show saved dates, credits and source links. When only field names or catalog information exist, label the preview accordingly. Never manufacture responses, prices or a successful check.

Show **First request** only with a usable example, template, endpoint browser or editor. Datasets can use **File details**. Include **Access & keys** only for an actual requirement, with specific labels for network participation or file approval. Keep credential entry with the provider. End with **Source evidence** and number visible steps consecutively. Keep input edits and responses through section changes. Use the compact section selector on phones. Keep keyboard access to every control.

Maintain evidence-backed exceptions by stable service or dataset identifier in [detail profiles](source/journey/detail_profiles.json). Only the existing tester decides which requests can run. Documented examples, static artwork and worked calculations never grant live access.

## Data and actions

**Project decision.** Keep JSON selected by default for JSON responses, including saved examples. The three-row table in the mockup is an optional human-readable view. Preserve native SVG, XML, CSV and text formats. Distinguish zero from missing values. Make clear which fields a CSV contains. Show code and the URL for the current inputs.

Identify saved examples with dates. A live response needs an actual request. State when latency includes the local relay. Reserve a verified badge for a measured result with traceable evidence. Publish no mock quotas, timings or guarantees. The book's Sheets, Excel, MCP, monitoring and badge concepts describe proposed capabilities.

## Motion and accessibility

Use 120ms interaction feedback, 220ms entrances with `cubic-bezier(0.2,0,0,1)` and 150ms opacity exits with `cubic-bezier(0.4,0,1,1)`. Keep any route transition within 300–500ms. Animate opacity and transforms only. Avoid bounce, loops and layout changes. Respect reduced motion by disabling movement or using 0.01ms durations.

Provide default, hover, focus-visible, active and disabled states. Use 44px minimum touch targets. The project's text contrast target is 7.5:1. Measure the actual foreground and background, including hover and selection. Use plain language and keep status understandable without color.

### Evidence in the first impression

Keep a single task in view. Start with a reviewed example when one exists. For other services, show how to choose fields, compare operations, inspect an actual catalog record or explore documented topics. When the guide could not be checked, explain the gap and let readers compare their project requirements with the listing. Any related alternatives keep their own names and links.

Show where each example came from. Distinguish saved values, a historical reference, a shared standard, a public register and a local selection. Keep the original term beside a translation. Only show an actual HTTP method or route when supported. A field set is a checklist and confers no permission to send a request. The JSON label must explain what the user can copy. Show the source under **Source evidence** and keep live requests in the existing tester.

## Release checks

Record code checks separately from observed runtime behavior. The PDF’s page 13 checklist is the acceptance target.

- **Source** — Check token values, text contrast, font size, contrast of focus indicators, reduced motion and keyboard handlers. Use `ruby test_design.rb < DESIGN.md` and `python3 -B -m unittest discover` from `source/journey`.
- **Keyboard** — Confirm slash focuses search, arrows traverse suggestions and rows, Enter chooses, and Escape dismisses. Back should restore the previous result.
- **Browser** — Inspect all four surfaces at 375, 768, 1024 and 1440px. Check for overflow, clipped labels, the vignette breakpoint, sticky facts and real request behavior.
- **Assistive technology** — Verify result counts, filter changes and request status with VoiceOver or NVDA. Keep untested items open.

The editable copy is `source/journey/DESIGN.md`. The build republishes it to the project root, where the links in this document resolve.

---
version: "alpha"
name: Common Indices
description: A search engine for public APIs and datasets.
colors:
  primary: "#006B59"
  on-primary: "#FFFFFF"
  primary-hover: "#005748"
  background: "#FDFCF8"
  on-background: "#132F2C"
  secondary: "#4E625E"
  placeholder: "#64736F"
  field-edge: "#B6C9C3"
  focus: "#2279AA"
  surface: "#FFFFFF"
  on-surface: "#122F2B"
  surface-copy: "#506260"
  surface-edge: "#D8E2DF"
  secondary-action: "#F6FBF9"
  on-secondary-action: "#065E50"
typography:
  display:
    fontFamily: Georgia
    fontSize: 88px
    fontWeight: 400
    lineHeight: 1.1
    letterSpacing: -0.054em
  introduction:
    fontFamily: system-ui
    fontSize: 21px
    fontWeight: 400
    lineHeight: 1.45
  search:
    fontFamily: system-ui
    fontSize: 18px
    fontWeight: 400
    lineHeight: 1.4
  label:
    fontFamily: system-ui
    fontSize: 16px
    fontWeight: 590
  detail-title:
    fontFamily: Georgia
    fontSize: 40px
    fontWeight: 400
    lineHeight: 1.1
    letterSpacing: -0.035em
  card-title:
    fontFamily: system-ui
    fontSize: 23px
    fontWeight: 620
    lineHeight: 1.22
    letterSpacing: -0.66px
  card-copy:
    fontFamily: system-ui
    fontSize: 15.5px
    fontWeight: 400
    lineHeight: 1.5
rounded:
  search: 20px
  submit: 13px
  playground: 18px
  card: 17px
  action: 9px
spacing:
  xs: 6px
  sm: 10px
  md: 16px
  lg: 24px
  xl: 32px
motion:
  focus-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease
  card-hover:
    duration: 160ms
    delay: 0ms
    timingFunction: ease
components:
  wordmark:
    backgroundColor: "{colors.background}"
    textColor: "{colors.on-background}"
    typography: "{typography.display}"
  search-field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-background}"
    typography: "{typography.search}"
    rounded: "{rounded.search}"
    height: 68px
  search-submit:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.label}"
    rounded: "{rounded.submit}"
    height: 48px
  reference-title:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.detail-title}"
  playground:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.playground}"
  result-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.card-title}"
    rounded: "{rounded.card}"
    padding: "{spacing.lg}"
  view-details:
    backgroundColor: "{colors.secondary-action}"
    textColor: "{colors.on-secondary-action}"
    rounded: "{rounded.action}"
  try-api:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.action}"
---

## Overview

Common Indices is a search engine for public APIs and datasets. A student might know the word “groundwater” before they know the Central Ground Water Board. The first screen lets them search with that one word. Each result helps them pick a source. Details show what comes back, how to get it and what limits apply.

## Colors

Warm paper fills the home screen. Use dark green for the wordmark, teal for the globe, *Indices* and the primary button. Keep the white search field distinct from the background. Use white on results and detail pages to support reading dense information. Reserve the strongest green fill for an action that moves the visitor forward. Use text for access, response status and quality so color is never the only signal.

## Typography

Use Georgia for the Common Indices wordmark and the detail title. Set the brand between 30 and 88px. Keep the form, suggestions, labels and results in the platform sans serif. Keep the query at 16px or larger. Use monospace for URLs, fields and code, and tabular figures in data tables. Allow names to wrap. Pair a short publisher label with the full original name under sources.

## Layout

Center the homepage in a 732px column. Put the globe and wordmark first, then one line explaining the scope, the field and three examples. Anchor the landscape to the bottom edge of the viewport. Allow it to crop on mobile. Keep the field and suggestions above the illustration. On a short touch viewport the keyboard takes priority.

Results use a 716px column. After selection, allow up to 842px for field names and response tables. Keep search available. Offer a return path on the left and provider documentation on the right. Reuse the selected illustration next to the source identity, above the request panel. At 490px or less, place the illustration next to the publisher and give the title the full width. At 640px or less, move Run request below the input controls and show one labeled record at a time in a stack.

## Elevation & Depth

A light shadow and a darker outline focus attention on the search field. Suggestions extend the same surface. Each result is a single focus target. The artwork fades toward the text. Keep the request and its response together inside one bordered panel. Show depth sparingly in reference sections and use simple dividers for secondary information.

## Shapes

The tilted globe and its single amber point identify Common Indices. Link the landscape to the illustrations on the cards through the same rivers, cities and weather. Leave the illustration decorative and out of the tab order. Rounded rectangles distinguish interactive surfaces. Preserve the radius of the attached suggestion list while typing.

## Motion & Micro-interaction

Focus changes the field edge and shadow in 150ms. The card arrow moves 2px on hover. Respect reduced motion and avoid moving placeholders. Wait for IME composition to finish. Support arrow keys, Enter and Escape. Empty submission reveals examples. When a field or preset changes, cancel a pending request. Update the URL, generated code, input reference and response together. Only restore a saved response when its URL matches exactly. Preserve the preset in history. Keep typed values in the current form.

## Voice & Content Strategy

Use **Find public APIs and datasets from around the world.** Name the scope once and let the field explain what to type. Weather, Groundwater and Satellite demonstrate concrete searches. Count results separately for APIs and datasets. Use titles such as “Quarterly groundwater levels”. Prefer a plain-language explanation of the unit, time span and area over promotional claims.

A keyless listing may still have usage limits. Separate file metadata from file access and historical samples from live responses. Keep valid zeroes. Explain dashes and filtered values next to the table. Where the product only provides a download or documentation, name that action directly.

## Components

- **Search field** uses one labeled combobox. A phrase starts a search. Choosing an API opens its guide. The three starters use the same search path as a typed query.
- **Result card** uses publisher, coverage, topic, title, summary, access, reference type and one action. Use Try API only when the local tester has a prepared request. The Try now filter narrows API results while preserving dataset matches. Other entries use View details or View dataset.
- **Illustration** uses the stable topic and variant from the [label register](Catalog.csv). Each topic has four original illustrations. Review them in the [artwork library](Library.html?library=art).
- **Request panel** shows the method, expandable URL, copy control, editable fields and Run request. Label each field with its purpose and unit. Keep secondary filters collapsed. Show a useful message for an invalid entry and provide Reset inputs. Get code offers JavaScript, Python and cURL with the same parameters and required headers. Label saved examples, live responses, cancellations and errors. Allow a return to the saved example after a failed request.
- **Browser-only request** appears when a public listing lacks a suitable prepared example. Require the user to paste a public HTTPS URL and explicitly run it. Display the destination host. Explain cross-origin restrictions. Never send this URL to the local relay.
- **Data table** gives a readable default with a switch to JSON or CSV. Show XML and text as escaped source. The vegetation example keeps raw NDVI and quality next to the filtered result. The scene table describes satellite acquisitions and asset counts.
- **Reference** keeps inputs, fields, endpoints, use cases and source links available as needed. Link APIs to their datasets. Start a matching dataset page with its own approved example.

## Do's and Don'ts

- Keep the homepage focused on search. Leave menus, promotional grids, sign-up prompts and automatic animation off this screen.
- Verify a phone width of 320px, keyboard navigation, Hindi composition, long names, direct links, a canceled request and browser Back before release.
- Preserve stable IDs and topic order. Review changes to the [build report](report.json) before accepting new totals. Review the [tester register](Tester-coverage.csv) and the original [approved request list](source/journey/approved-routes.json) separately from editorial changes.
- Measure the share of first-time visitors who can find and open a relevant source without help in 30 seconds. Track example clicks and typed queries separately in a usability study. No analytics are enabled in this build.

This document follows the [Google Labs DESIGN.md specification](https://github.com/google-labs-code/design.md/blob/main/docs/spec.md). The [maintenance guide](README.md) describes the files and checks.

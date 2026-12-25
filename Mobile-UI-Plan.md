# Common Indices mobile UI plan

A person on a phone should be able to find a resource, understand what it gives them, and take the next action without zooming or hunting through controls. Use the current desktop screens at 1440px as visual references. Make mobile adjustments inside each surface’s existing breakpoints and reuse the typography, spacing, focus states, and 44px touch targets in the [brand guide](DESIGN.md).

## What I found

I checked the local preview at 320×568 and 390×844, plus a 390×420 short viewport for search. The sampled pages stayed within the screen width. The biggest issue was how far down the page users had to scroll to reach the useful part.

| Screen | What happened | Priority |
| --- | --- | --- |
| Home | The search field, four examples, and catalog counts fit at 390px. Search and its first two suggestions were visible at 390×420. | Focus on keyboard and short-screen behavior. |
| Search results | The first weather result started about 388px down at 390px. At 320×568 with Filters open, the first card started at about 508px. | Tighten the area above the list and make it easy to close Filters. |
| API detail | At 320px the Open-Meteo facts block took about 197px. The chart started about 735px down. | Bring the first useful example closer to the summary and primary action. |
| API request | After tapping **Try API** at 320×568, **Run request** was around 776px down. Changing Hours to 3 then returned HTTP 200 and JSON. | Make the default request easy to run and the inputs easy to find and edit. |
| API response | After that request, status was visible at 320×568. **Copy JSON** was about 335px below the status. | Give the user a clear path from success to the data. |
| Dataset detail | A long World Bank indicator title wrapped without sideways scrolling, but took about 289px of height at 320px. | Use a smaller mobile heading scale where needed and keep the full title readable. |

The measurements come from browser viewports. The on-screen keyboard, touch interaction, and safe areas still need checks on real phones.

## Order of work

### M1. Put the useful example first

On a phone, show the full title, a short description, the primary action, and the essential access fact before the example. Use a compact **More facts** disclosure for secondary details when they make the first screen too tall. Keep the existing section selector and use the same reading and focus order.

- **Edit** the detail layout and, if needed, its facts disclosure. [detail_flow.css](source/journey/detail_flow.css) · [detail_flow.js](source/journey/detail_flow.js)
- **Pass** when a person can see the Open-Meteo primary action and saved sample’s first useful value on the opening 320×568 screen. The long World Bank heading remains readable in full. With an access-gated API such as staffSign, the access requirement and provider action are clear.

### M2. Make the first request quick

After **Try API**, show the active preset and the **Run request** action early. For a complete, valid preset, use an **Edit inputs** disclosure for populated settings. Open it when a required value is missing or invalid and bring the user to that field. Put the long URL and code inside the technical details. Use the current form, validation, and request handler.

- **Edit** the request editor and its handset layout. Use the detail controller only if the section needs a better scroll or focus target. [editor.js](source/journey/editor.js) · [detail_flow.css](source/journey/detail_flow.css) · [detail_flow.js](source/journey/detail_flow.js)
- **Pass** when a valid Open-Meteo preset can be run from the initial 320×568 request view. Set Hours to 3, confirm the displayed URL updates, and run it. Switch sections and return to confirm the edited value and response are still available. Check that an invalid value is reachable and explained.

### M3. Make the response easy to read and copy

Keep the response status, format selector, and copy action close together. Make the response easy to reach from the status without pulling focus away during input. Use JSON as the initial format for JSON responses. Keep horizontal scrolling inside long code or data panels and let the rest of the page reflow.

- **Edit** the response styling and its existing controls where needed. [preview.css](source/journey/preview.css) · [detail_flow.css](source/journey/detail_flow.css) · [editor.js](source/journey/editor.js)
- **Pass** when loading, success, and error states have clear text. From a successful request on a 320×568 screen, the user can reach JSON in one tap from the status. **Copy JSON** copies the active response, and JSON is selected on the initial response. Check a saved example and a native non-JSON response such as an SVG or CSV.

### M4. Get people to the results sooner

Keep the five result views. Tighten spacing around the query, count, and controls on phones. Use the existing **Filters** disclosure and applied-filter chips. Give the open panel an explicit **Done** action that closes it and returns focus to **Filters**. Current filter selections take effect as they do today.

- **Edit** the results styles and filter disclosure. [ledger.css](source/journey/ledger.css) · [browse.js](source/journey/browse.js)
- **Pass** when the first card starts around one control row earlier in the 390×844 weather results, with its title and primary action visible. At 320px, apply JSON, close Filters, open a result, then go back. The filter, query, selected view, and position are restored. Remove the filter and try the dataset view and empty state.

### M5. Polish search on a real phone

Keep the home page centered on search. Check the field and suggestions with the keyboard up, a long query, and Hindi text. Use the existing search menu on results pages. Make changes where the field, suggestions, or dismissal actually break on a handset.

- **Edit** the home and suggestion layout. [frontdoor.css](source/journey/frontdoor.css) · [autocomplete.css](source/journey/autocomplete.css)
- **Pass** when an iPhone and an Android phone can type, select a suggestion, submit, and dismiss it with the keyboard open. **Contribute**, the search examples, and catalog counts work with the keyboard closed. The menu closes and returns focus to its trigger.

## How to hand a task to Terra

Paste one of the five tasks and this instruction into a fresh session. M1–M3 touch the same detail surface, so give each task the previous reviewed result as its starting point.

> Work on task M1 from Mobile-UI-Plan.md. Start with the listed source files and current checkout. Reproduce the issue at 320×568 and 390×844. Make the smallest coherent change that passes the task’s checks, using the current components and brand styles. Take before and after screenshots of the same state. Compare the same screen at 1440×900, run the matching tests, and report the changed files, what you verified, and any remaining device checks. Leave the result on localhost for review.

Rebuild generated assets from the project root.

```sh
(cd source/journey && python3 -B build.py --offline)
python3 -B publish.py
```

Open [the local preview](http://localhost:8777/) or start it with `python3 -B preview_site.py --port 8777`.

Run the matching check from `source/journey`.

| Task | Existing check |
| --- | --- |
| M1 | `python3 -B -m unittest test_detail_flow test_brand` |
| M2 | `python3 -B -m unittest test_detail_flow test_json_default` |
| M3 | `python3 -B -m unittest test_json_default` |
| M4 | `python3 -B -m unittest test_browse` |
| M5 | `python3 -B test_home.py` and `python3 -B -m unittest test_autocomplete` |

Start review at 320 and 390px. Run the combined flow at 375, 430, 768, 1024 and 1440px before release.

## Release check

Walk **Home → Results → Detail → Try or open the provider → Back** on a phone. Include a keyless API, an API with a key requirement, a dataset with a long title, and a search with no matches. Verify 44px touch targets, visible keyboard focus, readable error states, reduced motion, and no page-wide sideways scroll at 320px. Allow separate scrolling where a code block or data table needs it. [W3C reflow guidance](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)

Record who can complete the flow and where they hesitate. The first comparison is how many actions and how much scrolling it takes to get from a result to a useful sample or response.

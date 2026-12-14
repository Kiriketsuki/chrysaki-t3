# Session panel motion

The panel polls every two seconds. Previously every poll replaced all cards and the status glyph. The panel now retains each session by ID, updates changed content and preserves the server's newest-first ordering.

| Event | Treatment |
|---|---|
| Connecting, live, unreachable, recovery | Show the label immediately. Fade the incoming connection glyph once. Successful repeat polls leave it mounted. |
| Insert or return to empty | Enter from 2 px below at 65% opacity. Remove departed sessions immediately. |
| Context and quota changes | Retarget the fill from its current scale. Print the reported percentage immediately. |
| Warning at 80%, critical at 90%, recovery | Switch fill color and glyph immediately. Fade the replacement glyph. |
| Stale after ten minutes | Dim the card and replace its age glyph. Restore full opacity on fresh data. |
| Totals, ages, reset times | Update tabular digits directly. |
| Hover and focus | Cards are read-only. Lift only the pointed glyph by 1 px on hover-capable devices. Native selection and scrolling remain available. The panel has no press, open, route, drag or keyboard-focus action. |
| Reduced motion | Show final geometry, opacity, icon and text on the first update. |

IBM recommends productive motion for frequent work and reserves expressive movement for occasional events. The panel uses a short ease-out with a longer entrance and a shorter glyph fade. [Carbon motion](https://carbondesignsystem.com/elements/motion/overview/)

Spring stiffness, mass and damping control the path to equilibrium. A quota meter should approach its reported value monotonically, so the panel uses a bounded cubic Bézier curve. [Motion spring parameters](https://motion.dev/docs/spring)

The RAIL response and frame budgets informed the first-frame and cadence measurements. The accessibility rule opts into motion only when the browser reports no preference. [RAIL](https://web.dev/articles/rail) · [Reduced motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)

## Browser measurements

Chromium at 520 × 360, one page at a time. The replay intercepts the API with seed 21 and invokes the panel's own poll function. Ten repetitions cover insertion, an ordinary increase, a critical crossing and loss of connection. The long variant uses 220/200/180 ms for entrance/data/signal. Before uses the HTML from commit 7569819. Video runs use the same feed plus a stale warning and return to empty.

First change is sampled at the first rendering opportunity after DOM update (for bars, geometry must also differ). Settled is the first sampled frame without pending or running animations. These are browser frame observations, excluding network latency and physical display scanout. Stream CPU is Chromium renderer main-thread task duration during 30 updates spaced 150 ms apart. FPS counts animation-frame callbacks. Layout shift sums browser layout-shift entries during the four-case replay.

Times are milliseconds, shown as median [minimum–maximum], ten trials per cell.

| Replay | Case | First change | Settled |
|---|---|---:|---:|
| before | insert | 2.8 [2.0–15.9] | 2.8 [2.1–16.0] |
| before | bar | 16.7 [16.4–18.4] | 16.7 [16.4–18.4] |
| before | threshold | 16.5 [12.3–16.8] | 16.6 [12.3–16.8] |
| before | status | 16.6 [13.4–19.5] | 16.6 [13.4–19.6] |
| after | insert | 3.4 [2.3–19.4] | 135.6 [127.3–136.7] |
| after | bar | 17.0 [16.1–17.8] | 100.4 [100.0–116.9] |
| after | threshold | 16.7 [16.4–17.5] | 116.8 [100.0–118.4] |
| after | status | 16.7 [16.6–16.8] | 100.1 [100.0–100.4] |
| long | insert | 16.7 [13.3–17.8] | 233.4 [229.9–233.6] |
| long | bar | 16.9 [16.8–17.3] | 208.4 [199.9–216.9] |
| long | threshold | 16.7 [16.7–16.9] | 200.5 [200.1–217.1] |
| long | status | 16.7 [16.6–18.9] | 183.5 [183.3–184.0] |
| reduced | insert | 2.5 [2.0–3.8] | 2.5 [2.0–3.8] |
| reduced | bar | 16.7 [16.3–16.8] | 16.7 [16.3–16.8] |
| reduced | threshold | 16.6 [16.5–17.4] | 16.6 [16.5–17.4] |
| reduced | status | 16.6 [15.3–17.5] | 16.6 [15.3–17.6] |

| Replay | Stream FPS | Renderer CPU ms/update | Main-thread duty | Replay shift sum |
|---|---:|---:|---:|---:|
| before | 60.0 | 4.81 | 3.2% | 0.04011 |
| after | 59.9 | 7.15 | 4.7% | 0.00000 |
| long | 60.0 | 6.31 | 4.2% | 0.00000 |
| reduced | 60.1 | 4.85 | 3.2% | 0.00000 |

The short variant settled sooner for all four cases. At the stress-feed interval the long bar was still moving when the next value arrived. The shorter transition leaves a stationary interval between samples. The numeric value is available throughout. Animation and DOM comparison add renderer time relative to the baseline. The measured stream still delivered approximately 60 frame callbacks per second on this machine. CPU figures cover main-thread tasks, excluding GPU and browser-process CPU.

Changing from “live” to “server unreachable” shifted the status glyph in the original header. Reserving space for the longer label removed measured shift in the final replay. Reduced motion settled at the first observed frame in every case. Measurements use headless Chromium 158 on this shared workstation. Repeat the replay with Playwright on NODE_PATH and its FFmpeg installed using `node research/motion/replay.cjs`.

## Round two · steady feed

Chromium received 60 updates per run, 150 ms apart, repeated ten times for each revision. Each update incremented turns and changed usage by one percentage point. The three revisions rotated through the first, second and third slots. Each trial used one fresh page and allowed the entrance to settle before the first update. CPU covers renderer main-thread tasks across the full interval, including animation between polls.

| Revision | Median CPU ms/update [min–max] | Long tasks ≥50 ms across 600 updates | Shift sum |
|---|---:|---:|---:|
| before | 2.07 [2.01–2.63] | 0 | 0.00000 |
| round1 | 5.27 [4.78–5.93] | 0 | 0.00049 |
| round2 | 1.78 [1.60–2.48] | 0 | 0.00000 |

One isolated update per revision, measured through the next 150 ms. Style and layout times are CDP counters. Poll wall time measures the asynchronous poll through DOM writes. The remainder of task duration includes other renderer work.

| Revision | Task ms | Poll wall ms | Style passes | Style ms | Layout passes | Layout ms |
|---|---:|---:|---:|---:|---:|---:|
| before | 4.94 | 0.20 | 1 | 0.24 | 1 | 0.38 |
| round1 | 9.37 | 0.70 | 6 | 0.76 | 1 | 0.25 |
| round2 | 3.92 | 0.80 | 1 | 0.10 | 1 | 0.25 |

A one-point update in round one started a 100 ms CSS transition. The trace recorded seven Paint, seven PrePaint and seven Layerize events, compared with two, one and one at baseline. Style ran six times. Layout ran once in all three revisions. DOM construction and comparison also added synchronous work inside poll. Source inspection confirms the renderer does no geometry reads or JavaScript frame loop. The steady-stream comparison above excludes the frame sampler used in round one and should be compared within its own table.

Round two still writes the reported scale and percentage on every change. Within the same severity band, changes under two percentage points settle immediately. Larger changes and every band crossing retain the original transition. The isolated trace returns to two paints, one prepaint and one layerization. The longer replay also exposed a small footer shift when turns gained a digit. Reserving space for the turns label eliminated it in this fixture.

Run `node research/motion/stream.cjs` for the rotating trials and `node research/motion/replay.cjs --round2` for the interaction timings and updated videos. The raw stream measurements and isolated trace aggregates are in `stream.json`.

The final interaction replay settled in a median of 136 ms for insertion, 108 ms for a large bar change, 117 ms for crossing into critical and 100 ms for going offline. Its measured layout shift was 0.00000.

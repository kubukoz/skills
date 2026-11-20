---
name: pr-walkthrough
description: Build a standalone single-file HTML review aid (walkthrough) for a pull request — tabbed sub-pages per significant change in a no-prior-knowledge reading order, renames/refactors split from real changes, every diff shown with syntax highlighting and inline review notes, a glossary with hover popups on terms, and interactive playgrounds for complex business logic. Use when the user asks for a "PR walkthrough", "review aid", "explainer page for this PR", or similar.
---

# PR walkthrough page

The output is one self-contained `.html` file. The reusable parts (CSS, diff renderer,
glossary/tooltip engine, tab navigation) live in `assets/engine.html` and are **not**
rewritten per PR. You write only the page-specific content; `scripts/build.py` merges it
with the diff and pre-rendered syntax highlighting, and checks that nothing is missing.

A complete worked example (a fictional PR adding a planning step to a shelf-ranking service) is in
`examples/example-content.html`. Read it before writing a new one. It's the reference for
tone, density, note quality and playground style.

## Workflow

### 1. Gather and understand

- PR metadata: `gh pr view <n> --json number,title,headRefName,baseRefName,commits,additions,deletions,changedFiles,body`.
- Diff: `git diff -M <base>...<head> > /tmp/pr<n>.diff` (three dots = against the merge base;
  `-M` so renames show as renames). If you already know the exact base commit (for example
  for a merged PR), `git diff -M <base> <head>` is equivalent. Any paths work; the `/tmp/pr<n>…`
  names here are only defaults.
- Read every changed file in full **at the head revision**, plus the unchanged code it talks
  to. Notes and glossary entries must be grounded in the code, not guessed from names.
  Delegate reading to Explore agents if the PR is big. The working tree may be dirty or on
  another commit, so read through `git show <head>:<path>` unless you've confirmed the
  checkout is clean and at head.
- Header numbers come from the range you embed: files and +/− from `git diff --shortstat`,
  and commits from `git rev-list --count <base>..<head>`. Don't use `gh`, which can disagree,
  for example after a rebase or for a merged PR.

### 2. Classify and order

Sort every hunk into one of:
- **Main**: new behaviour, changed decisions, changed data written or read.
- **Supporting**: config, metrics, wiring/DI, new types that only exist to serve a main change.
- **Mechanical**: renames, moves, signature-only changes, formatting. These get their own tab,
  usually with a Before → After table, and are flagged as safe to skim. If a file mixes a
  rename with a real change, show it on the real change's tab and say in the intro
  ("Besides the rename from X, there are three real changes: …").

Tab order: **Overview → main changes → supporting → renames → tests → Glossary.**
Within the main changes, order them so that no tab depends on anything explained later. Usually
that's the core new logic first, then its dependencies (readers, stores), then the code that
integrates it. If A uses B, either explain B first or make sure A's tab is readable while
treating B as a black box with a one-line description.

**Every file in the diff appears on exactly one tab.** Unit specs go on the same tab as the
code they test (the engine sorts tests after code). The Tests tab holds whatever's left
(integration tests, shared fixtures) and is the place for test coverage gaps.
A file whose only change is mechanical goes on the Renames tab wherever it lives,
including integration tests; the Tests tab is for tests with real changes.

### 3. Write the content file

Create `/tmp/pr<n>-content.html` with these parts, in this order:

```html
<title>PR 123 Rate Limiter</title>            <!-- 2–4 words, first line -->

<header>
  <span class="eyebrow">PR #123 · feature-branch → main</span>
  <h1>Human title of the change</h1>
  <p class="muted">2–3 sentences: what changes in behaviour, and why.</p>
  <div class="meta"><span><b>2</b> commits</span><span><b>14</b> files</span><span><b>+480</b> / −90</span><span>commit <b class="mono">abc1234</b></span></div>
</header>

<template id="t-overview"> … </template>       <!-- one <template id="t-ID"> per step -->
<template id="t-glossary">
  <h2>Glossary</h2>
  <p>Terms used in the PR and in these notes. Underlined terms elsewhere on the page show their definition on hover or focus. Clicking one brings you here.</p>
  <div id="glossary"></div>
</template>

<script id="page" type="application/json">
{ "id": "pr123",
  "steps":    [["overview","Overview"], …, ["glossary","Glossary"]],
  "prose":    ["token bucket","burst", …],
  "notes":    { "service/Limiter.scala":     { "42": ["flag","…html…"], "53": [["note","…"],["flag","…"]], "-17": ["note","on deleted old line 17"] },
                "service/LimiterSpec.scala": { "88": ["note","…"] } },
  "glossary": [["id","Label","alias1|alias2","Group","Definition, may contain <code>html</code>."]] }
</script>

<script>
window.PAGE_INIT = {            // optional; called with the panel element each time that tab is shown
  planner(root) { … }
};
</script>

<style> /* optional page-specific extras */ </style>
```

The page data has to be valid JSON (no comments, no trailing commas), and any `</` inside strings
has to be written `<\/`.

**Tab templates.** Each one is an `<h2>`, a short intro `<p>` that says what the reader is looking at
and what matters, optional tables, `.flow` diagrams, `.note` callouts or a playground, and then
the diffs:

```html
<div class="diffs" data-files="service/Planner.scala,service/PlannerSpec.scala"></div>
```

`data-files` is a comma-separated list of substrings matched against each diff path, so a
directory prefix like `personalisation-client/` grabs a whole module. Keep the patterns specific
enough that no file lands on two tabs.

**Overview tab.** Start with a one-sentence statement of what used to happen and what happens
now. Add a `.flow` of the call path, with `<span class="box new">` for new components. Then a
"Reading order" table with the columns Step / What / Weight (Main change, Supporting, Mechanical).
If the most important review points span several files (for example, a store, a reader and the
planner together cause a bug), add a `<div class="note"><span class="eyebrow">Key review
points</span>…</div>` at the end of the Overview. Include at most four points, each under
30 words, and name the tab where each is explained. The detail goes in the line notes, not
here, and smaller points stay as line notes only. The Overview's 120-word limit doesn't
include this box.

**Inline notes** (`notes`). The key is a path suffix that's unique within the diff. Each file
that has notes needs its own key, so notes on a spec shown on the same tab as its code
go under the spec's key, not the code's. Line keys are
**new-file** line numbers of `+` or context lines (`"42"`), or `"-N"` for old-file line N of a
deleted line. The note renders below that line. A value is either one `[kind, html]` or a list
of them, so a line can have several notes. A file with notes opens expanded. Get line numbers
with `build.py --diff <diff> --lines <path-substring>`, which prints the diff with each line's note
key in the margin. A note can only attach to a line that's in the diff. If the relevant line is
unchanged and outside every hunk, attach the note to the nearest changed line or the test that covers it. There are two kinds:
- `note`: explains the why, or links to another part of the PR. "Moved out of
  `executeAndStore` unchanged." "This test pins down the behaviour flagged above."
- `flag`: a review hint. Use it for a possible bug, an implicit contract, an edge case, an
  untested path, or a behaviour change someone downstream might depend on. Say what goes
  wrong and when, and suggest the fix if it's obvious.

Don't narrate code that's self-explanatory. Aim for a handful of notes per important file and
none on mechanical ones. Wrap identifiers in `<code>`.

**Glossary.** Include domain terms the PR relies on (even pre-existing ones a newcomer wouldn't
know), every new type or concept the PR introduces, and the library or language features that a
reviewer from another stack would need (for example a cats combinator or a Scala 3 feature).
Group them as `Domain`, a group named after the PR's main feature, `Storage`, and the
language or library (for example `Scala`). In the definition, say what it is, where it
comes from, and anything surprising ("drawn again on every event, not fixed per profile"). The
aliases (`a|b|c`) are the exact spellings used in `<code>` chips. Matching is case-insensitive,
so an alias must not repeat another entry's label or alias (the build warns about that). A `<code>`
chip whose entire text is a label or alias gets a dotted underline and a hover popup automatically.
This works in paragraphs, lists, tables, notes, labels, `.hint`, `.check` and `.result`, including
the HTML that `PAGE_INIT` renders when the tab opens; it doesn't cover later re-renders.
`prose` lists plain-text phrases to underline on their first occurrence in each paragraph. Each phrase
must equal a label or alias (or be a prefix of a label). Add a term there only if it appears in running
text without `<code>`.

**Playgrounds.** Build one for any non-trivial decision logic, such as branching on several
inputs, time windows, thresholds or state machines. Rules:
- Keep the logic in a pure function inside `PAGE_INIT`, separate from the DOM code, so that it's
  easy to check against the source.
- Mirror the real code: same check order, same short-circuiting, same defaults (read
  them from the config in the diff and state them in a `.hint`).
- Controls on the left (`.controls > .field` with `<select>` or range + `<output>`). On the
  right, a trace (`.trace`) with one `.check.yes|.no|.na` row per condition, showing the code
  expression in mono, then a `.result.go|.stop` with the outcome and its side effect
  (metric tag, downstream call).
- Hide controls that can't affect the result in the current state (`field.hidden = …`).
- Add a visual when time or ranges are involved, for example a `.bar` timeline: `.seg.back`,
  `.seg.roll` and `.seg.after` for the segments (positioned with inline `left`/`width`), `.now`
  for the current point, `.mark` for a threshold, and `.bar-labels` below it.
- Markup for the trace (`.result` is a flex row, so put secondary text in `<small>`, not `<br>`):
  ```html
  <div class="check yes"><span class="dot">✓</span><div>experimentsChanged = true<div class="muted mono" style="font-size:12px">a =!= b</div></div></div>
  <div class="check no"><span class="dot">–</span><div>…</div></div>
  <div class="check na"><span class="dot">·</span><div>not reached</div></div>
  <div class="result go">Personalise <small>→ call the Ranker, store</small></div>
  <div class="result stop">Noop(NoChange) <small>skipped.count reason:no_change</small></div>
  <div class="bar"><div class="seg back" style="left:0;width:60%"></div><div class="seg roll" style="left:60%;width:20%"></div><div class="seg after" style="left:80%;right:0"></div><div class="now" style="left:70%"></div></div>
  <div class="bar-labels"><span>start</span><span>back-off ends</span><span>everyone through</span></div>
  ```
- If you re-render HTML on input, call `markTerms(el)` on it afterwards if it contains term `<code>`s.
- Put it at the top of that logic's tab, above the diff, so the reader plays first and then
  reads the code. The worked example's `planner` init is the model to follow.

Available CSS building blocks (all theme-aware): `.eyebrow .muted .mono .flow .box(.new)
.arrow .tablewrap table .note .sim .controls .field .hint .range-row .trace .check .dot
.result(.go|.stop) .bar .seg(.back|.roll|.after) .now .mark .bar-labels .files .file`. Colour tokens: `--accent --ok --warn
--skip --add --del` each with a `-soft` variant. Use these instead of new colours.

**Prose style.** Use plain, short, declarative sentences. Explain the behaviour, not the diff
mechanics. No hype and no "this elegant change". British or American spelling should follow the
codebase.

**Keep it short.** The reader is reviewing code, and the page should get them into the diff
fast. These limits come from the worked example; stay close to them:
- Tab intro: 1–3 sentences (about 20–40 words). The Overview can be about 120 words
  plus its flow and table. All the tab prose together should be about 500 words for a PR of
  roughly 25 files.
- Note: usually one or two sentences, about 20 words. 45 words is the most. If a point needs
  more, it's a finding that spans files: give it one line in the Overview's key review points and
  keep each line note short.
- Glossary definition: 1–2 sentences, about 25 words.
- Playground code: about 50 lines. Simulate the decision, not every parameter. Make a setting
  adjustable only if it changes which branch runs.
- Don't say the same thing in a tab intro, a note and the glossary. Put each point in one
  place, the one closest to the code it's about.

When you've finished, read the content file again and cut. Remove sentences that restate the
code, hedges, and second examples.

### 4. Build and verify

```sh
python3 ~/.claude/skills/pr-walkthrough/scripts/build.py \
  --diff /tmp/pr<n>.diff --content /tmp/pr<n>-content.html --out /tmp/pr<n>-walkthrough.html
```

Fix every warning. The build reports files not shown on any tab, files shown on two tabs,
notes on lines that won't render, steps without templates, invalid page JSON and (on macOS,
through JavaScriptCore) JavaScript syntax errors. Syntax
highlighting needs `bat`. Without it the page still works, just without colours.

The syntax check doesn't catch runtime errors, and there's usually no headless browser available.
Read the `PAGE_INIT` code again and trace two or three playground states by hand against the real
code, including one that short-circuits early. Tell the user it hasn't been run in a browser.
Finally, `open` the file and tell the user its path. Offer once to publish it as a private
Artifact. Don't publish it unasked, since it contains source code.

### Engine changes

If a PR needs something the engine can't do, add it in `PAGE_INIT` or the page `<style>`.
Change `assets/engine.html` only for improvements that every future page should get, and then
check the example still renders (it has no diff, so check the page loads and the playground works).

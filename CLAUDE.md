# Working on ComfyShelf

ComfyShelf is a friendly front end for ComfyUI: one command installs everything, the UI drives everything, and the
full ComfyUI canvas is there when wanted. Every piece of text and code is judged against that: would a newcomer
understand it, and does it work without a manual?

## Writing: the rules

Three audiences, three registers. Decide which one you are writing for before you write a word.

### 1. The UI (labels, buttons, menu entries, tooltips, status text)

Terse. A label is a noun or a verb, not a sentence: "Install", "Collection", "Pause after this job". A tooltip
names the thing in two to six words. Never explain a feature in a hint; that is for the docs.

A setting is the exception: its label cannot say it all, so every setting has a tip (`tip=` in `app/prefs.py`, and on
Inspect's options) shown on its label. A tip says what the setting does and what to weigh, in one or two plain
sentences, as an app talking to its user. A test fails when a setting has none.

### 2. Dialogs, notices and errors (anything that is a sentence)

An app talking to a user, not two friends chatting. Write full sentences that say what will happen, to what, and
what the user can do.

- Name the thing. Never "it", "them", "its", "those" unless the noun is in the same sentence. The user cannot see
  what you were thinking about.
  - Bad: "The engine restarts with them: running jobs stop."
  - Good: "Installing restarts the engine. Any running job will be cancelled."
- Say what happened, from the user's side, not the system's.
  - Bad: "16 not taken", "16 left there"
  - Good: "16 need missing nodes"
- One idea per sentence. No colons chaining clauses, no parentheses holding a second thought.
  - Bad: "This engine's queue lives in memory: a restart empties it."
  - Good: "The queue is not saved. Restarting the engine would lose every queued job."
- No chat idiom: "lands on", "goes at the next apply", "let them in", "back to the prompt's".

### 3. Documentation (README, docs/)

Written for a stranger who has never used ComfyShelf and may not use ComfyUI. The README is a sales page and an
install guide, nothing more: what it is, why it is better, a screenshot, the install command, and links. Everything
else goes in docs/.

- `docs/guide/` is the user guide, one page per topic. `docs/dev/` is for developers. The app shows both under Help,
  and the website will too, so write them as pages of a site, not as notes.
- Each page starts with front matter: `title`, `group` (its place in the menu) and `order`. A new page is a new file,
  and is listed in `docs/README.md`.
- A feature that changes what a user sees or does updates its page in the same commit.
- The settings tables in `docs/guide/settings.md` are written from `app/prefs.py`: after changing a setting, run
  `python -m tools.docs_settings` (a test fails until you do).
- Design plans, reviews and notes between agents go in `notes/`, never in docs/.

- Plain sentences and short paragraphs. One topic per paragraph, with a heading.
- Relevance first. A reader wants to know what they can do, not how it is implemented. Hash lengths, SQL, how a
  job is re-queued to reorder it, and which library renders the page do not belong in user docs.
- No shorthand from the chat that built it. Phrases like "a first visit lands on a page that makes an image" or
  "Auto puts one back" mean nothing to a reader who was not in that conversation.
- No walls of text. A paragraph longer than five lines gets split or cut.
- Settings and limits are reference material: tables and short lists, in docs/, not in the README.

Before finishing any text, read it as the stranger would. If a sentence only makes sense to someone who watched the
feature being built, rewrite it.

## Code: the rules

- Open-closed. Adding a tab, tool, settings page, compare mode, API route, model source or template is one new
  file; nothing existing changes. The registries are found by file name (see docs/dev/development.md, "Adding things").
- Core and extensions (`notes/extensions.md`). A new feature is an extension: `extensions/<id>/`, written with what
  anybody's may use (`app/extension.py`, `web/src/extension/index.ts`) and nothing else of the app's. What is missing
  there is added there, on purpose. After changing an extension's `page/`: `npm run extensions` in `web/`.
- Atomic design in `web/src/ui/`: atoms, molecules, organisms, templates. Features build pages from those and never
  use Mantine directly (lint enforces it). Behaviour is fixed once in the shared component, not per instance.
- Nothing shifts under the cursor. A bar or panel that appears must not push content.
- Every action has a visible control. Keyboard shortcuts are a convenience, never the only way.
- Docker images are self-contained. What runs is what was built and tested.
- A request does its own part and answers. Adding to the queue, pausing, cancelling and saving a file are ComfyShelf's
  own work: they never wait for an engine. What an engine must be told (take the next job, stop this one) is the
  queue's worker's, or is told beside the request (`jobqueue.wake`, `jobqueue.tell`). Before adding a call to the
  engine inside a request, ask what the request would wait on if the engine took ten seconds to answer.
- One-off migrations or data fixes go on a throwaway branch, not on main.
- After an API or schema change: `npm run api` in `web/`, then `tsc`.
- A `window.tsx` exports a `window`, so its component is a file of its own: the development server's reloading breaks on it
  otherwise, and only there. `e2e/development.spec.ts` opens the page as `./shelf dev` serves it.
- Before a push, run `tools/check` (the tests the changed files call for; name browser specs to run only those).
  Commit and push after each change. A push runs only the quick checks in CI; the browser tests and the Docker
  images run nightly, or with `gh workflow run CI`. Keep both green.

## Working with the owner

- Answer the question first, then do the work. A one-line question gets a one-line answer before any tool runs.
- Never go more than a few minutes without a message when doing a long task.
- When something is wrong, say what is wrong and fix it. Do not ask whether to fix it.

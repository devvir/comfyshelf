# Texts: everything ComfyShelf tells a model, open to its user

2026-12-26. A newcomer never has to see an instruction. Somebody who knows what they want can read and change every one of
them, without the code and without asking anybody.

**What it covers.** Whatever ComfyShelf writes to a language model or adds to what a video model reads: the prompt helper's
styles and tasks, the Movie Builder's instructions, types, looks, wording, camera words and forms. Not covered: the prompts
inside templates, which are nodes on the canvas already.

**A set** (`app/texts`: `Texts`) is a list of entries with the same fields: "Movie types", each with what is said to the
writer and what is said to the video model. It is declared by whoever uses it: a module of `app/texts/` for the core, `TEXTS`
in an extension. A set may let its user add entries (`grows`) and switch them off (`switches`).

**Whose they are.** A change is of the space it was made in. A movie may have its own on top (its `brief.texts`). What was not
changed follows ComfyShelf's, so an update improves it. A change can always be put back, and ComfyShelf's own is shown beside it.

**Holes.** `{cast}` in a text is where ComfyShelf puts the cast. Each entry names its holes. A word in braces that is none of
them stays as written. A line whose holes all have nothing to say is left out ("Pace: {pace}" when no pace is chosen).

**What cannot be changed** is shown too, under the text: `always`, what is added whatever the text says.

**Beside it**, for the Movie Builder: what would be sent (a preview), what was sent and answered (kept with the movie), the text
of a scene written by hand, its seed, and the template each kind of scene is made with, which opens in the canvas and can be
another.

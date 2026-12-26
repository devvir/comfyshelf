# The Movie Builder

An extension (`extensions/movies`). Somebody writes a story in their own words and language, naming people as they would
to a friend, and gets a film. What a video model needs (pictures by number, descriptions repeated, a time for every cut)
is worked out, never asked for.

## The parts, smallest first

**Cast.** A dictionary: a name, what it is (woman, man, place, thing), a picture of the gallery, how it looks when the
picture does not say it, how the voice sounds. A name stands for all of that wherever it is written. It works for a
place or a ring as it does for a person.

**Shot.** One take of the camera, in words, with names. `Paula looks at George. George pretends not to notice.` A length
in seconds, worked out unless it is typed.

**Scene.** A place and the shots that happen there, made in one go by the model, so faces, voices and light hold from
one cut to the next. Its length is its shots', within what the model makes in one go (5 to 15 seconds for MiniMax H3).

**Movie.** The scenes in order, joined. A look said of every scene. The template and its settings.

## Who does what

| | Done by | Why |
|---|---|---|
| Names to what the model reads | Code (`script.py`) | Always the same, checked by tests |
| Times of the cuts | Code | Adds up exactly, and holds what was typed |
| A story to scenes and shots, filling the gaps | A language model (`director.py`) | It is judgement |
| A length to "for a few seconds" | The language model in its first draft, code after that | An edit must not wait for a model |

The language model writes **names, not pictures**: the script it gives back is read and edited by a person. It is the
largest one there is that can do it. MiniMax H3's own text encoder is a language model of 32 billion parameters and is
already installed for H3, so the first choice needs no download. The small one of the prompt helper is the other.

Its answer is plain lines, not JSON, which small models get wrong:

```
SCENE: A small cafe at dusk
SHOT 4s: Wide shot. Paula looks at George across the room.
SHOT 3s: Close-up of George. George pretends not to notice.
PERSON: John, man, a tall man in a grey suit
```

What cannot be read as one of these belongs to the line before. People it adds are cast without a picture.

## What the model gets

For each scene: the look, the place, then the shots with a time at each cut. Outside quotes, each name becomes `the
woman in picture 1`; without a picture, the description, the same words every time. Only the pictures of who is in the
scene go with it, numbered anew. A voice is said once for whoever speaks. The page shows this text for every scene.

## Living document

The movie is saved as it is written. Nothing is made until **Queue**, which makes the scenes that are new or changed. A
fingerprint of all a scene's video depends on says which: a scene edited and edited back keeps its video. The movie is
joined again when every scene has its video.

## Not known yet

How well each language model divides a story, and how closely H3 keeps the cut times it is given, can only be seen on a
machine with a GPU. What each is told is in `extensions/movies/server/director.py` and `script.py`.

## Later

- The last frame of a scene, or a clip of a voice, as a reference for the next (H3 takes both).
- Music over the whole movie, and the movie opened in the video editor as a project with a clip for each scene.
- A picture made for a character or a place that has none.
- Vision: what a cast picture shows, read from it.

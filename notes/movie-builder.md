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

**Brief.** What its maker says of it: type, look, length, tone, pace, how much may be added. Every list has Custom.

## Who does what

| | Done by | Why |
|---|---|---|
| Names to what the model reads | Code (`script.py`) | Always the same, checked by tests |
| A scene in the words each video model was taught with | Code (`makers/`, a file for each) | H3 has a fixed form, LTX wants one paragraph, Wan one take. The script knows of none |
| Times of the cuts, lengths from words | Code | Adds up exactly, holds what was typed, and an edit must not wait for a model |
| Camera, framing, cuts | A list in plain words (`camera.py`), chosen by the writer or by hand | A newcomer reads "Slowly closer: something matters", H3 gets "Push In" |
| Story to plan, plan to shots, changes, a look over it, a story made up | A language model (`director.py` asks, `writer.py` takes in) | It is judgement |

The language model writes **names, not pictures**: the script it gives back is read and edited by a person.

**It is asked for little at a time.** First the plan: scenes, people, what happens. Then the shots of each scene on their own,
several at once where there is room. A long movie is many short answers, a small model does well enough, one bad answer
costs one scene, and there is something to read after seconds.

**Notes on the type go by the size of the model.** A large model knows what a sitcom in the style of Friends is, and three paragraphs of advice
make it worse. One under 20 billion parameters is given the notes of the type (`kinds/*.md`). The setting forces either.

**Its answers are plain lines**, not JSON, which small models get wrong:

```
TITLE: Late again
PERSON: John | man | tall, in a grey suit | deep
SCENE 8s: The cafe, at dusk | Paula looks at George, who pretends not to notice.
SHOT 4s | wide shot, push in | Paula looks at George. | cups
```

What cannot be read as one of these belongs to the line before. People it adds are cast without a picture.

**Nothing it does is final.** The script is kept before each change (`x_movie_versions`), Undo and Earlier scripts go back. What
is typed while it writes is merged with what it wrote, on the page (`draft.merged`).

**For training a writer some day:** each version says what was asked for and the script before it, and the last one the script a
movie was made with. The pairs are in the database already.

**Left out on purpose:** nudity and anything sexual (`director.RULES`). The cast is made from pictures, which can be of real
people.

## What the model gets

For each scene: the look, the place, then the shots with a time at each cut. Outside quotes, each name becomes `the
woman in picture 1`; without a picture, the description, the same words every time. Only the pictures of who is in the
scene go with it, numbered anew. A voice is said once, where the line is, and never without one: told of a voice with nothing to say, H3 makes the words up. `sense.heard` says that nobody (else) speaks. The page shows this text for every scene.

## Whose the words are

Every word of ours that a model reads is in `server/words.py`, as texts the user can change (`notes/texts.md`): for every movie of
the space, or for one. The code fills their holes and never writes a sentence of its own for a model. What cannot be changed is
`AUDIENCE`, which is shown as such. Changing a text does not make a movie's scenes old, unless it was changed for that movie.

## What goes without saying

`sense.py` holds what a person would not think of saying. H3 and the few-step models sample without guidance, so a negative
prompt has no effect: what should happen is said instead. A gesture's explanation is said only in a shot that has the
gesture, because naming one makes the model draw it. Each shot says its place, what fills it, and who is still there: H3 takes
each cut as a new picture, and filled the gap with the background of somebody's reference picture.

## Living document

The movie is saved as it is written. Nothing is made until **Queue**, which makes the scenes that are new or changed. A
fingerprint of all a scene's video depends on says which: a scene edited and edited back keeps its video. The movie is
joined again when every scene has its video.

## Where its videos are

Every video made for a movie is noted by its job (`x_movie_takes`). While the movie is not finished its scenes are in the gallery and
their cards stand for the movie. Joined, they become artifacts of kind `part`, found by the movie's own job name (`own_job`), which
every joined version shares. The script, a rejoin and an earlier script find them there (`library.made_by`). They are kept while the
movie is, even if its joined video is deleted, and go back to the gallery when the script is deleted without one.

## Not known yet

How well each language model writes, and how closely each video model keeps to the cuts and the camera it is told, can only be
seen on a machine with a GPU. What each is told is in `director.py` and `makers/`.

## Next

- Pictures of the cast made from their **Look**, and a first picture for each scene. This gives LTX and Wan the same faces in every scene.
- Going on from the last frame of the scene before.
- More makers: LTX-2.3, Kandinsky 5.

## Later

- The last frame of a scene, or a clip of a voice, as a reference for the next (H3 takes both).
- Music over the whole movie, and the movie opened in the video editor as a project with a clip for each scene.
- A picture made for a character or a place that has none.
- Vision: what a cast picture shows, read from it.

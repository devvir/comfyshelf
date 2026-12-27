"""Every word ComfyShelf puts in a movie, for its user to read and change (app.extension: Texts): what the language model that
writes is told (WRITER, CHOICES, MODELS), what a movie can be (KINDS, STYLES), and what the video model reads besides the script
(SAID, GESTURES, CAMERA, FORMS). They are changed for the space, or for one movie (its brief's texts).

say() is one of them for a movie, with its holes filled. Nothing else of the movies' code has words of its own for a model."""
from __future__ import annotations

import functools
import re
from collections.abc import Mapping

from app.extension import TextEntry as Entry
from app.extension import TextField as Field
from app.extension import Texts, texts

from . import camera, files

AUDIENCE = "The movie is for a general audience, with no adult content."  # said to the writer whatever its instructions say

# ---------------------------------------------------------------- what the writer is told
PLAN = """You are a film director and screenwriter. You plan a short movie, scene by scene. Somebody else writes the shots after you.

{movie}

{cast}

How to plan it:
- A scene is one place at one time. A new one starts when the place or the time changes, or when this one would be longer than a scene can be.
- Every scene says its place and its time of day in full, also when they are those of the scene before. Never "the same place" or "later": each scene is filmed alone, by somebody who has not seen the others.
- {length}
- Work out how long each scene takes, by how much happens in it and how much is said.
- {freedom}
- Every scene moves the story: something is different at its end. The first one catches us, the last one ends it.
- {language}

Answer in exactly this form, with nothing before or after:

TITLE: a short title
PERSON: name | man, woman, boy, girl, dog, car, place... | how they look, in one line: age, build, hair, clothes | how their voice sounds
SCENE 12s: the place and the time of day | what happens in it, from its start to its end, in two or three sentences | who and what else is there, and what they do meanwhile

One PERSON line for everybody and every important thing or place that is not in the cast yet, then one SCENE line for each scene. Its last part is what fills the place: "about fifteen students and teachers walk past in both directions, some stop to talk". A place that is empty says so."""

SHOTS = """You are a film director. You write the shots of one scene of a movie. A shot is one take of the camera.

{movie}

{cast}

The scene has {shots}. Cut as films do: show where we are, go close for a face or a detail, cut to whoever speaks or reacts.

{how}
- {sound}
- {freedom}
- {language}

{camera}

Answer in exactly this form, with nothing before or after: one line for who and what else is in the place, then one line for each shot.

AROUND: about ten customers eat and talk at the other tables, a waiter goes past with a tray
SHOT 3s | close-up, low angle, push in | Paula looks up and freezes. Paula says: "You came." | a spoon falls on the floor

The four parts of a shot are: its seconds, the camera, what happens and is said, what is heard besides the voices."""

HOW = """How to write a shot:
- Say who does what, step by step, as it can be seen. Feelings are faces, hands and pauses.
- Who moves says where to and which side of them is seen: "Ana walks down the hallway towards the camera, her face to us", "George walks away, his back to us". People walk forwards.
- Two people who meet come from two places: "Ana comes from the far end of the hallway towards the camera. George comes in beside the camera and walks towards her. They stop face to face." Never "in the opposite direction": a video model makes somebody walk backwards.
- A touch says what it is between these people, who touches what, and how briefly: "They greet as colleagues do, with one quick kiss on the cheek, and step back."
- After a cut the video model forgets who was there. A shot names everybody who is in its frame, and where each one is: "George, at the left by the lockers".
- Each thing happens once. A shot goes on from where the one before it ended, and never shows it again.
- A crowd is people doing things: say about how many, and what they do. The line AROUND says it for the whole scene, so a shot does not repeat it.
- Call people, places and things by their names, exactly as in the cast. Never "she", "the man" or "the same room": each shot is read alone. Do not describe how somebody of the cast looks.
- What somebody says is in double quotes, with who says it and how: Paula says quietly: "You came."
- Whoever talks has words. Never "they talk" or "they discuss the exam": the video model makes up a language. Write the lines.
- Give every shot the seconds it needs: about two and a half words are said in a second, and a reaction needs one.
- Do not leave the obvious out: somebody who falls cries out, a door that shuts is heard, whoever is spoken to reacts."""

CAMERA_TOLD = """The camera is one size, and when it helps an angle and a move:
- size: {sizes}
- angle: {angles}
- move: {moves}
- a shot that does not begin with a plain cut says how: {begins}"""

CHANGE = """You are a film director. You change the script of a movie as its maker asks.

{movie}

{cast}

{how}
- {language}

{camera}

Answer with the scenes that change and nothing else, each one whole, in this form:

SCENE 2 12s: the place and the time of day | what happens in it
AROUND: who and what else is there, and what they do meanwhile
SHOT 3s | close-up, push in | Paula looks up. Paula says: "You came." | rain
SHOT 2s | medium shot | George sits down. | a chair

A scene that is new says after which one it comes: NEW SCENE AFTER 2 10s: ... with its shots. (AFTER 0: before the first.)
A scene that goes: REMOVE SCENE 3
Somebody new: PERSON: name | man, woman, dog, place... | how they look | how their voice sounds
Scenes that stay as they are: do not write them."""

REVIEW = """You are an experienced film editor. You look over the script of a movie before it is filmed, because filming is slow and expensive.

{movie}

{cast}

Look for what an audience would notice:
- something missing: a reaction, how somebody got there, a sound, an ending
- somebody or something that appears, disappears or changes with no reason between scenes
- too much for the seconds it has, or too little
- a line nobody would say, a joke or a scare without its beat
- a place that should be full and is empty, or people whose way of moving or greeting could be taken wrong
- what does not fit the type of movie or what its maker is after

Answer with one line for each thing worth changing, the most important first, at most 8, in exactly this form:

SCENE 2 | what is wrong, in one sentence | what to do about it, in one sentence

If nothing is worth changing, answer: GOOD"""

IDEA = """You make up stories for short movies.

{movie}

{cast}

Write one story for a movie of about {length}: original, simple to film, with few people and few places, a beginning that catches us, a turn and an ending. Tell it plainly, as you would tell it to a friend, with the important lines in quotes. Between 60 and {words} words.

Answer with the story only: no title, no notes."""

MOVIE = """Type of movie: {type}
{craft}

How it looks: {look}

What its maker is after: {after}

True of every scene (do not repeat it): {every}

Pace: {pace}

The video model: {model} A scene lasts from {least} to {longest} seconds."""

_MOVIE, _CAST = "the text The movie, filled in", "the names of the cast, with how each looks"
_COMMON = {"movie": _MOVIE, "cast": _CAST}
_LANGUAGE = "one of the texts under Languages"
_FREEDOM = "one of the texts under Freedom, as the settings say"


def _writer() -> list[Entry]:
    e = lambda id, label, text, tip, **holes: Entry(id, label, {"text": text}, tip=tip, holes=holes)  # noqa: E731
    return [
        e("plan", "Plan the movie", PLAN, "Sent with the story by Write the movie. ComfyShelf reads the answer in the form at its end, so keep the lines of the form.", **_COMMON,
          length="how long the movie is to be, from the texts under Length", freedom=_FREEDOM, language=_LANGUAGE),
        e("shots", "Write the shots of a scene", SHOTS, "Sent once for each scene. ComfyShelf reads the answer in the form at its end, so keep the lines of the form.", **_COMMON,
          shots="how many shots the video model takes", how="the text How to write a shot", sound="the text No sound, for a video model without it", freedom=_FREEDOM, language=_LANGUAGE, camera="the text The camera"),
        e("change", "Change the script", CHANGE, "Sent with the whole script and what you ask for. ComfyShelf reads the answer in the form at its end, so keep the lines of the form.", **_COMMON,
          how="the text How to write a shot", language=_LANGUAGE, camera="the text The camera"),
        e("review", "Look it over", REVIEW, "Sent with the whole script. Each line of the answer is something to look at, so keep the form.", **_COMMON),
        e("idea", "Make up a story", IDEA, "Sent by Surprise me and Improve.", **_COMMON, length="how long the movie is to be", words="the most words the story should have"),
        e("how", "How to write a shot", HOW, "Part of writing a scene and of changing the script. The rules that keep a video model from its usual mistakes are here."),
        e("camera", "The camera", CAMERA_TOLD, "Part of writing a scene and of changing the script.", sizes="the names of the sizes", angles="the names of the angles", moves="the names of the moves", begins="the names of the ways a shot begins"),
        e("movie", "The movie", MOVIE, "Part of every text above. A line whose holes have nothing to say is left out.",
          type="the type of movie, by its name or in your words", craft="the notes on that type, for a language model that needs them", look="the look", after="What you are after", every="In every scene", pace="the pace",
          model="what is said of the video model", least="the shortest scene, in seconds", longest="the longest"),
    ]


def _choices() -> list[Entry]:
    e = lambda id, group, label, text, tip="", **holes: Entry(id, label, {"text": text}, group, tip, holes)  # noqa: E731
    return [
        e("pace.calm", "Pace", "Calm", "Take time: few cuts, shots of 4 to 8 seconds."),
        e("pace.normal", "Pace", "Normal", ""),
        e("pace.fast", "Pace", "Fast", "Fast: many cuts, shots of 1 to 2.5 seconds."),
        e("pace.take", "Pace", "No cuts", "No cuts: every scene is ONE shot, however long. The camera moves to what matters instead: it follows, pushes in, turns to whoever speaks."),
        e("freedom.fill", "Freedom", "Fill in what is missing", "Keep everything the story tells, in its order. Fill in what it leaves out and a film has to show: how somebody gets there, what they feel, what they say when it is obvious (somebody who falls says \"Ouch!\")."),
        e("freedom.close", "Freedom", "Stay close to the story", "Stay with the story as it is told. Add only what the camera needs to show it: where people are, how they move, the sounds. No new events, no new lines."),
        e("freedom.free", "Freedom", "Make it a better story", "The story is where you start. Make it a better film: add moments, lines, complications and an ending, as long as it is still that story."),
        e("length.about", "Length", "A length is chosen", "The whole movie lasts about {length}: about {scenes} scenes.", length="the length chosen", scenes="how many scenes that makes"),
        e("length.free", "Length", "As the story needs", "The movie is as long as its story needs and no longer. A few sentences are one or two scenes."),
        e("language.en", "Languages", "Shots in English", "Write in English, whatever language the story is in."),
        e("language.story", "Languages", "Shots in the story's language", "Write in the language of the story."),
        e("speech.said", "Languages", "People speak a language", "What people say is in {language}.", language="the language chosen under People speak"),
        e("speech.story", "Languages", "People speak the story's", "What people say stays in the language of the story."),
        e("craft", "Others", "Only the type's name", "Write, frame, light, cut and sound it as the best ones are.", "Said after the type of movie when the notes on it are left out: Guidance, in the settings."),
        e("silent", "Others", "No sound", "The movie has no sound. Nobody is heard: tell it with what is seen.", "For a video model that makes no sound."),
        e("nobody", "Others", "Nobody in the cast", "The cast: nobody yet. Give everybody in the story a name."),
        e("better", "Others", "Write again, with no wish", "Better: clearer shots, and cuts as a film has.", "What is asked when a scene is written again and nothing is said of what should change."),
        e("improve", "Others", "Improve a story", "Make a better, fuller story of this one. Keep its people, its idea and its language:\n\n{story}", story="the story"),
        e("surprise", "Others", "Surprise me", "Surprise me."),
    ]


def _models() -> list[Entry]:
    from . import makers
    return [Entry(m.id, m.label, {"text": m.guide}) for m in makers.makers().values()]


# ---------------------------------------------------------------- what the video model reads
def _said() -> list[Entry]:
    e = lambda id, group, label, text, tip="", **holes: Entry(id, label, {"text": text}, group, tip, holes)  # noqa: E731
    return [
        e("always", "In every scene", "Always", "People face the way they move. The place, its light and who is in the background stay the same from one shot to the next.",
          "Said in every scene. Say what should happen: a model that makes a scene in a few steps reads no list of what should not. A movie's settings have it too."),
        e("still.one", "After a cut", "Somebody is still there", "{who} is still there, where they were.", "For somebody seen earlier in the scene whom the shot does not name.", who="who it is"),
        e("still.more", "After a cut", "Several are still there", "{who} are still there, where they were.", "For people seen earlier in the scene whom the shot does not name.", who="who they are"),
        e("frame.other", "After a cut", "No size chosen", "another view", "The frame of a shot after a cut that does not say its size."),
        e("voices.none", "Voices", "Nobody speaks", "Nobody speaks."),
        e("voices.lines", "Voices", "Only the lines", "Nobody says anything else."),
        e("voices.murmur", "Voices", "Talk without lines", "The talk is a low murmur, with no words to make out.", "For a scene where people talk and no shot says what."),
        e("voices.both", "Voices", "Lines, and talk without", "Apart from the lines written here, talk is a low murmur with no words to make out."),
        e("voice.before", "Voices", "A voice, before its line", "in {voice}", "Said once for each person, right where their first line is.", voice="how the voice sounds, from the cast"),
        e("sound", "Sound", "What is heard", "Sound: {sound}", sound="the sound of the shot"),
        e("sound.none", "Sound", "No sound written", "The natural sounds of the place and of what happens in it.", "For MiniMax H3, when no shot of the scene says what is heard."),
        e("sound.cuts", "Sound", "Across the cuts", "The sound of the place continues across the cuts.", "For LTX-2.5, in a scene with several shots."),
        e("music.on", "Sound", "With music", "Music that fits the mood of the scene."),
        e("music.off", "Sound", "Without music", "There is no background music."),
    ]


def _forms() -> list[Entry]:
    e = lambda id, group, label, text, tip="", **holes: Entry(id, label, {"text": text}, group, tip, holes)  # noqa: E731
    every = {"every": "what is said in every scene: the look, In every scene, Always"}
    shot = {"frame": "the size and the angle", "what": "what happens, with names replaced and lines marked", "move": "what the camera does"}
    next_ = {**shot, "cut": "how the shot begins", "place": "the place and who is around", "still": "who is still there"}
    sound = {"sound": "the text What is heard, under Wording"}
    h3, plain, prose = "MiniMax H3", "MiniMax H3, in plain sentences", "LTX-2.5, Wan and HunyuanVideo"
    voices = {"voices": "one of the texts under Voices"}
    return [
        e("h3.refs", h3, "A scene, from the cast's pictures", """subject_definitions:
{subjects}

summary:
[reference generation] {about}

retention_analysis:
{kept}

detailed_description:
{every}
{shots}

overall_soundscape:
{sounds} {voices}

non_diegetic_music:
{music}""", "MiniMax taught the model with prompts of this form, so its headings matter.", subjects="a line for each picture", about="what happens, in a sentence", kept="a line for each picture", **every,
          shots="a line for each shot", sounds="what is heard", **voices, music="the text With music, or N/A"),
        e("h3.words", h3, "A scene, from words", """integrated_multimodal_description: {every} {shots}

overall_soundscape:
{sounds} {voices}

non_diegetic_music:
{music}""", **every, shots="its shots", sounds="what is heard", **voices, music="the text With music, or N/A"),
        e("h3.still", h3, "A scene, from its first picture", """For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: {every} {shots}

overall_soundscape:
{sounds} {voices}

non_diegetic_music:
{music}""", **every, shots="its shots", sounds="what is heard", **voices, music="the text With music, or N/A"),
        e("h3.subject", h3, "Who is in a picture", "<Subject {n}> is the {what} in <Picture {n}>{look}.", n="the picture's number", what="woman, man, place...", look="how they look, from the cast, after a comma"),
        e("h3.person", h3, "What is kept of a person", "<Subject {n}> (appears in {shots}): fully_preserved - the face, hair, body and clothes. Only they are taken from the picture: what is behind them in it is not part of the video, and their pose is new.",
          "For whoever is cut out of their picture.", n="the picture's number", shots="the shots they are in"),
        e("h3.place", h3, "What is kept of a place", "<Subject {n}> (appears in {shots}): fully_preserved - the place, its objects and its light.", n="the picture's number", shots="the shots it is in"),
        e("h3.first", h3, "The first shot", "[Shot 1] {frame} {place} {move} {what}", **shot, place="the place and who is around"),
        e("h3.next", h3, "A shot after a cut", "[Shot {n}] At {time}, {cut} {frame} in the same place. {place} {still} {move} {what}", n="its number", time="when it begins, as 00:04.000", **next_),
        e("plain.scene", plain, "A scene", "{every} {place} {shots} {voices} {music}", **every, place="the place and who is around", shots="its shots", **voices, music="the text Without music, when there is none"),
        e("plain.first", plain, "The first shot", "{frame} {what} {move} {sound}", **shot, **sound),
        e("plain.next", plain, "A shot after a cut", "At {time} {cut} {frame} in the same place. {place} {still} {what} {move} {sound}", time="when it begins, as 4 seconds", **next_, **sound),
        e("prose.scene", prose, "A scene", "{every} {place} {shots} {voices} {across} {music}", **every, place="the place and who is around", shots="its shots", **voices, across="the text Across the cuts, for several shots with sound",
          music="With music or Without music, for a model with sound"),
        e("prose.first", prose, "The first shot", "{frame} {what} {move} {sound}", **shot, **sound),
        e("prose.next", prose, "A shot after a cut", "{cut} {frame} in the same place. {place} {still} {what} {move} {sound}", **next_, **sound),
    ]


def _gestures() -> list[Entry]:
    e = lambda id, label, find, says, unless: Entry(id, label, {"says": says, "find": find, "unless": unless})  # noqa: E731
    return [
        e("walk", "Walking", r"\b(?:walk(?:s|ed|ing)?|stroll(?:s|ed|ing)?|march(?:es|ed|ing)?|camin\w+)\b", "They walk forwards, face and body turned the way they go.",
          r"\b(?:forwards?|backwards?|(?:his|her|their) (?:face|back)|hacia atrás|de espaldas|de frente)\b"),
        e("meet", "Meeting halfway", r"\b(?:opposite|other|contrary) (?:directions?|ways?|sides?|ends?)\b|\b(?:towards?|to) each other\b|\bmeet(?:s|ing)? (?:in the middle|halfway)\b|\bdirección (?:contraria|opuesta)\b",
          "They come from the two ends of the place, facing each other, and stop when they meet in the middle.", r"\b(?:two ends|far end|facing each other|face to face)\b"),
        e("cheek", "A kiss on the cheek", r"\b(?:kiss(?:es|ed|ing)?|peck(?:s|ed|ing)?)\b[^.!?\"]{0,40}\bcheeks?\b|\bcheeks?\b[^.!?\"]{0,20}\bkiss(?:es)?\b|\bbes\w*\b[^.!?\"]{0,40}\bmejillas?\b",
          "It is an everyday greeting between friends: one light, quick touch of cheek to cheek, lips closed, and both step back at once, smiling.", r"\b(?:everyday greeting|cheek to cheek)\b"),
    ]


@functools.lru_cache(400)
def pattern(text: str) -> re.Pattern:
    return re.compile(text, re.I)


def _finds(values: Mapping[str, str]) -> str | None:
    for k in ("find", "unless"):
        try:
            pattern(values.get(k) or "x")
        except re.error as e:
            return f"The words to look for are not a valid expression: {e}."
    return None


def _camera() -> list[Entry]:
    names = {"size": "Sizes", "angle": "Angles", "move": "Moves", "into": "How a shot begins"}
    return [Entry(f"{k}.{t.id}", t.label, {"says": t.says, "h3": t.h3}, names[k], t.tip) for k, terms in camera.FIELDS.items() for t in terms]


_TEXT = (Field("text", "Text", "What is said. Empty: nothing is."),)
_TOLD = (Field("text", "Instructions", "What the language model is told. A word in braces is where ComfyShelf puts what the list below says."),)
_G = "Movies"
WRITER = Texts("movies.writer", "Instructions for the writer", _G, _TOLD, _writer, order=200, always=lambda: AUDIENCE, why="Part of the Movie Builder. It cannot be changed here.")
CHOICES = Texts("movies.choices", "What each choice says", _G, _TEXT, _choices, tip="Said to the language model for a choice made in the movie's settings.", order=210)
KINDS = Texts("movies.kinds", "Types of movie", _G, (
    Field("text", "Notes for the writer", "The craft of this type: how people talk, how it is filmed, lit and cut. The language model is told all of it, or only the type's name, as Guidance in the settings says."),
    Field("words", "In every scene", "Said to the video model in every scene, such as how the picture looks. Empty: nothing is.")), lambda: files.entries("kinds"), order=220, grows="type of movie")
STYLES = Texts("movies.styles", "Looks", _G, (Field("words", "In every scene", "Said to the video model in every scene, and to the language model that writes."),), lambda: files.entries("styles"), order=230, grows="look")
MODELS = Texts("movies.models", "About each video model", _G, _TEXT, _models, tip="What the language model is told of the video model, so it writes what that one can make.", order=240)
SAID = Texts("movies.said", "Wording", _G, _TEXT, _said, tip="Said to the video model beside your script.", order=250)
GESTURES = Texts("movies.gestures", "Explained when it happens", _G, (
    Field("says", "What is added", "Said right after a shot that has these words."),
    Field("find", "In a shot with", "A word, or a regular expression that finds several. Capitals do not matter. What people say in quotes is not looked through."),
    Field("unless", "Unless it says", "A word or a regular expression. A shot that has it is left as it is, because it says so itself.")), _gestures,
    tip="Some things are clear to a person and not to a video model. When a shot has these words, this is added to it.", order=260, grows="explanation", switches=True, check=_finds)
CAMERA = Texts("movies.camera", "Camera words", _G, (Field("says", "In a sentence", "How it is said to a video model."), Field("h3", "For MiniMax H3", "MiniMax H3's own name for it. Empty: as in a sentence.", lines=False)), _camera, order=270)
FORMS = Texts("movies.forms", "How a scene is told", _G, (Field("text", "Form", "The text the video model reads. A word in braces is where ComfyShelf puts what the list below says."),), _forms,
              tip="The order and the headings of what the video model reads.", order=280)
TEXTS = [WRITER, CHOICES, KINDS, STYLES, MODELS, SAID, GESTURES, CAMERA, FORMS]
READ = tuple(t.id for t in (SAID, GESTURES, CAMERA, FORMS, STYLES, KINDS))  # those the video model reads: changed for a movie, its scenes are to be made again


def over(movie: Mapping) -> dict:
    """What a movie has said otherwise, for itself only."""
    return (movie.get("brief") or {}).get("texts") or {}


def of(t: Texts, movie: Mapping) -> dict[str, Entry]:
    return texts.of(t, over(movie))


def say(movie: Mapping, t: Texts, id: str, field: str = "text", /, **holes) -> str:
    """One of them, as this movie has it, with its holes filled."""
    e = of(t, movie).get(id)
    return texts.fill(e.values.get(field) or "", holes) if e else ""

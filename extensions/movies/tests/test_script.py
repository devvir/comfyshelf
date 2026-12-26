"""The script of a movie and what the model gets of it (server/script.py), and the language model's answer read
(server/director.py). Plain functions: no app, no database."""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent / "server"


def _load(name):
    pkg = "movies_plain"
    if pkg not in sys.modules:
        sys.modules[pkg] = importlib.util.module_from_spec(importlib.util.spec_from_loader(pkg, None, is_package=True))
        sys.modules[pkg].__path__ = [str(HERE)]
    return importlib.import_module(f"{pkg}.{name}")


script, director = _load("script"), _load("director")

PAULA = {"name": "Paula", "also": ["the waitress"], "what": "woman", "picture": 31, "look": "", "voice": "low, hoarse"}
GEORGE = {"name": "George", "also": [], "what": "man", "picture": 7, "look": "", "voice": ""}
JOHN = {"name": "John", "also": [], "what": "man", "picture": None, "look": "a tall man in a grey suit", "voice": ""}
CAFE = {"name": "the cafe", "also": [], "what": "place", "picture": 40, "look": "", "voice": ""}
CAST = [GEORGE, PAULA, JOHN, CAFE]


def shot(text, seconds=None, fixed=False):
    return {"text": text, "seconds": seconds, "fixed": fixed}


def movie(**over):
    return {"cast": CAST, "look": "", "music": True, **over}


def test_names_become_what_the_model_reads_and_only_who_is_there_goes_with_it():
    text, pictures = script.told(movie(), {"place": "The cafe, at dusk", "shots": [
        shot("Paula looks at George and George pretends not to notice.", 4, True), shot("The camera shows John entering.", 3, True)]})
    assert pictures == [(7, None), (31, None), (40, None)]  # the cast's order, numbered anew for the scene
    assert text == ("The place in picture 3, at dusk. The woman in picture 2 looks at the man in picture 1 and the man in picture 1 pretends not to notice. "
                    "At 4 seconds the camera cuts to another shot. The camera shows a tall man in a grey suit entering.")
    text, pictures = script.told(movie(), {"place": "", "shots": [shot("Close-up. Paula smiles.", 5, True)]})
    assert pictures == [(31, None)] and text == "Close-up. The woman in picture 1 smiles."


def test_a_name_is_a_whole_word_as_written_and_what_is_said_stays_as_said():
    rose = {"name": "Rose", "also": [], "what": "woman", "picture": 1}
    m = {"cast": [rose, {"name": "Rose's mother", "also": [], "what": "woman", "picture": 2}], "look": "", "music": True}
    text, pictures = script.told(m, {"place": "", "shots": [shot('Rose holds a rose. "Rose, wait!" says Rose\'s mother.', 5, True)]})
    assert text == 'The woman in picture 1 holds a rose. "Rose, wait!" says the woman in picture 2.' and pictures == [(1, None), (2, None)]
    assert script.who(CAST, 'George waits. "Paula is late."', "The waitress arrives.") == [0, 1]  # another name of hers, at the start of a sentence
    assert script.who(CAST, 'George says: "Where is Paula?"') == [0]  # talked about, not there


def test_two_people_of_one_picture_are_two_pictures_each_its_own_part():
    both = {"cast": [{"name": "Ana", "what": "woman", "picture": 5, "box": [0, 0, 0.5, 1]}, {"name": "Leo", "what": "man", "picture": 5, "box": [0.5, 0, 0.5, 1]},
                     {"name": "the crowd", "what": "group", "picture": 5}], "look": "", "music": True}
    text, pictures = script.told(both, {"place": "", "shots": [shot("Ana looks at Leo.", 5, True)]})
    assert text == "The woman in picture 1 looks at the man in picture 2." and pictures == [(5, (0, 0, 0.5, 1)), (5, (0.5, 0, 0.5, 1))]
    assert script.told(both, {"place": "", "shots": [shot("Leo leaves the crowd.", 5, True)]})[1] == [(5, (0.5, 0, 0.5, 1)), (5, None)]


def test_a_voice_is_said_of_whoever_speaks():
    text = script.told(movie(music=False), {"place": "", "shots": [shot('Paula says: "You came."', 3, True), shot('"I did," says George.', 3, True)]})[0]
    assert text.endswith("The woman in picture 2 speaks with a low, hoarse voice. No background music.")
    assert "speaks with" not in script.told(movie(), {"place": "", "shots": [shot('George says: "Paula!"', 5, True)]})[0]


@pytest.mark.parametrize("text, seconds", [("He waits for 3 seconds.", 3), ("Espera cinco segundos.", 5), ("He stares at Paula for a few seconds.", 3.5), ("Close-up of George.", 2.5),
                                           ('Paula says: "' + "one two three four five six " * 2 + '"', 6)])
def test_a_shots_length_from_its_words(text, seconds):
    assert script.estimate(text) == seconds


def test_a_scene_is_stretched_or_shortened_to_what_the_model_makes_what_was_typed_stays():
    assert script.timed([shot("a", 2), shot("b", 1)]) == [3.5, 1.5]
    assert script.timed([shot("a", 6, True), shot("b", 8), shot("c", 4)]) == [6, 6, 3]
    assert sum(script.timed([shot("x", 3.5) for _ in range(6)])) == 15
    assert script.timed([shot("a", 4, True), shot("b", 3.5)]) == [4, 3.5]  # fits: as it is
    assert script.timed([shot("a", 10, True), shot("b", 9, True)]) == [10, 9]
    assert script.length({"shots": [shot("a", 2, True)]}) == 5


def test_what_is_wrong_is_said():
    say = lambda shots, most=9, **m: script.problem(movie(**m), {"place": "", "shots": shots}, 2, most)  # noqa: E731
    assert say([shot(" ")]) == "Scene 2 is empty."
    assert say([shot("Paula runs.", 9, True), shot("Paula stops.", 9, True)]) == "Scene 2 lasts 18 seconds. A scene of this movie can last 15."
    assert say([shot("John runs.")]) == "Scene 2 names nobody with a picture. Name somebody or some place of the cast that has one."
    assert say([shot("Paula and George.")], most=1) == "Scene 2 has 2 people and places with a picture. A scene can have 1."
    assert say([shot("Paula and George.")]) is None


def test_the_directors_answer_is_read_however_it_is_decorated():
    people, scenes = director.read("""Here is the script:

**PERSON:** John, Man, a tall man in a grey suit
SCENE: The cafe, at dusk
SHOT 4s: Wide shot. Paula looks at George.
SHOT 3s: Close-up of George. George pretends not to notice.
Sound: cups.

**SCENE 2: A wet street, night**
1. SHOT 1 (2.5 seconds): Medium shot. Paula walks.
- Shot 2, 3s - Paula stops.
SHOT: Close-up. Paula says: "Wait."
""")
    assert people == [{"name": "John", "what": "man", "look": "a tall man in a grey suit"}]
    assert [s["place"] for s in scenes] == ["The cafe, at dusk", "A wet street, night"]
    assert scenes[0]["shots"][1] == {"text": "Close-up of George. George pretends not to notice. Sound: cups.", "seconds": 3, "fixed": False}
    assert [(x["seconds"], x["text"]) for x in scenes[1]["shots"]] == [(2.5, "Medium shot. Paula walks."), (3, "Paula stops."), (2.5, 'Close-up. Paula says: "Wait."')]
    assert director.added(CAST, [*people, {"name": "Ana", "what": "girl", "look": ""}]) == [{"name": "Ana", "also": [], "what": "girl", "look": "", "voice": "", "picture": None}]
    assert director.read("I cannot do that.") == ([], [])


def test_a_scene_far_too_long_is_divided_between_its_shots():
    _, scenes = director.read("SCENE: A road\n" + "\n".join(f"SHOT 5s: Paula walks, part {k}." for k in range(7)))
    assert [len(s["shots"]) for s in scenes] == [3, 3, 1] and {s["place"] for s in scenes} == {"A road"}


def test_the_director_is_told_the_cast_and_the_language():
    told = director.instructions({"cast": CAST, "language": "story"})
    assert "- Paula (also called the waitress): woman" in told and "- John: man, a tall man in a grey suit" in told and "language of the story" in told and "5 to 15 seconds" in told
    assert "{" not in told and "{" not in director.instructions({"cast": []}, again=True)
    asked = director.one_scene({"place": "The cafe", "shots": [shot("Paula waits.", 5)]}, "make it tense")
    assert asked == "SCENE: The cafe\nSHOT 5s: Paula waits.\n\nWhat is asked: make it tense"

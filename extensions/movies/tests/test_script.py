"""The script of a movie and what the model gets of it (server/script.py), and the language model's answer read
(server/director.py). Plain functions: no app, no database."""
import importlib.util
import sys
from pathlib import Path

import pytest

import app.context  # noqa: F401 - the app first: it reads the extensions as it starts

HERE = Path(__file__).resolve().parent.parent / "server"


def _load(name):
    pkg = "movies_plain"
    if pkg not in sys.modules:
        sys.modules[pkg] = importlib.util.module_from_spec(importlib.util.spec_from_loader(pkg, None, is_package=True))
        sys.modules[pkg].__path__ = [str(HERE)]
    return importlib.import_module(f"{pkg}.{name}")


script, director, camera, words, makers, sense = (_load(x) for x in ("script", "director", "camera", "words", "makers", "sense"))
ALWAYS = words._said()[0].values["text"]


@pytest.fixture(autouse=True)
def nothing_changed(monkeypatch):
    """The texts as ComfyShelf has them: no space changed one."""
    from app import texts
    monkeypatch.setattr(texts, "_changed", lambda _space: {})
    texts._whole.clear()
    yield
    texts._whole.clear()



PAULA = {"name": "Paula", "also": ["the waitress"], "what": "woman", "picture": 31, "look": "", "voice": "low, hoarse"}
GEORGE = {"name": "George", "also": [], "what": "man", "picture": 7, "look": "", "voice": ""}
JOHN = {"name": "John", "also": [], "what": "man", "picture": None, "look": "a tall man in a grey suit", "voice": ""}
CAFE = {"name": "the cafe", "also": [], "what": "place", "picture": 40, "look": "", "voice": ""}
CAST = [GEORGE, PAULA, JOHN, CAFE]


def shot(text, seconds=None, fixed=False):
    return {"text": text, "seconds": seconds, "fixed": fixed}


def movie(**over):
    return {"cast": CAST, "look": "", "music": True, "brief": {"rules": ""}, **over}  # (rules: what is said in every scene is its own test's)


def test_names_become_what_the_model_reads_and_only_who_is_there_goes_with_it():
    text, pictures = script.told(movie(), {"place": "The cafe, at dusk", "shots": [
        shot("Paula looks at George and George pretends not to notice.", 4, True), shot("The camera shows John entering.", 3, True)]})
    assert pictures == [(7, None), (31, None), (40, None)]  # the cast's order, numbered anew for the scene
    assert text == ("The place in picture 3, at dusk. The woman in picture 2 looks at the man in picture 1 and the man in picture 1 pretends not to notice. "
                    "At 4 seconds the camera cuts to another view in the same place. The place in picture 3, at dusk. The man in picture 1 and the woman in picture 2 are still there, where they were. "
                    "The camera shows a tall man in a grey suit entering. Nobody speaks.")
    text, pictures = script.told(movie(), {"place": "", "shots": [shot("Close-up. Paula smiles.", 5, True)]})
    assert pictures == [(31, None)] and text == "Close-up. The woman in picture 1 smiles. Nobody speaks."


def test_a_name_is_a_whole_word_as_written_and_what_is_said_stays_as_said():
    rose = {"name": "Rose", "also": [], "what": "woman", "picture": 1}
    m = {"cast": [rose, {"name": "Rose's mother", "also": [], "what": "woman", "picture": 2}], "look": "", "music": True, "brief": {"rules": ""}}
    text, pictures = script.told(m, {"place": "", "shots": [shot('Rose holds a rose. "Rose, wait!" says Rose\'s mother.', 5, True)]})
    assert text == 'The woman in picture 1 holds a rose. "Rose, wait!" says the woman in picture 2. Nobody says anything else.' and pictures == [(1, None), (2, None)]
    assert script.who(CAST, 'George waits. "Paula is late."', "The waitress arrives.") == [0, 1]  # another name of hers, at the start of a sentence
    assert script.who(CAST, 'George says: "Where is Paula?"') == [0]  # talked about, not there


def test_two_people_of_one_picture_are_two_pictures_each_its_own_part():
    both = {"cast": [{"name": "Ana", "what": "woman", "picture": 5, "box": [0, 0, 0.5, 1]}, {"name": "Leo", "what": "man", "picture": 5, "box": [0.5, 0, 0.5, 1]},
                     {"name": "the crowd", "what": "group", "picture": 5}], "look": "", "music": True, "brief": {"rules": ""}}
    text, pictures = script.told(both, {"place": "", "shots": [shot("Ana looks at Leo.", 5, True)]})
    assert text == "The woman in picture 1 looks at the man in picture 2. Nobody speaks." and pictures == [(5, (0, 0, 0.5, 1)), (5, (0.5, 0, 0.5, 1))]
    assert script.told(both, {"place": "", "shots": [shot("Leo leaves the crowd.", 5, True)]})[1] == [(5, (0.5, 0, 0.5, 1)), (5, None)]


def test_a_voice_is_said_where_the_line_is_and_nowhere_else():
    text = script.told(movie(music=False), {"place": "", "shots": [shot('Paula says: "You came."', 3, True), shot('"I did," says George.', 3, True)]})[0]
    assert 'The woman in picture 2 says, in a low, hoarse voice: "You came."' in text and text.count("voice") == 1 and text.endswith("Nobody says anything else. There is no background music.")
    for t in ('George says: "Paula!"', "Paula speaks to George.", 'Paula reads a sign: "OPEN".', "Paula looks up."):
        for official in (True, False):
            for m, how in ((H3, "refs"), (H3, "words"), (LTX, "words")):
                assert "voice" not in m.say(script.Reading(movie(official=official), {"place": "", "shots": [shot(t)]}, refs=how == "refs"), how), (t, how)
    says = lambda m, *t, how="refs": m.say(script.Reading(movie(official=True), {"place": "", "shots": [shot(x) for x in t]}, refs=how == "refs"), how)  # noqa: E731
    assert '</d> says <Subject 1>, in a low, hoarse voice.' in says(H3, '"I know," says Paula.')
    text = says(H3, 'Paula\'s eyes widen. She says: "You came."', 'Paula says: "At last."')
    assert "<Subject 1> (S1)'s eyes widen. She says, in a low, hoarse voice: <d>[English] You came.</d>" in text and text.count("hoarse") == 1
    assert 'says, in a low, hoarse voice: "Go."' in says(LTX, 'Paula says: "Go."', how="words") and "voice" not in says(WAN, 'Paula says: "Go."', how="words")


def test_talk_without_words_is_a_murmur_and_silence_is_said():
    of = lambda *t: sense.heard({}, [shot(x) for x in t])  # noqa: E731
    assert of("Paula smiles.") == of('A sign reads "OPEN".') == "Nobody speaks." and of('Paula says: "Go."') == "Nobody says anything else."
    assert "low murmur" in of("Paula and George start discussing the exam.") and "Apart from the lines" in of("They chat.", 'Paula says: "Go."') and "murmur" in of("Ana y Luis hablan.")
    for m in (H3, LTX):
        assert "Nobody speaks." in m.say(script.Reading(movie(official=True), {"place": "", "shots": [shot("Paula smiles.")]}, refs=m is H3), "refs" if m is H3 else "words")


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


def test_what_is_said_is_given_the_time_it_takes():
    assert script.spoken('Paula says: "' + "word " * 24 + '"') == 10.5 and script.spoken("Paula waits.") == 0


H3, LTX, WAN = (makers.makers()[k] for k in ("h3", "ltx25", "wan22"))
SCENE = {"place": "The cafe, at dusk", "about": "Paula meets George. \"Hi.\"", "shots": [
    {**shot("Paula looks at George. Paula says softly: \"You came... at last!\"", 4, True), "size": "medium", "angle": "low", "move": "push_in", "sound": "cups"},
    {**shot("George smiles. \"¿Y vos?\" says George. A sign reads \"OPEN\".", 3.5, True), "size": "close", "into": "dissolve", "sound": "rain"}]}


def _said(maker, how, **over):
    over["brief"] = {"rules": "", **over.get("brief", {})}
    return maker.say(script.Reading(movie(official=True, music=False, **over), SCENE, refs=how == "refs"), how)


def test_h3_is_told_a_scene_in_its_own_format():
    text = _said(H3, "refs", look="35mm film", brief={"kind": "webcam"})
    subjects, rest = text.split("\n\nsummary:\n")
    assert subjects == "subject_definitions:\n<Subject 1> is the man in <Picture 1>.\n<Subject 2> is the woman in <Picture 2>.\n<Subject 3> is the place in <Picture 3>."
    assert rest.startswith("[reference generation] <Subject 2> meets <Subject 1>.")
    assert "<Subject 2> (appears in [Shot 1]): fully_preserved - the face, hair, body and clothes. Only they are taken from the picture: what is behind them in it is not part of the video, and their pose is new." in text and "<Subject 1> (appears in [Shot 1], [Shot 2])" in text
    assert "<Subject 3> (appears in [Shot 1], [Shot 2]): fully_preserved - the place, its objects and its light." in text
    shots = text.split("detailed_description:\n")[1].split("\n\n")[0].split("\n")
    assert shots[0] == words.of(words.KINDS, {})["webcam"].values["words"] + " 35mm film."
    assert shots[1] == ("[Shot 1] A medium shot from a low angle. <Subject 3>, at dusk. The camera makes a Push In at slow speed. "
                        "<Subject 2> looks at <Subject 1>. <Subject 2> (S1) says softly, in a low, hoarse voice: <d>[English] You came, at last!</d>")
    assert shots[2] == '[Shot 2] At 00:04.000, the shot dissolves to a close-up in the same place. <Subject 3>, at dusk. <Subject 1> (S2) smiles. <d>[Spanish] ¿Y vos?</d> says <Subject 1>. A sign reads "OPEN".'
    assert text.endswith("overall_soundscape:\nCups; rain. Nobody says anything else.\n\nnon_diegetic_music:\nN/A")


def test_h3_without_pictures_is_told_how_they_look_and_from_a_picture_that_it_is_the_first():
    text = _said(H3, "words")
    assert text.startswith("integrated_multimodal_description: [Shot 1] A medium shot from a low angle.") and "Subject" not in text and "Picture" not in text
    assert _said(H3, "still").startswith("For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\nintegrated_multimodal_description: [Shot 1]")


HALL = {"place": "A school hallway, at the break", "around": "About twenty students and teachers walk past in both directions. George waits by a door.", "shots": [
    {**shot("Paula walks down the hallway towards the camera."), "size": "wide"}, {**shot("Paula and George greet with a kiss on the cheek."), "size": "medium"}]}


def _hall(maker, how="refs", **over):
    return maker.say(script.Reading(movie(official=True, **over), HALL, refs=how == "refs"), how)


def test_every_shot_says_where_it_is_and_who_else_is_there():
    around = "About twenty students and teachers walk past in both directions."
    for m, how in ((H3, "refs"), (H3, "words"), (LTX, "words")):
        text = _hall(m, how)
        assert text.count("A school hallway, at the break.") == 2 and text.count(around) == 2, text
    assert "<Subject 1> (appears in [Shot 1], [Shot 2])" in _hall(H3)  # waiting there, he is in both


def test_who_was_there_before_a_cut_is_there_after_it_unless_they_left():
    says = lambda *shots: maker_says([{**shot(t), "size": size} for t, size in shots])  # noqa: E731
    maker_says = lambda shots: H3.say(script.Reading(movie(official=True), {"place": "A hall", "shots": shots}), "refs")  # noqa: E731
    text = says(("Paula looks at George.", "wide"), ("George smiles.", "medium"), ("Paula laughs.", "close"))
    assert "[Shot 2] " in text and text.count("still there") == 1 and "<Subject 2> is still there, where they were. <Subject 1> smiles." in text
    assert "<Subject 2> (appears in [Shot 1], [Shot 2], [Shot 3])" in text
    assert "still there" not in says(("Paula looks at George. George walks away.", "wide"), ("Paula sighs.", "medium"))
    assert "The man and the woman" not in LTX.say(script.Reading(movie(official=True), {"place": "", "shots": [shot("Rain.")]}, refs=False), "words")
    assert "are still there" in LTX.say(script.Reading(movie(official=True), {"place": "", "shots": [shot("Paula hugs George."), shot("John laughs.")]}, refs=False), "words")


def test_what_goes_without_saying_is_said_where_it_happens():
    text = _hall(H3)
    assert text.count("They walk forwards") == 1 and text.count("everyday greeting between friends") == 1 and ALWAYS in _hall(H3, brief={})
    assert "Nobody runs." in _hall(H3, brief={"rules": "Nobody runs."}) and ALWAYS not in _hall(H3, brief={"rules": ""})
    says = lambda t: sense.gestures({}, t)  # noqa: E731
    assert says("Paula walks away, her back to us.") == says("Paula walks backwards.") == says('Paula says: "I walk a lot."') == says("Rain on the glass.") == ""
    assert "greeting" in says("Ana le da un beso en la mejilla a Luis.") and "greeting" in says("She kisses him lightly on the cheek.") and says("They kiss.") == ""
    assert "facing each other" in says("Paula and George walk in opposite directions.") and "facing each other" in says("They walk towards each other.")
    assert sense.rules({}) == ALWAYS and sense.rules({"brief": {"rules": ""}}) == ""


def test_people_are_cut_out_of_their_pictures_and_places_are_not():
    cut = lambda what, **o: script.alone({"what": what, **o})  # noqa: E731
    assert [cut(w) for w in ("woman", "teacher", "dog", "", "place", "school hallway", "living room", "cafe")] == [True] * 4 + [False] * 4
    assert cut("place", cut="yes") and not cut("woman", cut="no")
    r = script.Reading(movie(official=True), SCENE)
    assert [r.cast[i]["name"] for k in r.alone() for i, n in r.number.items() if n == k + 1] == ["George", "Paula"]


def test_a_movie_may_be_told_in_plain_sentences():
    r = script.Reading(movie(), SCENE)
    assert H3.say(r, "refs") == script.told(movie(), SCENE)[0]


def test_ltx_reads_a_paragraph_and_wan_what_can_be_seen():
    text = _said(LTX, "words")
    assert "A hard cut" not in text and "The image dissolves into a close-up in the same place. The place, at dusk." in text and '"You came... at last!"' in text and "Sound: Cups." in text and "Nobody says anything else." in text and text.endswith("There is no background music.")
    seen = _said(WAN, "words")
    assert seen.endswith('The woman talks. The camera slowly pushes in. A close-up. The man smiles. The man talks. A sign reads "OPEN".') and "Sound" not in seen


def test_every_model_says_whatever_a_scene_has():
    plain = {"place": "", "shots": [shot("John runs.")]}
    for m in makers.makers().values():
        for how in ("refs", "words", "still"):
            for s in (SCENE, plain):
                assert m.say(script.Reading(movie(official=True), s, refs=how == "refs"), how).strip(), (m.id, how)
        assert m.guide and m.tip and m.least <= m.best <= m.most


def test_the_length_a_template_is_given_is_one_it_takes():
    assert LTX.seconds(4.5) == {"Seconds": 5} and H3.seconds(4.5) == {"Seconds": 4.5}
    assert WAN.seconds(5) == {"length": 81} and WAN.seconds(2.5) == {"length": 41}


@pytest.mark.parametrize(("text", "language"), [("¿Y vos, qué hacés acá?", "Spanish"), ("Where are you going?", "English"), ("Je ne sais pas.", "French"), ("Ich weiß es nicht.", "German"),
                                                ("Não sei o que você quer.", "Portuguese"), ("こんにちは", "Japanese"), ("Ouch!", "English")])
def test_the_language_of_a_line(text, language):
    assert sys.modules["movies_plain.makers.h3"].language(text) == language


def test_a_line_too_short_to_tell_is_in_the_movies_language():
    assert sys.modules["movies_plain.makers.h3"].language("Ouch!", "Spanish") == "Spanish"


def test_the_types_and_looks_are_whole():
    kinds, styles = words.of(words.KINDS, {}), words.of(words.STYLES, {})
    assert len(kinds) > 25 and all(g.label and g.group and len(g.values["text"]) > 100 for g in kinds.values())
    assert all(g.label and g.group and g.values["words"] for g in styles.values())
    assert script.kind_says({"brief": {"kind": "horror", "style": "custom", "style_text": "Oil painting."}}) == "Oil painting."


def test_camera_words_are_read_wherever_they_are():
    assert camera.lead("Wide shot, slow push in. Paula enters.") == ({"size": "wide", "move": "push_in"}, "Paula enters.")
    assert camera.lead("Close-up of Paula. She smiles.") == ({}, "Close-up of Paula. She smiles.")
    assert director.shot("close-up, low angle, push in | Paula looks up. | rain", 3) == {
        "size": "close", "angle": "low", "move": "push_in", "into": "cut", "sound": "rain", "text": "Paula looks up.", "seconds": 3, "fixed": False}
    assert director.shot("through a keyhole | Paula sleeps. | none", 3)["size"] == "through a keyhole" and director.shot("Paula sleeps.", None)["size"] == ""
    for terms in camera.FIELDS.values():  # each is read back as itself: a script is written and read in the same words
        for t in terms[1:] if terms[0].id == "cut" else terms:
            assert t.id in camera.read(t.label)[0].values(), t.label


def test_the_directors_answer_is_read_however_it_is_decorated():
    said = director.read("""<think>Let me see. SCENE 9: no</think>Here is the script:

**TITLE:** "The cafe"
**PERSON:** John, Man, a tall man in a grey suit
PERSON: Ana | a girl | red coat | high and quick
SCENE 12s: The cafe, at dusk | Paula sees George.
SHOT 4s | wide shot | Paula looks at George.
SHOT 3s: Close-up of George. George pretends not to notice.
Sound: cups.

**SCENE 2: A wet street, night**
1. SHOT 1 (2.5 seconds): Medium shot. Paula walks.
- Shot 2, 3s - Paula stops.
SHOT: Close-up. Paula says: "Wait."
""")
    assert said["title"] == "The cafe" and said["people"] == [{"name": "John", "what": "man", "look": "a tall man in a grey suit", "voice": ""}, {"name": "Ana", "what": "girl", "look": "red coat", "voice": "high and quick"}]
    first, second = said["scenes"]
    assert (first["place"], first["about"], first["seconds"], first["at"]) == ("The cafe, at dusk", "Paula sees George.", 12, None) and (second["place"], second["at"]) == ("A wet street, night", 2)
    assert (first["shots"][1]["text"], first["shots"][1]["sound"], first["shots"][1]["seconds"]) == ("Close-up of George. George pretends not to notice.", "cups", 3)
    assert [(x["seconds"], x["size"], x["text"]) for x in second["shots"]] == [(2.5, "medium", "Paula walks."), (3, "", "Paula stops."), (2.0, "close", 'Paula says: "Wait."')]
    assert director.added(CAST, [*said["people"][:1], {"name": "Bo", "what": "dog", "look": ""}]) == [{"name": "Bo", "also": [], "what": "dog", "look": "", "voice": "", "picture": None}]
    assert director.read("I cannot do that.")["scenes"] == []


def test_who_else_is_there_is_read_from_a_plan_and_from_a_scenes_shots():
    plan = director.read("SCENE 8s: A hallway | Paula walks in. | Students walk past.\nSCENE 5s: A yard | Rain.")["scenes"]
    assert [(s["about"], s["around"]) for s in plan] == [("Paula walks in.", "Students walk past."), ("Rain.", "")]
    [one] = director.read("**AROUND:** a dozen students talk by the lockers\nSHOT 3s | wide shot | Paula walks in.")["scenes"]
    assert one["around"] == "a dozen students talk by the lockers" and len(one["shots"]) == 1
    assert director.shots_text(one).startswith("AROUND: a dozen students talk by the lockers\nSHOT 3s")


def test_changes_say_which_scene_they_are():
    said = director.read("SCENE 2 12s: The cafe | Paula shouts.\nSHOT 3s | close-up | Paula shouts.\nNEW SCENE AFTER 2 5s: The street | They run.\nSHOT 5s | wide shot | They run.\nREMOVE SCENE 3")
    assert [(s["at"], s["after"], s["new"], s["seconds"]) for s in said["scenes"]] == [(2, None, False, 12), (None, 2, True, 5)] and said["removed"] == [3]


def test_a_scene_far_too_long_is_divided_between_its_shots():
    s = director.read("SCENE: A road\n" + "\n".join(f"SHOT 5s: Paula walks, part {k}." for k in range(7)))["scenes"][0]
    assert [len(x["shots"]) for x in director.fitting(s, 15)] == [3, 3, 1] and {x["place"] for x in director.fitting(s, 15)} == {"A road"}
    assert [len(x["shots"]) for x in director.fitting(s, 60, 1)] == [1] * 7  # a model that makes one shot at a time


def test_a_review_is_a_list():
    assert director.findings("SCENE 2 | Nobody reacts. | Show Paula's face.\n- SCENE 9 | Odd. | Fix.\nGOOD", 3) == [
        {"scene": 2, "wrong": "Nobody reacts.", "fix": "Show Paula's face."}, {"scene": None, "wrong": "Odd.", "fix": "Fix."}]
    assert director.findings("GOOD", 3) == []


def test_a_small_language_model_is_told_the_craft_and_a_large_one_only_the_type():
    m = {"cast": CAST, "language": "story", "brief": {"kind": "horror", "tone": "sad more than scary", "seconds": 60, "pace": "calm", "freedom": "free", "speech": "Spanish"}}
    small, large = director.plan(m, H3, 4), director.plan(m, H3, 32)
    assert "floorboard" in small and "floorboard" not in large and "Type of movie: Horror" in large
    for told in (small, large):
        assert "sad more than scary" in told and "about 60 seconds: about 5 scenes" in told and "- John: man, a tall man in a grey suit" in told and "is in Spanish" in told and "{" not in told
    assert "floorboard" in director.plan({**m, "brief": {"kind": "horror", "help": "full"}}, H3, 32)
    assert "Type of movie: like Friends" in director.plan({**m, "brief": {"kind": "custom", "kind_text": "like Friends"}}, H3)
    assert "exactly ONE shot" in director.scene(m, WAN) and "{" not in director.scene(m, WAN) + director.change(m, H3) + director.review(m, H3) + director.idea(m, H3)


def test_a_scene_is_asked_for_with_the_others_around_it():
    told = [{"place": "The cafe", "about": "Paula waits.", "seconds": 8, "shots": []}, {"place": "The street", "about": "", "seconds": None, "shots": [{**shot("Paula runs.", 5), "size": "wide"}]}]
    asked = director.scene_asked({"story": "S"}, told, 0)
    assert "1. The cafe | Paula waits.   <- this one\n2. The street | Paula runs." in asked and "It lasts about 8 seconds." in asked and "The story" not in asked
    assert director.scene_asked({"story": "S"}, told, 1, "make it tense").endswith("SHOT 5s | Wide shot | Paula runs.\n\nWrite it again with this change, and leave the rest as it is: make it tense")


def test_a_place_that_only_points_at_the_scene_before_is_that_scenes_place():
    """A scene is made alone, so "Same place and time" would tell the video model nothing and find no picture of the place."""
    from extensions.movies.server import script as s
    assert s.places(["The cafe, at dusk", "Same place and time", "same place.", "El mismo lugar, a la misma hora", "As before"]) == ["The cafe, at dusk"] * 5
    told = ["The cafe, at dusk", "The same cafe, an hour later", "Same place, at night", "A street", "", "Same place"]
    assert s.places(told) == told  # what adds something is left as written; with no place before it, as written too
    assert s.places(["Same place"]) == ["Same place"] and s.places([]) == []


def test_the_cast_places_and_things_are_told_apart():
    """A hallway is not somebody of the cast. What a member is, is said with it (its list in the movie's page). A movie
    written before they were told apart says it by the word for what it is, as it always did."""
    assert script.kind_of({"kind": "place", "what": "woman"}) == "place"       # said: that counts
    assert script.kind_of({"what": "hallway"}) == "place" and script.kind_of({"what": "car"}) == "thing"
    assert script.kind_of({"what": "woman"}) == "person" and script.kind_of({"what": ""}) == "person" and script.kind_of({"kind": "", "what": "dog"}) == "person"
    # a place keeps its whole picture, whatever it is called; the cast and things are cut out of theirs
    assert not script.alone({"kind": "place", "what": "the old one"}) and script.alone({"kind": "thing", "what": "red"}) and script.alone({"kind": "person", "what": "room service"})
    assert script.alone({"kind": "place", "cut": "yes"}) and not script.alone({"kind": "person", "cut": "no"})  # said by hand

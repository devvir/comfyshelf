"""MiniMax H3: the people of a movie from their pictures, several shots in one go, and their voices. It is told a scene
in its own format (MiniMax's prompt writing guides): who each picture is, each shot with the time it begins, what is
said with who says it, then the sounds and the music."""
from __future__ import annotations

import re

from .. import camera, script, sense, words
from . import Maker, way

# a language, by the little words it cannot do without: a line is said in the one most of its words are of
_WORDS = {
    "Spanish": "de la que el en y a los se del las un por con no una su para es al lo como más pero sus le ya o qué está si yo tú te me mi hola cómo gracias vos usted muy aquí eso esto señor señora buenas buenos días",
    "Portuguese": "de a o que e do da em um para é com não uma os no se na por mais as dos como mas foi ao ele das tem à seu sua ou ser quando muito há nos já está eu também você obrigado olá isso",
    "French": "de la le et les des en un du une que est pour qui dans a par plus pas au sur ne se ce il sont je tu vous nous mais bonjour merci oui c'est ça où",
    "German": "der die und in den von zu das mit sich des auf für ist im dem nicht ein eine als auch es an werden aus er hat dass sie nach ich du wir danke ja nein was wie",
    "Italian": "di e il la che a per un in è non sono con si da come io ma del le nel una anche più ciao grazie questo cosa perché sì",
    "English": "the be to of and a in that have i it for not on with he as you do at this but his by from they we say her she or an will my one all would there their what so up out if about who get which go me when hello yes no is are was i'm don't you're",
}
_SETS = {k: set(v.split()) for k, v in _WORDS.items()}
_SCRIPTS = (("Japanese", r"[\u3040-\u30ff]"), ("Korean", r"[\uac00-\ud7af]"), ("Chinese", r"[\u4e00-\u9fff]"), ("Russian", r"[\u0400-\u04ff]"), ("Arabic", r"[\u0600-\u06ff]"),
            ("Hindi", r"[\u0900-\u097f]"), ("Greek", r"[\u0370-\u03ff]"))


def language(text: str, usual: str = "") -> str:
    """The language a line is in. usual: what the movie speaks, for a line too short to say."""
    for name, letters in _SCRIPTS:
        if re.search(letters, text):
            return name
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text.lower())
    score = {k: sum(w in v for w in words) for k, v in _SETS.items()}
    best = max(score, key=lambda k: (score[k], k == usual, k == "English"))
    if re.search(r"[¿¡ñ]", text):
        best = "Spanish"
    return best if score[best] or not usual else usual


def _line(text: str, usual: str) -> str:
    said = re.sub(r"\s*(?:\.{2,}|…)\s*(?=[^\W\dA-Z_])", ", ", text.strip("\"“”«» "))  # (it takes no "...": a breath in the middle, an end elsewhere)
    said = re.sub(r"\s*(?:\.{2,}|…)\s*", ". ", said).strip()
    said = re.sub(r"([.!?])(?:\s*[.!?])+", r"\1", said).strip(" .,") + (said[-1] if said and said[-1] in "!?" and not said.endswith(".") else ".")
    said = re.sub(r"([!?])\1+", r"\1", said)
    return f"<d>[{language(said, usual)}] {said}</d>"


def _spoken(r: script.Reading, text: str, ids: dict[int, int], heard: set[int], usual: str, stands) -> str:
    """A shot's text with who is who, and each line said in its tags, its speaker numbered: "<Subject 1> (S1) says:"."""
    pieces, said = script._QUOTED.split(text), sense.lines(text)
    out, last, late = [], None, None
    for k, p in enumerate(pieces):
        if k % 2:
            if k // 2 not in said:  # words on a sign, not said
                out.append(f'"{p.strip("\"“”«» ")}"')
                continue
            who = last
            if who is None and r.find and (m := next(iter(r.find.finditer(pieces[k + 1])), None)) if k + 1 < len(pieces) else False:
                who = r.whose[m[1]]  # "Go," says Paula.
            if who is not None and last is not None:
                n = ids.setdefault(who, len(ids) + 1)
                voice = r.voice(who) and r.spoken(who) if who not in heard else ""
                heard.add(who)
                name, before = stands(who), "".join(out)
                at = max(before.rfind(name), before.rfind(name[:1].upper() + name[1:]))
                if at >= 0:
                    rest = before[at + len(name):]
                    out = [before[:at + len(name)] + f" (S{n})" + (script.led(rest, voice) if voice else rest)]
            out.append(_line(p, usual))
            if last is None and who is not None and who not in heard and r.voice(who):
                heard.add(who)
                late = who  # its voice goes where it is named, after the line
        else:
            for m in r.find.finditer(p) if r.find else ():
                last = r.whose[m[1]]
            if late is not None:
                m, late, v = r.find.search(p), None, r.spoken(late)
                p = f"{p[:m.end()]}, {v}{p[m.end():]}"
            p = r.find.sub(lambda m: stands(r.whose[m[1]]), p) if r.find else p
            out.append(re.sub(r"(^|[.!?]\s+)([a-z])" if not k else r"([.!?]\s+)([a-z])", lambda m: m[1] + m[2].upper(), p))
    return re.sub(r"</d>\s*[.,](?=\s|$)", "</d>", "".join(out)).strip()


def _clock(s: float) -> str:
    return f"{int(s // 60):02d}:{s % 60:06.3f}"


def _move(movie: dict, shot: dict) -> str:
    """A move by H3's own name for it, as something the camera does."""
    v = shot.get("move") or ""
    t, name = camera.term("move", v), camera.said(movie, "move", v, h3=True)
    if not t or name == camera.said(movie, "move", v):
        return name
    slow = " at slow speed" if t.id in ("push_in", "pull_out", "circle") else " at fast speed" if t.id == "zoom_in" else ""
    return {"still": f"{name}, the camera does not move", "handheld": f"The camera is handheld, {name}"}.get(t.id) or f"The camera makes a {name}{slow}"


def say(r: script.Reading, how: str) -> str:
    usual = (r.movie.get("brief") or {}).get("speech") or ""
    if not r.movie.get("official"):  # plain sentences are asked for
        return script.told(r.movie, r.scene, refs=how == "refs")[0]
    refs = how == "refs"
    told: set[int] = set()

    def stands(i: int) -> str:
        if refs and r.number.get(i):
            return f"<Subject {r.number[i]}>"
        whole, what = r.stands_for(i), (r.cast[i].get("what") or "").strip()
        first, same = i not in told, [j for j in r.there if j != i and (r.cast[j].get("what") or "") == what]
        told.add(i)
        return whole if first or not what or same else f"the {what}"

    put = lambda id, **holes: words.say(r.movie, words.FORMS, f"h3.{id}", **holes)  # noqa: E731
    ids: dict[int, int] = {}
    heard: set[int] = set()
    shots, seen = [], {}
    for k, (s, at) in enumerate(zip(r.shots, r.times()), 1):
        for i in sorted({*script.who(r.cast, r.where(), s["text"]), *r.still(k - 1)}):
            seen.setdefault(i, []).append(k)
        frame, place, still = script.framed(r.movie, s), r.named(r.where(), stands), r.remain(k - 1, stands) if k > 1 else ""
        what, move = _spoken(r, r.happens(s), ids, heard, usual, stands), script._sentence(_move(r.movie, s))
        holes = {"place": place, "move": move, "what": what if what.endswith("</d>") else script._sentence(what)}
        shots.append(put("first", frame=script._sentence(frame), **holes) if k == 1 else
                     put("next", n=k, time=_clock(at), cut=camera.said(r.movie, "into", s.get("into") or "cut", h3=True), frame=frame or words.say(r.movie, words.SAID, "frame.other"), still=still, **holes))
    sounds = list(dict.fromkeys(s["sound"].strip().rstrip(".") for s in r.shots if (s.get("sound") or "").strip()))
    around = {"every": " ".join(script._sentence(r.named(x, stands)) for x in r.every_scene()), "shots": ("\n" if refs else " ").join(shots), "voices": sense.heard(r.movie, r.shots),
              "sounds": script._sentence(r.named("; ".join(sounds), stands)) if sounds else words.say(r.movie, words.SAID, "sound.none"),
              "music": words.say(r.movie, words.SAID, "music.on") if r.movie.get("music") else "N/A"}
    if not refs:
        return put("still" if how == "still" else "words", **around)
    who = {n: i for i, n in reversed(list(r.number.items())) if n}
    look = lambda n: f", {x[0].lower() + x[1:]}" if (x := (r.cast[who[n]].get("look") or "").strip().rstrip(".")) else ""  # noqa: E731
    about = r.named(r.scene.get("about") or "", stands).strip() or r.named(script._QUOTED.sub("", r.shots[0]["text"]) if r.shots else "", stands).strip()
    return put("refs", **around, about=script._sentence(script._QUOTED.sub("", about)),
               subjects="\n".join(put("subject", n=n, what=(r.cast[who[n]].get("what") or "subject").strip(), look=look(n)) for n in sorted(who)),
               kept="\n".join(put("person" if script.alone(r.cast[who[n]]) else "place", n=n, shots=", ".join(f"[Shot {k}]" for k in seen.get(who[n], [1]))) for n in sorted(who)))


MAKER = Maker(
    "h3", "MiniMax H3", 10, "Keeps the people in the pictures, cuts between shots and speaks.",
    (way("20 steps", "h3_reference_to_video", "h3_text_to_video", "h3_image_to_video"),
     way("8 steps", "h3_reference_to_video_turbo", "fasth3_text_to_video", "fasth3_image_to_video")),
    say, least=5, best=15, most=60,
    guide="The video model cuts between shots by itself and makes voices and sounds. A cut has to show something new: another person, another place in the room, a reaction. Otherwise keep the shot and move the camera.")

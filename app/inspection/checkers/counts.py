"""Counts: people, hands and faces found by small detectors (the ones Enhance uses), compared. More hands than two
per person, or two faces on one person, is flagged. Cheap: a fraction of a second per image, on a processor too. The
engine runs the detectors on its card, and on the processor only where the card cannot run them.

Crude by nature: it finds a third hand, not a twisted wrist, and a hand cut off by the frame or hidden behind
another person changes the count. Its people count also lets the vision checkers skip images without people.
"""
from __future__ import annotations

from .. import Checker, File, Model, Needs, Option, Result

NODE = "ShelfCount"
REV = "53cc19de382014514d9d4038601d261a7faa9b7b"
URL = f"https://huggingface.co/Bingsu/adetailer/resolve/{REV}/" + "{}"
DETECTORS = Model("adetailer", "People, hand and face detectors", "ultralytics", (
    File(URL.format("person_yolov8m-seg.pt"), "segm/person_yolov8m-seg.pt", 54827683),
    File(URL.format("hand_yolov8s.pt"), "bbox/hand_yolov8s.pt", 22507643),
    File(URL.format("face_yolov8m.pt"), "bbox/face_yolov8m.pt", 52026019)),
    "https://huggingface.co/Bingsu/adetailer", "Apache 2.0")


SURE = 0.4  # how sure a detector must be, unless set


def _sure(opts: dict, what: str) -> float:
    """How sure the detector of people, hands or faces must be: its own setting, else the one for all of them."""
    return float(opts.get(what) or opts.get("threshold") or SURE)


def build(g, key, image, folder, opts, device, gate, prompt=""):
    # the detectors run at the lowest of the three settings; what each found is kept or not by its own (read)
    g[key] = {"class_type": NODE, "inputs": {
        "image": image, "people": "segm/person_yolov8m-seg.pt", "hands": "bbox/hand_yolov8s.pt", "faces": "bbox/face_yolov8m.pt",
        "threshold": min(_sure(opts, k) for k in ("threshold", "hands_sure", "faces_sure")), "checker": "counts"}}
    return key


def _area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _shared(a, b) -> float:
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def distinct(boxes: list, sure: float) -> list:
    """The boxes a detector is sure enough of, each thing once. A detector often draws two boxes around one face seen
    from the side (the whole head, and the face in it): a box mostly inside a surer one, or sharing most of its area
    with it, is the same thing."""
    kept: list = []
    for b in sorted((b for b in boxes if len(b) < 5 or b[4] >= sure), key=lambda b: -(b[4] if len(b) > 4 else 1)):
        if not any(_shared(b, k) > 0.6 * min(_area(b), _area(k)) for k in kept if min(_area(b), _area(k)) > 0):
            kept.append(b)
    return kept


def spare_faces(people: list, faces: list) -> int:
    """Faces that are one too many for the people found: each person takes one face that is on them (its middle
    inside the person's box), and a face on nobody found is somebody the people detector missed (a face in a crowd,
    a close-up), not an extra face. What is left is a second face on a person who has one."""
    on = [[i for i, p in enumerate(people) if p[0] <= (f[0] + f[2]) / 2 <= p[2] and p[1] <= (f[1] + f[3]) / 2 <= p[3]] for f in faces]
    owner: dict[int, int] = {}  # person -> face

    def place(f: int, tried: set) -> bool:
        for p in on[f]:
            if p in tried:
                continue
            tried.add(p)
            if p not in owner or place(owner[p], tried):
                owner[p] = f
                return True
        return False
    return sum(1 for f in range(len(faces)) if on[f] and not place(f, set()))


def read(answer: dict, opts: dict) -> Result:
    boxes = answer.get("boxes") or {}
    if all(isinstance(boxes.get(k), list) for k in ("people", "hands", "faces")):
        found = {k: distinct(boxes[k], _sure(opts, s)) for k, s in (("people", "threshold"), ("hands", "hands_sure"), ("faces", "faces_sure"))}
        people, hands, faces = (len(found[k]) for k in ("people", "hands", "faces"))
        spare = spare_faces(found["people"], found["faces"])
    else:  # an answer without its boxes (an older engine): the counts alone
        people, hands, faces = (int(answer.get(k) or 0) for k in ("people", "hands", "faces"))
        spare = max(0, faces - people)
    seen = f"{people} {'person' if people == 1 else 'people'}, {hands} {'hand' if hands == 1 else 'hands'}, {faces} {'face' if faces == 1 else 'faces'}."
    if not people:
        return Result("clean", text=seen)
    flaws = []
    if hands > 2 * people and opts.get("flag_hands", True):
        flaws.append("hands")
    if spare and opts.get("flag_faces", True):
        flaws.append("face")
    return Result("flagged" if flaws else "clean", tuple(flaws), seen)


CHECKER = Checker(
    "counts", "Counts", "extra hands and faces", "counts", 10,
    needs=Needs(gpu_gb=0, cpu="fine"), models=(DETECTORS,),
    options=(Option("threshold", "People confidence", "number", SURE, min=0.1, max=0.9, step=0.05, tip='How sure the detector must be before it counts a person. Higher counts fewer, surer people.'),
             Option("hands_sure", "Hand confidence", "number", SURE, min=0.1, max=0.9, step=0.05, tip='How sure the detector must be before it counts a hand. Raise it when things that are not hands are counted.'),
             Option("faces_sure", "Face confidence", "number", SURE, min=0.1, max=0.9, step=0.05, tip='How sure the detector must be before it counts a face. Raise it when faces are flagged that are fine.'),
             Option("flag_hands", "Flag extra hands", "toggle", True, tip='Flags an image with more than two hands for each person.'),
             Option("flag_faces", "Flag extra faces", "toggle", True, tip='Flags an image where one person has two faces. A face on nobody the detector found is not counted as extra.')),
    lost="Without it, vision checkers cannot skip images without people.",
    nodes=(NODE,), build=build, read=read)

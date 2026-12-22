"""Counts: people, hands and faces found by small detectors (the ones Enhance uses), compared. More hands than two
per person, or more faces than people, is flagged. Cheap: a fraction of a second per image, on a processor too. The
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


def build(g, key, image, folder, opts, device, gate, prompt=""):
    g[key] = {"class_type": NODE, "inputs": {
        "image": image, "people": "segm/person_yolov8m-seg.pt", "hands": "bbox/hand_yolov8s.pt", "faces": "bbox/face_yolov8m.pt",
        "threshold": float(opts.get("threshold") or 0.4), "checker": "counts"}}
    return key


def read(answer: dict, opts: dict) -> Result:
    people, hands, faces = (int(answer.get(k) or 0) for k in ("people", "hands", "faces"))
    seen = f"{people} {'person' if people == 1 else 'people'}, {hands} {'hand' if hands == 1 else 'hands'}, {faces} {'face' if faces == 1 else 'faces'}."
    if not people:
        return Result("clean", text=seen)
    found = []
    if hands > 2 * people:
        found.append("hands")
    if faces > people:
        found.append("face")
    return Result("flagged" if found else "clean", tuple(found), seen)


CHECKER = Checker(
    "counts", "Counts", "extra hands and faces", "counts", 10,
    needs=Needs(gpu_gb=0, cpu="fine"), models=(DETECTORS,),
    options=(Option("threshold", "Detector confidence", "number", 0.4, min=0.1, max=0.9, step=0.05, tip='How sure the detector must be before it counts a person, face or hand. Higher counts fewer, surer ones.'),),
    lost="Without it, vision checkers cannot skip images without people.",
    nodes=(NODE,), build=build, read=read)

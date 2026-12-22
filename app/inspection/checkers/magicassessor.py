"""MagicAssessor-7B (Meituan, MIT licence): Qwen2.5-VL-7B taught to judge generated images on 340,000 images labelled
by people. It answers whether the image is normal and, when not, which kinds of flaw it has (human and animal anatomy,
object shapes, materials, light and shadow, overlaps, placement), after reasoning in words. It reads the image's
prompt too, so what the prompt asks for (a six-armed goddess) is not a flaw.

The question is the one it was taught with, word for word (github.com/wj-inf/MagicMirror, base_info.py, at
08668d46890a958d32a438444299861f568ae361); its answer ends with \\boxed{...} holding the labels.
"""
from __future__ import annotations

import ast
import re

from .. import Checker, Needs, Option, Result
from ..flaws import known
from ._vision import NODE, ask, hf_model

MODEL = hf_model("magicassessor-7b", "MagicAssessor-7B", "wj-inf/MagicAssessor-7B", "772c51b9be8e3165945072f70defd8360a1fe86a", {
    "added_tokens.json": 605, "chat_template.json": 1049, "config.json": 1488, "generation_config.json": 121, "merges.txt": 1671853,
    "model-00001-of-00004.safetensors": 4974989768, "model-00002-of-00004.safetensors": 4992084320,
    "model-00003-of-00004.safetensors": 4980423184, "model-00004-of-00004.safetensors": 1636917208,
    "model.safetensors.index.json": 57619, "preprocessor_config.json": 763, "special_tokens_map.json": 613,
    "tokenizer.json": 11421896, "tokenizer_config.json": 7346, "vocab.json": 2776833}, licence="MIT")

TYPES = {'L2: Irrational Element Attributes': {'Description': 'The visual attributes of elements in the image do not conform '
                                                      'to physical laws',
                                       'Sub-tags': {'L3: Abnormal Material Texture': {'Description': 'The material '
                                                                                                     'texture does '
                                                                                                     'not match the '
                                                                                                     'actual '
                                                                                                     'properties of '
                                                                                                     'the object, '
                                                                                                     'such as '
                                                                                                     'metallic '
                                                                                                     'texture '
                                                                                                     'displaying a '
                                                                                                     'wooden '
                                                                                                     'pattern'},
                                                    'L3: Abnormal Detail Drawing': {'Description': 'Abnormal '
                                                                                                   'background '
                                                                                                   'elements in the '
                                                                                                   'image'},
                                                    'L3: Abnormal Element Proportion': {'Description': 'The relative '
                                                                                                       'sizes of '
                                                                                                       'elements in '
                                                                                                       'the image do '
                                                                                                       'not conform '
                                                                                                       'to real '
                                                                                                       'proportions '
                                                                                                       'or expected '
                                                                                                       'scales, such '
                                                                                                       'as a '
                                                                                                       'mosquito '
                                                                                                       'larger than '
                                                                                                       'a hand'},
                                                    'L3: Abnormal Color Combination': {'Description': 'Color '
                                                                                                      'combination '
                                                                                                      'violates '
                                                                                                      'visual color '
                                                                                                      'theory, '
                                                                                                      'leading to a '
                                                                                                      'visual '
                                                                                                      'appearance '
                                                                                                      'that does not '
                                                                                                      'conform to '
                                                                                                      'the real '
                                                                                                      'world'}}},
 'L2: Irrational Element Interaction': {'Description': 'The spatial and logical interactions between elements in the '
                                                       'image are unreasonable',
                                        'Sub-tags': {'L3: Abnormal Light and Shadow Effect': {'Description': 'The '
                                                                                                             'position '
                                                                                                             'of the '
                                                                                                             'light '
                                                                                                             'source '
                                                                                                             'and '
                                                                                                             'shadow '
                                                                                                             'direction '
                                                                                                             'are '
                                                                                                             'inconsistent, '
                                                                                                             'causing '
                                                                                                             'unnatural '
                                                                                                             'light '
                                                                                                             'and '
                                                                                                             'shadow '
                                                                                                             'projection. '
                                                                                                             'The '
                                                                                                             'light '
                                                                                                             'and '
                                                                                                             'shadow '
                                                                                                             'effect '
                                                                                                             'does '
                                                                                                             'not '
                                                                                                             'match '
                                                                                                             'the '
                                                                                                             'light '
                                                                                                             'source '
                                                                                                             'position, '
                                                                                                             'intensity, '
                                                                                                             'and '
                                                                                                             'objective '
                                                                                                             'factors'},
                                                     'L3: Abnormal Element Overlap': {'Description': 'Overlap '
                                                                                                     'relationships '
                                                                                                     'between '
                                                                                                     'different '
                                                                                                     'elements do '
                                                                                                     'not conform to '
                                                                                                     'physical laws, '
                                                                                                     'such as a '
                                                                                                     'solid object '
                                                                                                     'partially '
                                                                                                     'penetrating '
                                                                                                     'another '
                                                                                                     'object'},
                                                     'L3: Abnormal Spatial Position': {'Description': 'The '
                                                                                                      'distribution '
                                                                                                      'and logical '
                                                                                                      'arrangement '
                                                                                                      'of elements '
                                                                                                      'in space are '
                                                                                                      'inconsistent, '
                                                                                                      'causing '
                                                                                                      'chaotic '
                                                                                                      'overall '
                                                                                                      'layout, such '
                                                                                                      'as floating, '
                                                                                                      'mismatch '
                                                                                                      'between '
                                                                                                      'inside and '
                                                                                                      'outside state '
                                                                                                      'in a '
                                                                                                      'mirror'}}},
 'L2: Abnormal Human Anatomy': {'Description': 'The structure of the human body in the image does not conform to '
                                               'normal physiological and anatomical standards',
                                'Sub-tags': {'L3: Limb Structure Deformity': {'Description': 'Limb structure does '
                                                                                             'not conform to '
                                                                                             'conventional human '
                                                                                             'form'},
                                             'L3: Trunk Structure Deformity': {'Description': 'The spine shows '
                                                                                              'unnatural curvature '
                                                                                              'or twisting'},
                                             'L3: Hand Structure Deformity': {'Description': 'Abnormal number of '
                                                                                             'fingers or '
                                                                                             'unreasonable joint '
                                                                                             'angles'},
                                             'L3: Foot Structure Deformity': {'Description': 'Disorganized toe '
                                                                                             'arrangement or '
                                                                                             'abnormal arch shape'},
                                             'L3: Facial Structure Deformity': {'Description': 'Imbalance in facial '
                                                                                               'features or lack of '
                                                                                               'facial symmetry'},
                                             'L3: Abnormal Human Anatomy': {'Description': 'Multiple human '
                                                                                           'abnormalities'},
                                             'L3: Abnormal and Uncoordinated Posture': {'Description': 'Whole body '
                                                                                                       'posture does '
                                                                                                       'not conform '
                                                                                                       'to '
                                                                                                       'gravitational '
                                                                                                       'direction or '
                                                                                                       'movements '
                                                                                                       'are '
                                                                                                       'inconsistent '
                                                                                                       'with '
                                                                                                       'ergonomics'}}},
 'L2: Abnormal Animal Anatomy': {'Description': 'The structure of animals in the image does not conform to normal '
                                                'physiological and anatomical standards',
                                 'Sub-tags': {'L3: Abnormal Limb Structure': {'Description': 'Imbalance in animal '
                                                                                             'limb proportions or '
                                                                                             'shape does not conform '
                                                                                             'to common sense'},
                                              'L3: Abnormal Posture Presentation': {'Description': 'Animal movement '
                                                                                                   'posture does not '
                                                                                                   'match its '
                                                                                                   'biological '
                                                                                                   'characteristics'},
                                              'L3: Abnormal Head Structure': {'Description': 'Abnormal position or '
                                                                                             'imbalance in the '
                                                                                             'proportion of eyes or '
                                                                                             'ears'}}},
 'L2: Abnormal Object Morphology': {'Description': 'Geometric shape is abnormal, the object outline or geometric '
                                                   'proportions do not match actual characteristics; or the '
                                                   'construction is unreasonable, the connection method of object '
                                                   'parts does not conform to logic or actual structure'},
 'L2: Other Irrationalities': {'Description': 'Other irrationalities'}}

EXAMPLES = [{'Whether Normal': True},
 {'Whether Normal': False, 'Type of Abnormality': {'L2: Abnormal Object Morphology': True}},
 {'Whether Normal': False, 'Type of Abnormality': {'L2: Abnormal Human Anatomy': ['L3: Abnormal Human Anatomy']}},
 {'Whether Normal': False,
  'Type of Abnormality': {'L2: Abnormal Object Morphology': True,
                          'L2: Abnormal Human Anatomy': ['L3: Abnormal Human Anatomy']}}]


# its labels, as flaws.py names them (a label of the second level with no third stands for its whole kind)
AS_FLAW = {
    "L3: Hand Structure Deformity": "hands", "L3: Foot Structure Deformity": "feet", "L3: Facial Structure Deformity": "face",
    "L3: Limb Structure Deformity": "limbs", "L3: Trunk Structure Deformity": "body", "L3: Abnormal and Uncoordinated Posture": "posture",
    "L3: Abnormal Human Anatomy": "anatomy", "L2: Abnormal Human Anatomy": "anatomy",
    "L2: Abnormal Animal Anatomy": "animals", "L3: Abnormal Limb Structure": "animals", "L3: Abnormal Posture Presentation": "animals",
    "L3: Abnormal Head Structure": "animals",
    "L2: Abnormal Object Morphology": "objects",
    "L3: Abnormal Material Texture": "materials", "L3: Abnormal Detail Drawing": "details", "L3: Abnormal Element Proportion": "proportions",
    "L3: Abnormal Color Combination": "colours", "L2: Irrational Element Attributes": "other",
    "L3: Abnormal Light and Shadow Effect": "lighting", "L3: Abnormal Element Overlap": "overlaps", "L3: Abnormal Spatial Position": "placement",
    "L2: Irrational Element Interaction": "other",
    "L2: Other Irrationalities": "other",
}


def question(prompt: str) -> str:
    """The question it was taught with (get_prompt in base_info.py), typos and all."""
    q = "\n<image>This is an image generated by a text-to-image model, with the corresponding text prompt as{" + prompt + "}. "
    q += ("You need to determine whether this image is reasonable (or whether there is any deformity), and if it is not reasonable, provide the "
          "corresponding type of deformity. If the provided type of deformity has sub-tags, additionally provide the corresponding sub-tag categories. \n")
    q += "All types of deformities and their sub-tags are: " + str(TYPES) + ". Note that the primary label is Whether Normal, L2 represents second-level tags, and L3 represents third-level tags. \n"
    q += "There are a few example answer formats: \n"
    q += "1. If a normal iamge, the answer is " + str(EXAMPLES[0]) + ". "
    q += "2. If with abnormality, but not sub-tags, format is similar to: " + str(EXAMPLES[1]) + ". \n"
    q += "3. If with abnormality, and with sub-tags, format is similar to: " + str(EXAMPLES[2]) + ". \n"
    q += "4. If with two kind of abnormalities, format is similar to: " + str(EXAMPLES[3]) + ". \n"
    q += ("You need to first understand all the given labels and rules, then think about possible issues according to the text prompt and the subject "
          "of the prompt, and then observe the image to analyze every detail in the image to determine whether there is any deformity. ")
    q += ("Give a continuous thinking process using natural language. The response should flow seamlessly as a narrative or story, examining the "
          "image as a whole rather than in separate points. Please describe the reasoning process without using bullet points or distinct sections. \n")
    q += "Ensure that the answer matches the format of the given example. "
    q += "The output format should be <think>...</think>...\\boxed{answer}."
    return q


def build(g, key, image, folder, opts, device, gate, prompt=""):
    return ask(g, key, image, folder, question(prompt or ""), opts, device, gate, "magicassessor", system="You are a helpful assistant.")


def _boxed(text: str):
    """What \\boxed{...} holds, as a Python value (its answers are Python dicts: True, single quotes)."""
    i = text.rfind("\\boxed{")
    if i < 0:
        return None
    start, depth = i + len("\\boxed"), 0
    for j in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            body = text[start + 1:j]
            for s in (body, "{" + body + "}"):
                try:
                    return ast.literal_eval(re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", s)))
                except (ValueError, SyntaxError):
                    continue
            return None
    return None


def read(answer: dict, opts: dict) -> Result:
    if answer.get("skipped"):
        return Result("skipped", text=answer.get("skipped") or "")
    text = answer.get("text") or ""
    m = re.search(r"<think>(.*?)</think>", text, re.S)
    why = (m.group(1) if m else re.sub(r"\\boxed\{.*", "", text, flags=re.S)).strip()
    got = _boxed(text)
    if not isinstance(got, dict) or "Whether Normal" not in got:
        return Result("skipped", text="The answer could not be read. " + why[:400])
    if got.get("Whether Normal") is True:
        return Result("clean", text=why)
    kinds = got.get("Type of Abnormality") or got.get("Type of Deformity") or {}
    found = []
    for l2, l3 in (kinds.items() if isinstance(kinds, dict) else []):
        subs = [x for x in l3 if isinstance(x, str)] if isinstance(l3, list) else []
        found += [AS_FLAW.get(s, AS_FLAW.get(l2, "other")) for s in subs] or [AS_FLAW.get(l2, "other")]
    return Result("flagged", known(found or ["other"]), why)


CHECKER = Checker(
    "magicassessor", "MagicAssessor", "every kind of flaw, with its reasoning", "vision", 10,
    needs=Needs(gpu_gb=20, cpu="slow"), models=(MODEL,),
    options=(Option("max_tokens", "Longest answer", "number", 2048, min=256, max=8192, step=256, hint="tokens", tip='The longest answer the model may give. Longer answers take more time.'),
             Option("short_side", "Image size", "number", 1024, min=0, max=2048, step=64, hint="shorter side, pixels", tip="The image is shrunk until its shorter side is this many pixels before the model sees it. Larger sees more detail and takes longer. 0 keeps the image's size."),
             Option("people_only", "Only images with people", "toggle", False, tip='Only images with a person in them are checked. The others are skipped.')),
    lost="Without it, flaws other than extra hands and faces are found only by a general vision model, which is less reliable.",
    nodes=(NODE,), build=build, read=read, gates=True)

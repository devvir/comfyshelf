"""Which workflow a task uses (app/choosing): one answer, whatever the workflow comes from."""
from app import choosing, converting, db, generate, templates
from tests.test_generate import _template, env  # noqa: F401 - the fixture
from tests.test_new_task_kinds import videos  # noqa: F401


def test_every_origin_is_found_and_the_family_s_is_asked_last():
    assert [m.__name__.rsplit(".", 1)[-1] for m in choosing._origins()] == ["template", "family"]


def test_every_template_answers_with_a_workflow_or_a_sentence(videos):  # noqa: F811
    """A template with nothing New task can set (Remove the background, an upscale by a model alone) ended in an error
    of the program's own."""
    c, row, offer = db.connect(), _template(), choosing.Offer(db.connect(), videos, None)
    names = [converting.TEMPLATE + t["path"] for g in templates.index() for t in g["templates"]]
    assert len(names) > 50
    for name in names:
        ch = choosing.choose(c, row, videos, None, name=name, offer=offer, origin=name)
        assert ch.anatomy or (ch.problem and ch.problem[0].isupper() and ch.problem.rstrip()[-1] in ".:)"), (name, ch.problem)
        assert ch.name.startswith(converting.TEMPLATE) and ch.workflows
    info = generate.template_info(c, row, videos, workflow="template:local:shelf/Edit/remove_background.json")
    assert info["problem"] == "New task cannot change this template. Open the template on the Canvas."


def test_choosing_twice_with_one_offer_gives_the_same_answer(videos):  # noqa: F811
    """A batch asks once for each of its images: an error found for one model's kind of file is not kept for the next."""
    c, row, offer = db.connect(), _template(), choosing.Offer(db.connect(), videos, None)
    ask = lambda model: choosing.choose(c, row, videos, None, model, offer=offer)  # noqa: E731
    first = ask(None)
    ask("Wan/wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors")
    again = ask(None)
    assert (first.name, first.workflows, first.graph) == (again.name, again.workflows, again.graph) and first.own


def test_the_loras_our_workflows_are_built_on_are_said_and_the_user_s_own_are_not(videos):  # noqa: F811
    """A 4-step template without its Lightning LoRA makes noise: New task shows such a LoRA locked."""
    c, row, offer = db.connect(), _template(), choosing.Offer(db.connect(), videos, None)
    way = "template:local:shelf/Video/wan22_text_to_video.json"
    ch = choosing.choose(c, generate.blank_row(videos), videos, None, name=way, offer=offer, origin=way)
    assert any("lightx2v_4steps" in n for n in ch.needs)
    loras = generate._fields(offer.source(row), ch)["loras"]
    assert loras and all(x["needed"] for x in loras)
    own = choosing.choose(c, row, videos, None, offer=offer)
    assert own.own and not own.needs and not any(x["needed"] for x in generate._loras(own.anatomy, own.needs))

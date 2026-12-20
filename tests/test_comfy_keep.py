"""What the engine said about its nodes is kept across restarts (of ComfyShelf, or of the engine), so the New task
window opens at once, without waiting on an engine that is starting or busy."""
import time

import pytest

from app import comfy

KS = "/object_info/KSampler"
SAID = {"KSampler": {"input": {"required": {"sampler_name": [["euler", "dpmpp_2m"], {}]}}}}


def _client(tmp_path, answers: dict, asked: list):
    c = comfy.Client("http://127.0.0.1:9", keep=tmp_path / "nodes.json")

    def req(method, path, body=None):
        asked.append(path)
        if path not in answers:
            raise comfy.ComfyError("The engine is not answering.")
        return answers[path]
    c._req = req
    return c


def _settled(c, timeout=3.0):
    end = time.time() + timeout
    while (c._refreshing or c._saving["due"]) and time.time() < end:
        time.sleep(0.02)


def test_a_node_said_before_a_restart_of_comfyshelf_is_given_at_once(tmp_path):
    asked: list = []
    first = _client(tmp_path, {KS: SAID}, asked)
    assert first.combo("KSampler", "sampler_name") == ["euler", "dpmpp_2m"]
    _settled(first)
    assert (tmp_path / "nodes.json").exists()
    # the next run, with an engine that does not answer yet: the kept list, at once, and asked for again behind
    later: list = []
    second = _client(tmp_path, {}, later)
    t = time.time()
    assert second.combo("KSampler", "sampler_name") == ["euler", "dpmpp_2m"]
    assert time.time() - t < 0.5
    _settled(second)
    assert later == [KS]


def test_after_the_engine_restarts_the_old_lists_are_given_while_it_says_them_again(tmp_path):
    asked: list = []
    c = _client(tmp_path, {KS: SAID}, asked)
    c.node("KSampler")
    c.restarting()
    assert c.node("KSampler") == SAID["KSampler"]  # given, and asked for again
    _settled(c)
    assert c._cache[KS][1] == SAID
    # a view (New task's check) also takes it
    c.restarting()
    assert c.known().node("KSampler") == SAID["KSampler"]


def test_a_deleted_model_drops_what_was_kept(tmp_path):
    c = _client(tmp_path, {KS: SAID}, [])
    c.node("KSampler")
    c.drop()
    c._req = lambda *a, **k: (_ for _ in ()).throw(comfy.ComfyError("The engine is not answering."))
    with pytest.raises(comfy.ComfyError):
        c.node("KSampler")


def test_every_nodes_definitions_are_kept_across_an_engine_restart_and_asked_for_when_none_are(tmp_path):
    """A template is read with every node's definition: a view never gives none (LoadImage would look not
    installed). Kept across the engine's restart; when none are kept (a model deleted), asked for now."""
    every = {"LoadImage": {"input": {}}, "KSampler": SAID["KSampler"]}
    asked: list = []
    c = _client(tmp_path, {"/object_info": every}, asked)
    assert c.object_info(cache_s=300) == every
    c.restarting()
    asked.clear()
    assert c.known().object_info(cache_s=300) == every  # the one from before, at once
    c.drop()  # nothing kept
    assert c.known().object_info(cache_s=300) == every and "/object_info" in asked

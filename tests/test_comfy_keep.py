"""What the engine said about its nodes is kept across restarts (of ComfyShelf, or of the engine), so the New task
window opens at once, without waiting on an engine that is starting or busy."""
import time

import pytest

from app import comfy

KS = "/object_info/KSampler"
SAID = {"KSampler": {"input": {"required": {"sampler_name": [["euler", "dpmpp_2m"], {}]}}}}


def _client(tmp_path, answers: dict, asked: list):
    c = comfy.Client("http://127.0.0.1:9", keep=tmp_path / "nodes.json")

    def req(method, path, body=None, timeout=None):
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


def test_every_node_is_kept_between_runs_so_a_window_opens_with_the_engine_down(tmp_path):
    """Extend, New task and Convert to video read a workflow against every node's definition. Kept only in memory, a
    restart of ComfyShelf (every update) left them asking the engine, and failing while it was down or busy."""
    every = {**SAID, "SaveImage": {"input": {"required": {}}}}
    first = _client(tmp_path, {"/object_info": every}, [])
    assert first.object_info(cache_s=300) == every
    end = time.time() + 3
    while not comfy._every(tmp_path / "nodes.json").exists() and time.time() < end:
        time.sleep(0.02)
    # the next run: no engine answers, at any moment
    asked: list = []
    second = _client(tmp_path, {}, asked)
    t = time.time()
    assert second.object_info(cache_s=300) == every and second.object_info(cache_s=0) == every
    assert second.node("SaveImage") == every["SaveImage"]             # one never asked for by itself: as every node's has it
    assert second.combo("KSampler", "sampler_name", cache_s=0) == ["euler", "dpmpp_2m"]
    assert time.time() - t < 0.5
    with pytest.raises(comfy.ComfyError):  # one that is not among them may be new: asked for, never said to be missing
        second.node("BrandNew", cache_s=0)
    _settled(second)
    assert "/object_info" not in __import__("json").loads((tmp_path / "nodes.json").read_text() or "{}") if (tmp_path / "nodes.json").exists() else True


def test_saved_workflows_are_read_from_their_folder_not_asked_of_the_engine(tmp_path):
    """The canvas's saved workflows are files in ComfyUI's user folder, which ComfyShelf has (Docker). They were
    written there directly and read back through the engine, so listing or opening one waited on an engine at work."""
    import json
    (tmp_path / "models").mkdir()
    folder = tmp_path / "user" / "default" / "workflows" / "shelf" / "sub"
    folder.mkdir(parents=True)
    (folder / "one.json").write_text(json.dumps({"nodes": []}))
    (folder.parent / "two.json").write_text(json.dumps({"nodes": [1]}))
    (folder.parent / "notes.txt").write_text("x")
    c = comfy.Client("http://127.0.0.1:9", models_dir=tmp_path / "models")  # nothing answers there
    assert c.user_files("workflows/shelf") == ["sub/one.json", "two.json"]
    assert c.user_file("workflows/shelf/two.json") == {"nodes": [1]} and c.user_file("workflows/shelf/none.json") is None
    assert c.user_files("workflows/other") == []
    with pytest.raises(comfy.ComfyError):
        c.user_files("../..")


def test_an_engine_back_with_another_node_says_so_and_gives_the_new_list(tmp_path):
    """The engine's image is built again with a node it did not have: the list kept from before was given for as long
    as a page stayed open, and a workflow using the new node showed it as missing. Once the engine answers again it
    is asked anew, behind, and what differs is said."""
    old = {"KSampler": SAID["KSampler"]}
    new = {**old, "ShelfKeepPhoto": {"input": {"required": {}}}}
    answers, asked, told = {comfy.EVERY_NODE: old, KS: SAID}, [], []
    c = _client(tmp_path, answers, asked)
    assert c.get(comfy.EVERY_NODE, 300) == old and c.get(KS, 300) == SAID
    answers[comfy.EVERY_NODE] = new
    answers[KS] = {"KSampler": {"input": {"required": {"sampler_name": [["euler", "dpmpp_2m", "res_multistep"], {}]}}}}
    assert c.get(comfy.EVERY_NODE, 300) == old          # still the kept one: nothing says it changed
    c.again(lambda: told.append("changed"))
    for _ in range(100):
        if told:
            break
        time.sleep(0.02)
    assert told == ["changed"] and c.get(comfy.EVERY_NODE, 300) == new
    assert c.get(KS, 300) == {"KSampler": new["KSampler"]}  # a single node's kept answer went with the old list
    c.again(lambda: told.append("changed"))                  # back again with the same nodes: nothing to say
    time.sleep(0.3)
    assert told == ["changed"]
    del answers[comfy.EVERY_NODE]                            # back, then silent: what is kept stays
    c.again(lambda: told.append("changed"))
    time.sleep(0.3)
    assert told == ["changed"] and c.get(comfy.EVERY_NODE, 300) == new


def test_a_list_asked_for_now_that_comes_late_is_said_when_it_comes(tmp_path, monkeypatch):
    """A pack was just installed and the engine is too busy to answer in time: the kept list is given, without the new
    node, and the window that asked had no other word of it. The list that comes later is said to the pages."""
    from app import events
    old, new = {"KSampler": SAID["KSampler"]}, {"KSampler": SAID["KSampler"], "SN_Thing": {"input": {}}}
    answers, asked, told = {comfy.EVERY_NODE: old}, [], []
    monkeypatch.setattr(events, "emit", lambda name, *a, **k: told.append(name))
    c = _client(tmp_path, answers, asked)
    assert c.get(comfy.EVERY_NODE, 300) == old
    c._silent_at = time.time()  # just found silent: not waited for
    answers[comfy.EVERY_NODE] = new
    assert c.get(comfy.EVERY_NODE, 0) == old
    for _ in range(100):
        if told:
            break
        time.sleep(0.02)
    assert told == ["engine.nodes"] and c.get(comfy.EVERY_NODE, 300) == new
    c._refresh(comfy.EVERY_NODE)  # nobody waiting for it: nothing to say, whatever it brings
    answers[comfy.EVERY_NODE] = old
    time.sleep(0.2)
    assert told == ["engine.nodes"]

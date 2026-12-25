"""A setting the launcher applies on the machine (a model folder: ./shelf folder; the output folder: ./shelf output),
asked of the builder until what runs is what the setting says. The builder starts the API again once it has applied
it. A failure (no such folder, no write access) is shown on the page, told to root once, and tried again every
minute: the drive may be mounted later, the folder made."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from . import events

log = logging.getLogger(__name__)
RETRY = 60  # seconds between tries of a setting that could not be applied


class HostSetting:
    """task: the builder's name for the work (its status says it); ask(want): has the builder apply it; tell(c, want,
    said): root told why it failed; event: said when what the page shows changes; failed(want): the sentence the
    builder's log has nothing for."""

    def __init__(self, task: str, ask: Callable[[Any], None], tell: Callable[[Any, Any, str], None], event: str,
                 failed: Callable[[Any], str]):
        self.task, self.ask, self.tell, self.event, self.failed_text = task, ask, tell, event, failed
        self.asked: list = [None, 0.0]  # what the builder was last asked to apply, and when
        self.told: Any = None           # the one whose failure root was told of
        self.failed: dict = {}          # the one last asked for: why it could not be applied (shown until it is)

    def again(self) -> None:
        """The setting changed: asked for in the next round, not after the minute between tries."""
        self.asked[:] = [None, 0.0]

    def error(self, want) -> str | None:
        return self.failed.get(want)

    def _fail(self, want, said: str) -> None:
        if self.failed.get(want) != said:
            self.failed.clear()
            self.failed[want] = said
            events.emit(self.event, None)

    def step(self, c, want, refused: str | None = None) -> None:
        """One round. want: what the setting says where it differs from what runs (None: they agree). refused: why
        it cannot be applied at all (shown, never asked)."""
        from . import manager
        if want is None:
            self.asked[0] = None
            self.failed.clear()
            return
        if refused:
            return self._fail(want, refused)
        if self.asked[0] == want:
            try:
                st = manager.build_status()
            except manager.ManagerError:
                return
            if st.get("task") != self.task or st.get("running") or st.get("ok") is not False:
                return  # still running, or done: the API starts again with it
            said = next((x for x in reversed(st.get("log") or []) if x.strip()), "") or self.failed_text(want)
            self._fail(want, said)
            if self.told != want:
                self.told = want
                self.tell(c, want, said)
        if time.time() - self.asked[1] < RETRY:
            return
        self.asked[:] = [want, time.time()]
        try:
            self.ask(want)
            manager.follow()
        except manager.ManagerError as e:  # the builder is busy with something else: asked again next round
            self.asked[:] = [None, 0.0]
            log.warning("%s: %s", self.task, e)
            return
        events.emit(self.event, None)

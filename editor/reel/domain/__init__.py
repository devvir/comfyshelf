"""The editor's domain: what a video edit is and every change that can be made to one.

Nothing here touches files, processes, the network or the clock, and nothing imports from outside this package
(a test keeps it so). Ids come in through `edits.Ids`; media is an opaque id plus probed facts.
"""

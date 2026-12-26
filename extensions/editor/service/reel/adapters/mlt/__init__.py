"""The renderer: a project compiled to MLT XML (`compile.to_xml`) and rendered by `melt` (`render.MeltRenderer`).

Each effect kind and transition kind has its own file in `effects/` and `transitions/`, found by file name; a kind
the domain offers but that has no file here is simply not offered by this renderer.
"""

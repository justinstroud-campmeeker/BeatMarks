# Copyright (c) 2026 Beat Marks contributors. MIT License, see LICENSE.
"""Beat Marks: a Sequencer mark on every beat of the music."""
import re
import unreal

MIN_VERSION = (5, 9)


def _engine_ok():
    m = re.match(r"(\d+)\.(\d+)", unreal.SystemLibrary.get_engine_version())
    version = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    if version < MIN_VERSION or not hasattr(unreal.MovieSceneSequenceExtensions,
                                            "add_marked_frame_range_to_sequence"):
        unreal.log_warning("Beat Marks needs Unreal Engine %d.%d or newer; not loaded." % MIN_VERSION)
        return False
    return True


def startup():
    if not _engine_ok():
        return
    from . import ui
    ui.register()
    unreal.log("Beat Marks: added to the Sequencer toolbar and Tools menu.")

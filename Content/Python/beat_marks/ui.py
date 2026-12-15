# Copyright (c) 2026 Beat Marks contributors. MIT License, see LICENSE.
"""Beat Marks editor UI: a dropdown in the Sequencer toolbar (and Tools menu)."""
import unreal

from . import core

OWNER = "BeatMarks"
TOOLBAR = "Sequencer.MainToolBar"
SUBMENU = TOOLBAR + ".BeatMarks"            # combo button menu = <parent>.<entry name>
TOOLS_MENU = "LevelEditor.MainMenu.Tools"
ICON = ("EditorStyle", "ClassIcon.AudioComponent")

_entries = []                               # keep Python entry objects alive


@unreal.uclass()
class BeatMarksOptions(unreal.Object):
    """Settings shown in the Place Beats dialog."""
    bpm = unreal.uproperty(float, meta={
        "DisplayName": "Tempo (BPM)", "Category": "Beat Marks", "ClampMin": "1", "ClampMax": "999",
        "ToolTip": "Beats per minute of the music."})
    beats_per_bar = unreal.uproperty(int, meta={
        "DisplayName": "Beats Per Bar", "Category": "Beat Marks", "ClampMin": "1", "ClampMax": "32",
        "ToolTip": "4 for 4/4, 3 for 3/4. Beat 1 of each bar gets an orange mark."})


@unreal.uclass()
class BeatMarksMidiOptions(unreal.Object):
    """Settings shown in the Import MIDI dialog."""
    midi_file = unreal.uproperty(unreal.FilePath, meta={
        "DisplayName": "MIDI File", "Category": "Beat Marks",
        "FilePathFilter": "MIDI files (*.mid;*.midi)|*.mid;*.midi",
        "ToolTip": "Every note of the first track becomes a mark range. "
                   "The start of the MIDI file lines up with the first beat."})


def _notify(message, error=False):
    if error:
        unreal.log_error(message)
        unreal.EditorDialog.show_message("Beat Marks", message, unreal.AppMsgType.OK,
                                         unreal.AppReturnType.OK, unreal.AppMsgCategory.ERROR)
    else:
        unreal.log("Beat Marks: " + message)


def _require_sequence():
    seq = core.get_sequence()
    if seq is None:
        _notify("Open a Level Sequence in Sequencer first.", error=True)
    return seq


def place_beats_dialog():
    seq = _require_sequence()
    if seq is None:
        return
    marks = core.get_marks(seq)
    ref, source = core.find_reference(seq, marks)
    bpm, bpb = core.last_settings(seq)

    opts = BeatMarksOptions()
    opts.bpm, opts.beats_per_bar = bpm, bpb
    view = unreal.EditorDialogLibraryObjectDetailsViewOptions()
    view.show_object_name = False
    view.allow_search = False
    view.min_width = 420
    title = "Beat Marks: first beat = %s (frame %.2f)" % (source, core.tick_to_display_frame(seq, ref))
    if not unreal.EditorDialog.show_object_details_view(title, opts, view):
        return

    try:
        with unreal.ScopedEditorTransaction("Place Beat Marks (%g BPM)" % opts.bpm):
            n = core.place_beats(seq, opts.bpm, opts.beats_per_bar)
    except Exception as e:  # show problems in a dialog, not just the log
        _notify(str(e), error=True)
        return
    unreal.LevelSequenceEditorBlueprintLibrary.refresh_current_level_sequence()
    _notify("%d beats at %g BPM in %s. Save the sequence to keep your saved marks."
            % (n, opts.bpm, seq.get_name()))


def restore_marks():
    seq = _require_sequence()
    if seq is None:
        return
    try:
        with unreal.ScopedEditorTransaction("Restore Marks"):
            removed, restored = core.restore_marks(seq)
    except Exception as e:
        _notify(str(e), error=True)
        return
    unreal.LevelSequenceEditorBlueprintLibrary.refresh_current_level_sequence()
    _notify("removed %d beat mark(s), restored %d mark(s) in %s." % (removed, restored, seq.get_name()))


def import_midi_dialog():
    seq = _require_sequence()
    if seq is None:
        return
    ref, source = core.find_reference(seq)

    opts = BeatMarksMidiOptions()
    last = core.get_meta(seq, core.META_MIDI)
    if last:
        path = unreal.FilePath()
        path.file_path = last
        opts.midi_file = path
    view = unreal.EditorDialogLibraryObjectDetailsViewOptions()
    view.show_object_name = False
    view.allow_search = False
    view.min_width = 520
    title = "Import MIDI: starts at %s (frame %.2f)" % (source, core.tick_to_display_frame(seq, ref))
    if not unreal.EditorDialog.show_object_details_view(title, opts, view):
        return
    path = opts.midi_file.file_path
    if not path:
        _notify("Pick a MIDI file first.", error=True)
        return

    try:
        with unreal.ScopedEditorTransaction("Import MIDI Marks"):
            n, info = core.import_midi(seq, path)
    except Exception as e:
        _notify("Couldn't import %s: %s" % (path, e), error=True)
        return
    unreal.LevelSequenceEditorBlueprintLibrary.refresh_current_level_sequence()
    track = "track %d of %d" % (info["track"], info["tracks"])
    if info["name"]:
        track += ' ("%s")' % info["name"]
    _notify("%d MIDI note marks from %s in %s." % (n, track, seq.get_name()))


def _can_restore():
    seq = core.get_sequence()
    return seq is not None and core.can_restore(seq)


@unreal.uclass()
class BeatMarksPlaceEntry(unreal.ToolMenuEntryScript):
    @unreal.ufunction(override=True)
    def execute(self, context):
        place_beats_dialog()

    @unreal.ufunction(override=True)
    def can_execute(self, context):
        return core.get_sequence() is not None


@unreal.uclass()
class BeatMarksMidiEntry(unreal.ToolMenuEntryScript):
    @unreal.ufunction(override=True)
    def execute(self, context):
        import_midi_dialog()

    @unreal.ufunction(override=True)
    def can_execute(self, context):
        return core.get_sequence() is not None


@unreal.uclass()
class BeatMarksRestoreEntry(unreal.ToolMenuEntryScript):
    @unreal.ufunction(override=True)
    def execute(self, context):
        restore_marks()

    @unreal.ufunction(override=True)
    def can_execute(self, context):
        return _can_restore()


def _add_actions(menu, menu_name, section):
    for cls, name, text, tip in (
        (BeatMarksPlaceEntry, "PlaceBeats", "Place Beats...",
         "Save your marks and add a mark on every beat, starting at the FIRST_BEAT mark "
         "(or the first mark, or the start of the sequence)."),
        (BeatMarksMidiEntry, "ImportMidi", "Import MIDI Notes...",
         "Add a mark range for every note in a MIDI file, starting at the first beat. "
         "Replaces earlier MIDI marks; beat marks and your own marks are left alone."),
        (BeatMarksRestoreEntry, "RestoreMarks", "Restore Marks",
         "Remove the beat and MIDI marks and put your saved marks back."),
    ):
        entry = cls()
        entry.init_entry(OWNER, menu_name, section, name, text, tip)
        menu.add_menu_entry_object(entry)
        _entries.append(entry)


def register():
    menus = unreal.ToolMenus.get()

    # Sequencer toolbar: "Beat Marks" dropdown
    toolbar = menus.extend_menu(TOOLBAR)
    toolbar.add_section("BeatMarks", "Beat Marks")
    combo = unreal.ToolMenuEntry(name="BeatMarks", type=unreal.MultiBlockType.TOOL_BAR_COMBO_BUTTON)
    combo.set_label("Beat Marks")
    combo.set_tool_tip("Place a mark on every beat, import MIDI notes as marks, or restore your own marks.")
    combo.set_icon(*ICON)
    toolbar.add_menu_entry("BeatMarks", combo)
    sub = menus.register_menu(SUBMENU, "", unreal.MultiBoxType.MENU, False)
    sub.add_section("Actions", "Beat Marks")
    _add_actions(sub, SUBMENU, "Actions")

    # Level Editor: Tools > Beat Marks (works even when the toolbar is crowded)
    tools = menus.extend_menu(TOOLS_MENU)
    tools.add_section("BeatMarks", "Beat Marks")
    _add_actions(tools, TOOLS_MENU, "BeatMarks")

    menus.refresh_all_widgets()


def unregister():
    menus = unreal.ToolMenus.get()
    menus.unregister_owner_by_name(OWNER)
    menus.remove_section(TOOLBAR, "BeatMarks")
    menus.remove_section(TOOLS_MENU, "BeatMarks")
    menus.remove_menu(SUBMENU)
    menus.refresh_all_widgets()
    _entries.clear()

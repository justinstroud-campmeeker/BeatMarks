# Copyright (c) 2026 Beat Marks contributors. MIT License, see LICENSE.
"""
Beat Marks core: places one Sequencer mark per beat and saves/restores the
user's own marks. No UI here, so it can be called from scripts or tests.

First beat: a mark labeled FIRST_BEAT, else the earliest mark, else the start
of the playback range. The generated first-beat mark is also labeled
FIRST_BEAT, so dragging it and placing beats again re-syncs the grid.

MIDI import: every note of a MIDI file becomes a mark range (note on to note
off), with the start of the MIDI file at the first beat. MIDI marks are kept
when beats are placed and removed by Restore Marks.
"""
import json
import unreal

REF_LABEL = "FIRST_BEAT"                 # a mark with this exact label is the first beat
BEAT_TAG = "[BeatMarks]"                 # in the comment of every generated beat mark
MIDI_TAG = "[BeatMarks:MIDI]"            # in the comment of every MIDI note mark
META_SAVED = "BeatMarks.SavedMarks"      # sequence metadata: the user's marks (JSON)
META_BPM = "BeatMarks.BPM"               # sequence metadata: last BPM
META_BPB = "BeatMarks.BeatsPerBar"       # sequence metadata: last beats per bar
META_MIDI = "BeatMarks.MidiFile"         # sequence metadata: last MIDI file

DEFAULT_BPM = 120.0
DEFAULT_BEATS_PER_BAR = 4
REF_COLOR = unreal.LinearColor(1.0, 0.15, 0.15, 1.0)        # first beat
DOWNBEAT_COLOR = unreal.LinearColor(1.0, 0.55, 0.0, 1.0)    # beat 1 of each bar
MIDI_COLOR = unreal.LinearColor(0.0, 0.8, 1.0, 1.0)         # MIDI notes

MSE = unreal.MovieSceneSequenceExtensions
TICKS = unreal.MovieSceneTimeUnit.TICK_RESOLUTION


# ---------------------------------------------------------------- helpers
def _assets():
    return unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)


def get_meta(seq, tag):
    return _assets().get_metadata_tag(seq, tag)


def set_meta(seq, tag, value):
    if value:
        _assets().set_metadata_tag(seq, tag, value)
    else:
        _assets().remove_metadata_tag(seq, tag)


def get_sequence():
    """The sequence shown in Sequencer (the focused shot if you've drilled into one)."""
    lib = unreal.LevelSequenceEditorBlueprintLibrary
    return lib.get_focused_level_sequence() or lib.get_current_level_sequence()


def get_marks(seq):
    return list(MSE.get_marked_frames_from_sequence(seq, TICKS))


def start_tick(mark):
    return MSE.get_marked_frame_start_frame(mark).value


def end_tick(mark):
    return MSE.get_marked_frame_end_frame(mark).value


def label(mark):
    return mark.get_editor_property("label")


def is_beat(mark):
    return BEAT_TAG in (mark.get_editor_property("comment") or "")


def is_midi(mark):
    return MIDI_TAG in (mark.get_editor_property("comment") or "")


def is_generated(mark):
    return is_beat(mark) or is_midi(mark)


def delete_where(seq, marks, keep_if):
    """Delete marks that fail keep_if. Back to front so earlier indices stay valid."""
    removed = 0
    for i in reversed(range(len(marks))):
        if not keep_if(marks[i]):
            MSE.delete_marked_frame(seq, i)
            removed += 1
    return removed


def mark_key(mark):
    """Identity used to avoid restoring a mark that's already there."""
    return (start_tick(mark), end_tick(mark), label(mark))


def text_to_mark(text):
    m = unreal.MovieSceneMarkedFrame()
    m.import_text(text)
    return m


def load_saved(seq):
    """Saved user marks as export-text strings (keeps range, color, comment, flags)."""
    raw = get_meta(seq, META_SAVED)
    return json.loads(raw) if raw else []


def store_saved(seq, texts):
    set_meta(seq, META_SAVED, json.dumps(texts) if texts else "")


def ticks_per_sec(seq):
    r = MSE.get_tick_resolution(seq)
    return float(r.numerator) / float(r.denominator)


def tick_to_display_frame(seq, tick):
    rate = MSE.get_display_rate(seq)
    return tick / ticks_per_sec(seq) * rate.numerator / rate.denominator


def find_reference(seq, marks=None):
    """First beat. Returns (tick, description)."""
    marks = [m for m in (get_marks(seq) if marks is None else marks) if not is_midi(m)]
    refs = sorted((m for m in marks if label(m) == REF_LABEL), key=lambda m: (is_beat(m), start_tick(m)))
    if refs:
        return start_tick(refs[0]), "the %s mark" % REF_LABEL
    if marks:
        return min(start_tick(m) for m in marks), "the first mark"
    return int(round(MSE.get_playback_start_seconds(seq) * ticks_per_sec(seq))), "the start of the sequence"


def beats_showing(seq, marks=None):
    marks = get_marks(seq) if marks is None else marks
    return any(is_beat(m) for m in marks)


def can_restore(seq):
    return any(is_generated(m) for m in get_marks(seq)) or bool(load_saved(seq))


def last_settings(seq):
    bpm, bpb = get_meta(seq, META_BPM), get_meta(seq, META_BPB)
    return (float(bpm) if bpm else DEFAULT_BPM, int(bpb) if bpb else DEFAULT_BEATS_PER_BAR)


# ---------------------------------------------------------------- actions
def place_beats(seq, bpm, beats_per_bar=DEFAULT_BEATS_PER_BAR):
    """Save the user's marks, clear, add one mark per beat to the end of the
    playback range. Returns the number of beats."""
    if not 1 <= bpm <= 999:
        raise ValueError("BPM must be between 1 and 999 (got %g)." % bpm)
    beats_per_bar = max(1, int(beats_per_bar))

    marks = get_marks(seq)
    new_user = [m for m in marks if not is_generated(m)]

    # First run: the saved set is whatever is there now. Re-run while beats are
    # showing: keep the saved set and add marks made in between (a new
    # FIRST_BEAT replaces the saved one).
    saved = []
    if beats_showing(seq, marks):
        replace_ref = any(label(m) == REF_LABEL for m in new_user)
        saved = [t for t in load_saved(seq) if not (replace_ref and label(text_to_mark(t)) == REF_LABEL)]
    saved += [m.export_text() for m in new_user]

    tps = ticks_per_sec(seq)
    ref_tick, _ = find_reference(seq, marks)
    stop_tick = MSE.get_playback_end_seconds(seq) * tps
    beat_ticks = 60.0 / bpm * tps

    delete_where(seq, marks, is_midi)       # MIDI note marks stay
    n = 0
    while True:
        tick = ref_tick + int(round(n * beat_ticks))   # from the reference each time: no drift
        if tick >= stop_tick:
            break
        bar, beat = divmod(n, beats_per_bar)
        fn = unreal.FrameNumber(tick)
        name = REF_LABEL if n == 0 else "%d.%d" % (bar + 1, beat + 1)
        idx = MSE.add_marked_frame_range_to_sequence(seq, fn, fn, TICKS, name)
        if n == 0:
            MSE.set_marked_frame_comment(seq, idx, "%s First beat, %g BPM" % (BEAT_TAG, bpm))
            MSE.set_marked_frame_color(seq, idx, REF_COLOR)
        else:
            MSE.set_marked_frame_comment(seq, idx, BEAT_TAG)
            if beat == 0:
                MSE.set_marked_frame_color(seq, idx, DOWNBEAT_COLOR)
        n += 1
    MSE.sort_marked_frames(seq)

    store_saved(seq, saved)
    set_meta(seq, META_BPM, "%g" % bpm)
    set_meta(seq, META_BPB, str(beats_per_bar))
    return n


def restore_marks(seq):
    """Remove the beat and MIDI marks and bring back the saved marks.
    Returns (generated marks removed, marks restored)."""
    marks = get_marks(seq)
    # If the generated FIRST_BEAT was dragged to re-sync, the user's FIRST_BEAT follows it
    gen_ref = [start_tick(m) for m in marks if is_beat(m) and label(m) == REF_LABEL]

    removed = delete_where(seq, marks, lambda m: not is_generated(m))

    present = {mark_key(m) for m in marks if not is_generated(m)}
    restored = 0
    for text in load_saved(seq):
        m = text_to_mark(text)
        key = mark_key(m)
        move_to = None
        if gen_ref and label(m) == REF_LABEL:
            move_to = (gen_ref[0], gen_ref[0] + (key[1] - key[0]))   # keep a range's length
            key = (move_to[0], move_to[1], key[2])
        if key not in present:               # e.g. Ctrl+Z already brought it back
            idx = MSE.add_marked_frame_to_sequence(seq, m, TICKS)
            if move_to:
                MSE.set_marked_frame_range(seq, idx, unreal.FrameNumber(move_to[0]),
                                           unreal.FrameNumber(move_to[1]), TICKS)
                MSE.sort_marked_frames(seq)
            present.add(key)
            restored += 1

    store_saved(seq, [])
    return removed, restored


def import_midi(seq, path):
    """Replace the MIDI marks with one mark range per note of the first MIDI
    track that has notes. MIDI time 0 lands on the first beat.
    Returns (notes placed, track info)."""
    from . import midi
    notes, info = midi.read_notes(path)

    marks = get_marks(seq)
    ref_tick, _ = find_reference(seq, marks)
    tps = ticks_per_sec(seq)
    delete_where(seq, marks, lambda m: not is_midi(m))

    for note in notes:
        start = unreal.FrameNumber(ref_tick + int(round(note["start"] * tps)))
        end = unreal.FrameNumber(ref_tick + int(round(note["end"] * tps)))
        idx = MSE.add_marked_frame_range_to_sequence(seq, start, end, TICKS, midi.note_name(note["pitch"]))
        MSE.set_marked_frame_comment(seq, idx, "%s ch %d vel %d" % (MIDI_TAG, note["channel"], note["velocity"]))
        MSE.set_marked_frame_color(seq, idx, MIDI_COLOR)
    MSE.sort_marked_frames(seq)

    set_meta(seq, META_MIDI, path)
    return len(notes), info

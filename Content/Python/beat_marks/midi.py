# Copyright (c) 2026 Beat Marks contributors. MIT License, see LICENSE.
"""
Minimal Standard MIDI File reader (no dependencies, no Unreal imports).

read_notes(path) returns the notes of the first track that has any, with
start/end in seconds from the start of the file. Tempo changes are honored
(in a type 1 file they live in the first track, which usually has no notes).
"""
import bisect
import struct

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_name(pitch):
    """60 -> 'C4' (middle C)."""
    return "%s%d" % (NOTE_NAMES[pitch % 12], pitch // 12 - 1)


def _varlen(data, pos):
    value = 0
    while True:
        b = data[pos]
        pos += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, pos


def _chunks(data):
    pos = 0
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        size = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        yield cid, data[pos + 8:pos + 8 + size]
        pos += 8 + size


def _events(track):
    """(abs_tick, status, meta_type, data) for every event in a track."""
    events = []
    pos, tick, running = 0, 0, None
    while pos < len(track):
        delta, pos = _varlen(track, pos)
        tick += delta
        status = track[pos]
        if status & 0x80:
            pos += 1
        elif running is None:
            raise ValueError("data byte without a status byte")
        else:
            status = running                      # running status
        if status == 0xFF:                        # meta event
            mtype = track[pos]
            length, pos = _varlen(track, pos + 1)
            events.append((tick, status, mtype, track[pos:pos + length]))
            pos += length
            if mtype == 0x2F:                     # end of track
                break
        elif status in (0xF0, 0xF7):              # sysex: skip
            length, pos = _varlen(track, pos)
            pos += length
        elif status < 0xF0:                       # channel message
            running = status
            n = 1 if (status & 0xF0) in (0xC0, 0xD0) else 2
            events.append((tick, status, None, track[pos:pos + n]))
            pos += n
        else:
            raise ValueError("unexpected status byte 0x%02X" % status)
    return events


class _Clock(object):
    """Converts MIDI ticks to seconds using the file's tempo map."""

    def __init__(self, division, tracks):
        if division < 0:                          # SMPTE: -fps in high byte, ticks/frame in low
            fps = -(division >> 8)
            fps = 29.97 if fps == 29 else float(fps)
            self.smpte_tps = fps * (division & 0xFF)
            return
        self.smpte_tps = None
        self.ppq = float(division)
        tempos = sorted((t, (d[0] << 16) | (d[1] << 8) | d[2])
                        for events in tracks for (t, s, m, d) in events
                        if s == 0xFF and m == 0x51 and len(d) >= 3)
        # segments: (start tick, seconds at start tick, microseconds per quarter note)
        self.ticks, self.segs = [0], [(0, 0.0, 500000)]   # default 120 BPM
        for t, us in tempos:
            t0, s0, us0 = self.segs[-1]
            sec = s0 + (t - t0) * us0 / 1e6 / self.ppq
            if t == t0:
                self.segs[-1] = (t0, s0, us)
            else:
                self.ticks.append(t)
                self.segs.append((t, sec, us))

    def seconds(self, tick):
        if self.smpte_tps:
            return tick / self.smpte_tps
        t0, s0, us = self.segs[bisect.bisect_right(self.ticks, tick) - 1]
        return s0 + (tick - t0) * us / 1e6 / self.ppq


def _track_notes(events):
    """(start_tick, end_tick, pitch, velocity, channel), paired first-in first-out."""
    held, notes = {}, []
    for tick, status, _, d in events:
        kind, ch = status & 0xF0, status & 0x0F
        if status == 0xFF or len(d) < 2:
            continue
        if kind == 0x90 and d[1] > 0:
            held.setdefault((ch, d[0]), []).append((tick, d[1]))
        elif kind == 0x80 or kind == 0x90:        # note off (or note on with velocity 0)
            stack = held.get((ch, d[0]))
            if stack:
                start, vel = stack.pop(0)
                notes.append((start, tick, d[0], vel, ch))
    last = events[-1][0] if events else 0
    for (ch, pitch), stack in held.items():      # never released: end at end of track
        notes.extend((start, last, pitch, vel, ch) for start, vel in stack)
    notes.sort()
    return notes


def _track_name(events):
    for _, s, m, d in events:
        if s == 0xFF and m == 0x03:
            return d.decode("latin-1").strip()
    return ""


def read_notes(path):
    """Returns (notes, info). notes: list of dicts with start/end (seconds),
    pitch, velocity, channel (1-16). info: track index, track name, track count."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        chunks = list(_chunks(data))
        if not chunks or chunks[0][0] != b"MThd":
            raise ValueError("not a MIDI file")
        _fmt, _ntrks, division = struct.unpack(">HHh", chunks[0][1][:6])
        tracks = [_events(body) for cid, body in chunks if cid == b"MTrk"]
    except (IndexError, struct.error):
        raise ValueError("the MIDI file looks damaged or incomplete")
    if not tracks:
        raise ValueError("the MIDI file has no tracks")

    for index, events in enumerate(tracks):
        notes = _track_notes(events)
        if notes:
            break
    else:
        raise ValueError("the MIDI file has no notes")

    clock = _Clock(division, tracks)
    out = [{"start": clock.seconds(s), "end": clock.seconds(e), "pitch": p, "velocity": v, "channel": c + 1}
           for s, e, p, v, c in notes]
    return out, {"track": index + 1, "name": _track_name(events), "tracks": len(tracks)}

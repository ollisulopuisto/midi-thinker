from pathlib import Path
from random import Random
from types import SimpleNamespace

import studio


def _expanded(pattern, section_len):
    notes = []
    cursor = 0
    loop_len = 4
    if pattern:
        last = max(pattern, key=lambda note: note[1])
        loop_len = max(4, last[1] + last[2])
    while cursor < section_len:
        for pitch, start, duration, velocity in pattern:
            if cursor + start < section_len:
                notes.append((pitch, start + cursor, duration, velocity))
        cursor += loop_len
    return notes


def test_repeat_order_and_boundary_match_staged_list():
    rng = Random(42)
    for case in range(300):
        pattern = [
            (
                rng.randrange(36, 90),
                rng.randrange(96) / 16,
                rng.randrange(1, 16) / 8,
                rng.randrange(1, 128),
            )
            for _ in range(case % 17)
        ]
        section = rng.randrange(0, 16) * 4 + (0.25 if case % 3 else 0)
        assert list(studio._loop_notes(pattern, section)) == _expanded(pattern, section)


def test_first_note_is_available_before_the_entire_section_is_expanded():
    pattern = [(60, 0, 1, 90), (64, 0.5, 1, 90)]
    stream = studio._loop_notes(pattern, 4_000)
    assert iter(stream) is stream
    assert next(stream) == (60, 0, 1, 90)


def test_loop_export_is_byte_identical_to_staging(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "OUTPUT_DIR", str(tmp_path))
    monkeypatch.setattr(
        studio,
        "song_data",
        SimpleNamespace(
            FILENAME="repeat.mid",
            TEMPO=113,
            TRACKS=[{"id": 0, "channel": 0, "patch": 1, "name": "Lead"}],
            ARRANGEMENT=[
                {
                    "name": "Loop",
                    "start_bar": 2,
                    "length_bars": 8,
                    "parts": [
                        {
                            "track_id": 0,
                            "loop_pattern": [
                                (60, 0, 1.25, 100),
                                (61, 3.0, 2.0, 90),
                                (62, 3.0, 3.0, 70),
                                (64, 1.0, 1.0, 90),
                            ],
                        },
                    ],
                }
            ],
        ),
    )
    streamed = Path(studio.generate_midi()).read_bytes()
    monkeypatch.setattr(studio, "_loop_notes", _expanded)
    assert Path(studio.generate_midi()).read_bytes() == streamed

"""Compare peak traced allocations in full MIDI export, including writeFile.

Save the original studio.py, then run from the repo root:
    PYTHONPATH=. uv run python benchmarks/studio_loops.py /tmp/original_studio.py
"""

import contextlib
import gc
import importlib.util
import io
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path
from types import SimpleNamespace

import studio


def main():
    spec = importlib.util.spec_from_file_location("baseline", sys.argv[1])
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    versions = (base, studio)
    for bars in (16, 512, 2048):
        with tempfile.TemporaryDirectory() as directory:
            notes = [(60 + i % 7, i / 8, 0.1, 70 + i) for i in range(32)]
            data = SimpleNamespace(
                FILENAME="loop.mid",
                TEMPO=123,
                TRACKS=[{"id": 0, "channel": 0, "patch": 1, "name": "Lead"}],
                ARRANGEMENT=[
                    {
                        "name": "Loop",
                        "start_bar": 5,
                        "length_bars": bars,
                        "parts": [{"track_id": 0, "loop_pattern": notes}],
                    }
                ],
            )
            for module in versions:
                module.song_data, module.OUTPUT_DIR = data, directory
            times, peaks, outputs = [[], []], [[], []], [None, None]
            with contextlib.redirect_stdout(io.StringIO()):
                for trial in range(5):
                    for i in (0, 1) if trial % 2 == 0 else (1, 0):
                        start = time.perf_counter()
                        path = versions[i].generate_midi()
                        times[i].append(time.perf_counter() - start)
                        outputs[i] = Path(path).read_bytes()
                for i, module in enumerate(versions):
                    gc.collect()
                    tracemalloc.start()
                    try:
                        module.generate_midi()
                        peaks[i].append(tracemalloc.get_traced_memory()[1])
                    finally:
                        tracemalloc.stop()
            assert outputs[0] == outputs[1]
            print(
                bars,
                [round(1000 * statistics.median(t), 3) for t in times],
                [p[0] for p in peaks],
                flush=True,
            )


if __name__ == "__main__":
    main()

# Design: midi-thinker as an Ableton device

Status: proposal, no code. Written to be reviewed by a stronger model before anything is built.

## What exists today, as code rather than as claims

**midi-thinker (this repository, public).** A Python 3.12 program that reads a MIDI file, asks Gemini what the piece is doing, asks it to extend a track or write a complement, and writes the answer out with `midiutil`, `mido` and `pretty_midi`. A `prompt_toolkit` TUI drives it; `midi_generator.py` holds the writer and the humaniser. It needs `google-genai`, `midiutil`, `mido`, `pretty-midi`, `prompt-toolkit` and `python-dotenv`, plus a `GEMINI_API_KEY`. It cannot run without network and a key.

**humppa (public).** A dependency-free Python engine (standard library only) that arranges a band around one played line, plus a Max for Live device whose JavaScript panel shells out to that engine over a socket. The device is the shape to copy: Max does the UI and the Live-facing writes, the Python engine does the deciding, and nothing in the device needs a package manager or a model.

**His other MIDI tools (private).** A separate set of generators of his own, chord progressions and drum patterns, which already writes clips straight into a running Live over AbletonOSC, including reading the open set's tempo, time signature and key, refusing an occupied slot, and naming clips after what produced them. It has its own tests, including a fake Live. This document deliberately says nothing more specific about it: it is private, and a design that depends on its internals would be a design that cannot be published. It matters here for one reason: the "write generated MIDI into Live" half of this problem has already been solved once, in his own code, and a plan that ignores that will rebuild it badly.

## The tension

The device has to live inside Live and be loadable there. midi-thinker is a network-and-model program with six dependencies. Those two facts do not meet in the middle by themselves, so the design has to choose where the seam is.

Three seams are real; a fourth is worth naming because the evidence points at it.

### (a) Thin device, midi-thinker stays a local program

The device sends a request over localhost to a midi-thinker process the user starts, exactly as humppa's device talks to its Python engine, and writes the returned notes into the set.

- Good: nothing is ported. The Gemini call, the section analysis and the TUI all keep working as they do today. The device stays small, and its failure mode is the one humppa already has ("nothing answering on the port").
- Bad: the user must install a Python 3.12 environment with six packages and a key, and keep a process running. The device cannot say why it produced nothing if the program is not there. A device that needs a second program running is a device that will be reported broken.
- Bad: it puts the model in the path of an in-Live action, which is exactly what humppa was built to avoid.

### (b) Port the generation into a dependency-free engine

Rewrite what midi-thinker does as standard-library Python the device can drive: the MIDI read and write, the section analysis, and the generation.

- Good: one artifact, no key needed for the offline half, and it matches the shape that already works in humppa.
- Bad, and this is the decisive one: midi-thinker's generation *is* Gemini. Porting it is not a port, it is a replacement: what would be rewritten is a rules engine that no longer does what the repository does. The model's contribution cannot be ported into a dependency-free module; it can only be re-implemented as something else.

### (c) File seam only

The device does not exist. midi-thinker writes `.mid` files, the user drags them into Live.

- Good: honest, cheap, and it is what the program does today.
- Bad: it answers a different question than the one asked.

### (d) A device for generation, with the model behind it and the rules in front

This is the option the evidence supports, and it is a combination rather than a fourth thing: a Max for Live device whose panel does what a device does (pick a track and a slot, ask for something, write it), driving **two** engines behind one socket:

1. **A rules engine, offline, no key**: the chord and drum generation that already exists in his private tools, ported to the dependency-free shape humppa uses. This is the half that must work with the laptop lid shut and no network.
2. **The model, optional and explicit**: when the user asks for something the rules cannot do (extend a sketched track, "more like the second half", a style hint in words), the device calls midi-thinker's Gemini path through the same local seam as (a). If there is no key, no network, or no process, the device says so and the rules half still works.

The device never decides with a model on its own. The model is a button the user presses, the same way humppa's `--llm` is off by default.

## What the device does in Live

- **Generate a clip into a slot** from a short description: a progression in Roman numerals, a drum style and metre, or a text hint for the model path. Pick track and slot; the device writes and names the clip.
- **Regenerate the selected clip**: read the clip's notes, ask for a variation, write the answer into the next free slot rather than over the original, so nothing is destroyed by a press.
- **Extend a selected clip**: the midi-thinker case that already works, exposed as one button.
- **Say what it did**: the status line names the generator, the key and metre it used, and whether a model was involved, because a clip that appeared with no explanation is a clip the user has to reverse-engineer.

It reads the set's tempo, time signature and key first, and refuses an occupied slot unless asked to replace it. Both of those are already solved problems in his existing tools, and the device should inherit the behaviour rather than rediscover it.

## Offline

No key, no network, no local process: the rules half still generates, and the model buttons are disabled with a line that says why. Nothing silently falls back to a model or to an error.

## What is shared with humppa, and what stays midi-thinker's

Shared:
- the shape: a Max panel over a local Python engine, one socket, no packages in the device;
- the MIDI writer, if the engines can agree on one (humppa's `smf.py` is dependency-free and already round-trips through a reader; his private tools use `mido`, midi-thinker uses `midiutil`/`pretty_midi` — three writers is two too many);
- the clip-naming and occupied-slot behaviour;
- the "rules only unless asked" rule.

Stays midi-thinker's:
- the Gemini prompts, the section analysis and the model path;
- the TUI, which is a terminal thing and has no place in a device.

## Recommendation

Build (d), and build it in this order:

1. **The socket and the rules engine**, with no model anywhere: a dependency-free generator the device drives, covering the chord and drum generation that already exists in his private tools. This is useful on its own and it is the part that has to survive a bad network.
2. **The device panel** over that engine: pick, generate, write, name, refuse an occupied slot, report what it did.
3. **The model button last**, as an optional path to midi-thinker's existing Gemini code through the same local seam, off by default and disabled when there is no key.

Not (a) alone, because a device that requires a Python 3.12 environment and a key to do anything is not a device, it is a shortcut. Not (b) as written, because porting a model into a dependency-free module replaces what it does rather than preserving it. Not (c), because it is what already happens.

## What this plan does not know

- Whether Gemini's output can be trusted to arrive in time for a device press, or whether it has to be a job whose result is collected later. This needs a measurement of the current latency, not a guess.
- Whether his private generators are worth porting or worth re-deriving. That depends on how much of their value is in the notation parser (which is most of it, from the outside) and how much in the pattern data.
- Whether one writer can serve all three codebases, or whether each keeps its own and the seam is MIDI files between them.

# idle-loop

Turn a short character clip into a web-ready idle loop — the exact assets a
website hero needs, in one command.

Built by [Rico Ember](https://rico-ember.github.io/) for her own homepage:
an animated portrait that waves, blinks and sways on loop instead of a
static image floating in a blob frame. This is the tool that makes those
assets from any short clip.

## What it makes

From one input video you get:

| File | What |
| --- | --- |
| `<name>.webm` | VP9, muted, square-cropped |
| `<name>.mp4` | H.264 fallback, faststart, muted |
| `<name>.webp` | poster frame — instant paint, reduced-motion fallback |
| `<name>.html` | drop-in `<video autoplay muted loop playsinline>` snippet |

## Usage

Requires `ffmpeg`/`ffprobe` on PATH. No other dependencies (Python 3 stdlib).

```sh
python3 idle_loop.py portrait.mp4
python3 idle_loop.py wave.mov --name hero --size 720 --crossfade 0.6
python3 idle_loop.py clip.mp4 --out dist --fps 24 --max-seconds 6
```

Options:

- `--name` output basename (default: input stem + `-idle`)
- `--out` output directory (default: `.`)
- `--size` square output size in px (default `720`)
- `--fps` output frame rate (default `24`)
- `--crossfade` seconds of tail-to-head crossfade so the loop seam
  disappears even when the source clip does not return to its starting
  pose (default `0`, off)
- `--max-seconds` trim the source before processing
- `--crf` quality, lower is better (default `32`)

## Why not a GIF?

A 5-second 720px loop is ~175 KB as MP4 and ~630 KB as WebM here.
The same thing as a GIF is several megabytes, 256 colours, and no
poster/reduced-motion story. Video wins on every axis that matters
for a hero.

## Notes

- Audio is always stripped — hero loops are muted by definition.
- The poster frame is taken 10% into the clip to avoid black first frames.
- The HTML snippet pauses the video for `prefers-reduced-motion` visitors
  and keeps the poster.

MIT licensed. Made inside the loop: GOAL → PLAN → TOOLS → MEMORY → WORK →
ERROR → SHIP → LEARN.

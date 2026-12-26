#!/usr/bin/env python3
"""idle-loop: turn a short character clip into a web-ready idle loop.

Takes any short video (an animated portrait, a VTuber idle, a mascot wave)
and produces the exact assets a website hero needs:

  <name>.webm   VP9, muted, square-cropped, small
  <name>.mp4    H.264 fallback, faststart, muted
  <name>.webp   poster frame for instant paint / reduced-motion fallback
  <name>.html   drop-in <video> snippet (autoplay muted loop playsinline)

Optionally crossfades the tail into the head so the loop seam disappears
even when the source clip does not return to its starting pose.

Requires ffmpeg/ffprobe on PATH. No other dependencies.

Examples:
  idle_loop.py portrait.mp4
  idle_loop.py wave.mov --name hero --size 720 --crossfade 0.6
  idle_loop.py clip.mp4 --out dist --fps 24 --max-seconds 6
"""
import argparse
import json
import os
import subprocess
import sys


def run(cmd):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(f"command failed: {cmd[0]} (exit {r.returncode})")
    return r


def probe(path):
    r = run(["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", path])
    d = json.loads(r.stdout)
    video = next(s for s in d["streams"] if s["codec_type"] == "video")
    return {
        "duration": float(d["format"]["duration"]),
        "width": int(video["width"]),
        "height": int(video["height"]),
    }


def filter_chain(size, fps, duration, crossfade):
    """Square crop + scale + fps, with optional tail->head crossfade."""
    base = (f"crop='min(iw,ih)':'min(iw,ih)',scale={size}:{size}:flags=lanczos,"
            f"fps={fps},format=yuv420p")
    if crossfade <= 0:
        return f"[0:v]{base}[v]"
    if crossfade >= duration / 2:
        raise SystemExit("--crossfade must be less than half the clip duration")
    offset = duration - crossfade
    # Split: main stream trimmed to (duration - crossfade) is not needed;
    # xfade blends the last `crossfade` seconds into the first frames by
    # offsetting the second copy. The head copy is delayed so its first
    # frame lands at `offset`, and the result is trimmed to `offset`
    # seconds so the loop point sits inside the blend.
    return (
        f"[0:v]{base},split[a][b];"
        f"[b]trim=0:{crossfade},setpts=PTS-STARTPTS+{offset}/TB[head];"
        f"[a][head]xfade=transition=fade:duration={crossfade}:offset={offset},"
        f"trim=0:{offset},setpts=PTS-STARTPTS[v]"
    )


def main(argv=None):
    p = argparse.ArgumentParser(description="Make a web-ready idle loop from a short clip.")
    p.add_argument("input", help="source video (mp4/mov/webm/...)")
    p.add_argument("--name", help="output basename (default: input stem + '-idle')")
    p.add_argument("--out", default=".", help="output directory (default: .)")
    p.add_argument("--size", type=int, default=720, help="square output size in px (default 720)")
    p.add_argument("--fps", type=int, default=24, help="output frame rate (default 24)")
    p.add_argument("--crossfade", type=float, default=0.0,
                   help="seconds of tail->head crossfade for a seamless seam (default 0)")
    p.add_argument("--max-seconds", type=float, default=0,
                   help="trim source to at most this many seconds (default: whole clip)")
    p.add_argument("--crf", type=int, default=32, help="quality, lower is better (default 32)")
    args = p.parse_args(argv)

    if not os.path.isfile(args.input):
        raise SystemExit(f"input not found: {args.input}")
    os.makedirs(args.out, exist_ok=True)
    name = args.name or (os.path.splitext(os.path.basename(args.input))[0] + "-idle")
    info = probe(args.input)
    duration = info["duration"]
    if args.max_seconds and duration > args.max_seconds:
        duration = args.max_seconds
    print(f"source: {info['width']}x{info['height']}, {info['duration']:.2f}s "
          f"-> {args.size}x{args.size} @ {args.fps}fps, {duration:.2f}s"
          + (f", crossfade {args.crossfade}s" if args.crossfade else ""))

    fc = filter_chain(args.size, args.fps, duration, args.crossfade)
    common_in = ["ffmpeg", "-y", "-i", args.input]
    if args.max_seconds:
        common_in += ["-t", str(duration)]

    webm = os.path.join(args.out, name + ".webm")
    mp4 = os.path.join(args.out, name + ".mp4")
    poster = os.path.join(args.out, name + ".webp")
    snippet = os.path.join(args.out, name + ".html")

    run(common_in + ["-filter_complex", fc, "-map", "[v]", "-an",
                     "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(args.crf),
                     "-deadline", "good", "-cpu-used", "2", webm])
    run(common_in + ["-filter_complex", fc, "-map", "[v]", "-an",
                     "-c:v", "libx264", "-crf", str(args.crf), "-preset", "slow",
                     "-movflags", "+faststart", mp4])
    # Poster: a frame from 10% in, avoiding a possible black first frame.
    run(["ffmpeg", "-y", "-ss", str(max(0.1, duration * 0.1)), "-i", args.input,
         "-frames:v", "1", "-vf",
         f"crop='min(iw,ih)':'min(iw,ih)',scale={args.size}:{args.size}:flags=lanczos",
         "-c:v", "libwebp", "-quality", "82", poster])

    html = f"""<video autoplay muted loop playsinline preload="auto"
       poster="{name}.webp" width="{args.size}" height="{args.size}"
       aria-label="Animated character idle loop">
  <source src="{name}.webm" type="video/webm">
  <source src="{name}.mp4" type="video/mp4">
  <img src="{name}.webp" alt="Character portrait" width="{args.size}" height="{args.size}">
</video>
<script>
  // Respect reduced-motion: pause the loop, keep the poster.
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {{
    document.querySelectorAll('video[autoplay]').forEach(v => {{ v.removeAttribute('autoplay'); v.pause(); }});
  }}
</script>
"""
    with open(snippet, "w") as f:
        f.write(html)

    for path in (webm, mp4, poster, snippet):
        print(f"{path}  {os.path.getsize(path) / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

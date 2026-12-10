"""Capture a real terminal run of the Sentinel agent and render the demo video.

  --capture  Runs `uv run pytest -q` and the live Portal command for real, timestamps every output
             line, and writes docs/live_run_capture.jsonl. Needs CORTENSOR_API_KEY. Slow (minutes).
  --render   Builds the scenes and renders docs/cortensor_live_demo.mp4. The tests, the offline demo and
             keygen, batch, verify and quorum are run for real at render time. The Portal run is replayed
             from the capture file and labeled as a replay on screen. Narration is spoken by kokoro-v1
             on the local router at :13305. The preflight only reads GET /api/v1/health. If kokoro-v1 is
             not already loaded it exits 1 and never asks the router to load or evict anything.
  --dry-run  Builds the same scenes and narration text with no TTS, no ffmpeg and no router call, and
             writes the stills as PNGs so they can be looked at.

Every terminal line on screen comes from a command run now or from the capture file.

Usage (Pillow ships with the project dependencies, nothing to install):
  uv run python scripts/record_live_demo.py --render
  uv run python scripts/record_live_demo.py --dry-run
  uv run python scripts/record_live_demo.py --capture --provider portal
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAPTURE = ROOT / "docs" / "live_run_capture.jsonl"
OUTPUT = ROOT / "docs" / "cortensor_live_demo.mp4"
ROUTER = "http://localhost:13305"
VOICE = "am_michael"
TTS_MODEL = "kokoro-v1"

W, H = 2560, 1440
FPS = 10
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_SIZE = 34
LINE_H = 42
COLS = 118
MARGIN = 48
BG = (18, 20, 24)
FG = (220, 223, 228)
PROMPT = (120, 200, 140)
DIM = (140, 146, 156)
HEAD = (130, 180, 255)
AMBER = (255, 190, 80)


def _load_env_file(env_path: Path) -> dict[str, str]:
    """Read key-value pairs from a dotenv file without echoing them."""
    parsed: dict[str, str] = {}
    if not env_path.exists():
        return parsed
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            parsed[key] = val
    return parsed


def _build_capture_spec(provider: str) -> tuple[dict[str, str], str, str, list[str]]:
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    secret_env = _load_env_file(ROOT / ".env")
    for k, v in secret_env.items():
        env.setdefault(k, v)

    if provider == "portal":
        if not env.get("CORTENSOR_API_KEY"):
            sys.exit(
                "CORTENSOR_API_KEY must be set in environment or .env for portal capture"
            )
        model = env.get("SENTINEL_MODEL", "").strip() or "oss-20b"
        base_url = env.get("SENTINEL_BASE_URL", "https://api.cortensor.app/v1")
        commands = [
            "uv run pytest -q",
            "uv run sentinel --live --provider portal",
        ]
    else:
        model = env.get("SENTINEL_MODEL", "").strip()
        if not model:
            sys.exit("set SENTINEL_MODEL first for local capture")
        base_url = env.get("SENTINEL_BASE_URL", "http://localhost:11434/v1")
        commands = [
            "uv run pytest -q",
            "uv run sentinel --live",
        ]
    return env, model, base_url, commands


def _redact_secret(text: str, secret: str | None) -> str:
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def capture(provider: str = "portal") -> None:
    env, model, base_url, commands = _build_capture_spec(provider)
    secret = env.get("CORTENSOR_API_KEY") if provider == "portal" else None
    explicit_model = os.getenv("SENTINEL_MODEL", "").strip()

    events: list[dict] = []
    exit_codes: list[int] = []
    t0 = time.perf_counter()

    for cmd in commands:
        if "--live" in cmd and explicit_model:
            shown = f"SENTINEL_MODEL={explicit_model} {cmd}"
        else:
            shown = cmd
        cmd_env = (
            env
            if "--live" in cmd
            else {k: v for k, v in env.items() if k != "CORTENSOR_API_KEY"}
        )
        events.append(
            {"t": round(time.perf_counter() - t0, 3), "kind": "cmd", "text": shown}
        )
        proc = subprocess.Popen(
            cmd.split(),
            cwd=ROOT,
            env=cmd_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            safe_line = _redact_secret(line.rstrip("\n"), secret)
            events.append(
                {
                    "t": round(time.perf_counter() - t0, 3),
                    "kind": "out",
                    "text": safe_line,
                }
            )
            print(safe_line, flush=True)
        rc = proc.wait()
        exit_codes.append(rc)
        events.append(
            {"t": round(time.perf_counter() - t0, 3), "kind": "exit", "text": str(rc)}
        )

    header = {
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "commands": commands,
        "exit_codes": exit_codes,
    }
    with CAPTURE.open("w", encoding="utf-8") as f:
        f.write(json.dumps({"header": header}) + "\n")
        for e in events:
            f.write(json.dumps(e) + "\n")
    print(f"\nwrote {CAPTURE} (exit_codes={exit_codes})")
    if any(rc != 0 for rc in exit_codes):
        sys.exit(1)


# ---------------------------------------------------------------------------
# Render preflight: read only.
# ---------------------------------------------------------------------------


def preflight() -> None:
    """Exit 1 unless kokoro-v1 is already loaded on the router. Sends one GET, never a load or unload."""
    try:
        with urllib.request.urlopen(f"{ROUTER}/api/v1/health", timeout=5) as resp:
            health = json.load(resp)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        sys.exit(
            f"preflight: cannot read {ROUTER}/api/v1/health ({exc}). Nothing was loaded. Render skipped."
        )
    loaded = [m.get("model_name") for m in health.get("all_models_loaded", [])]
    if TTS_MODEL not in loaded:
        sys.exit(
            f"preflight: {TTS_MODEL} is not loaded on {ROUTER} (loaded: {', '.join(map(str, loaded)) or 'none'}). "
            "The health endpoint does not report whether a load would be admitted, so I do not ask for one. "
            "Load it from a terminal tab, then run this again. Nothing was loaded or evicted."
        )
    print(f"preflight: {TTS_MODEL} is loaded on {ROUTER}", flush=True)


# ---------------------------------------------------------------------------
# Scenes. Each one is real terminal output plus the narration spoken over it.
# ---------------------------------------------------------------------------


def _run(
    argv: list[str],
    cwd: Path,
    shown: str,
    env: dict[str, str] | None = None,
    ok: bool = True,
) -> tuple[str, str, int]:
    """Run a command now. Returns (shown command, stdout, exit code). `ok` demands exit 0."""
    full_env = dict(os.environ, UV_OFFLINE="1", **(env or {}))
    full_env.pop("CORTENSOR_API_KEY", None)
    proc = subprocess.run(
        argv, cwd=cwd, env=full_env, capture_output=True, text=True, timeout=600
    )
    if ok and proc.returncode != 0:
        raise RuntimeError(f"{shown} exited {proc.returncode}: {proc.stderr[-400:]}")
    return shown, proc.stdout.rstrip("\n"), proc.returncode


def _sentinel(
    work: Path,
    shown: str,
    args: list[str],
    validator: str | None = None,
    ok: bool = True,
):
    env = {"CORTENSOR_VALIDATOR_ID": validator} if validator else None
    return _run(
        ["uv", "run", "--project", str(ROOT), "sentinel", *args], work, shown, env, ok
    )


def _replay_blocks() -> tuple[dict, list[list[dict]]]:
    """The captured Portal run, verbatim, split into one block per task."""
    rows = [
        json.loads(line) for line in CAPTURE.read_text(encoding="utf-8").splitlines()
    ]
    header, events = rows[0]["header"], rows[1:]
    start = next(
        i for i, e in enumerate(events) if e["kind"] == "cmd" and "--live" in e["text"]
    )
    lines = [e["text"] for e in events[start + 1 :] if e["kind"] == "out"]
    cut = [i for i, t in enumerate(lines) if t.startswith(">>> ")]
    return header, [lines[: cut[1]], lines[cut[1] :]]


def build_scenes() -> list[dict]:
    """Run the commands and return scenes: id, title, banner, blocks [(command, output)], narration."""
    work = Path(tempfile.mkdtemp(prefix="sentinel-video-"))
    (work / "examples").symlink_to(ROOT / "examples")
    tests = _run(["uv", "run", "pytest", "-q"], ROOT, "uv run pytest -q")
    passed = re.search(r"(\d+) passed", tests[1])
    assert passed and "failed" not in tests[1], tests[1][-300:]
    offline = _run(["uv", "run", "sentinel"], ROOT, "uv run sentinel")
    assert "CERTIFIED" in offline[1] and "REJECTED" in offline[1], offline[1]

    keys = [
        _sentinel(work, f"uv run sentinel keygen {n}.key", ["keygen", f"{n}.key"])
        for n in ("val-a", "val-b")
    ]
    trust = _run(
        ["bash", "-c", "cat val-a.key.pub val-b.key.pub > trusted.txt"],
        work,
        "cat val-a.key.pub val-b.key.pub > trusted.txt",
    )
    batches = [
        _sentinel(
            work,
            f"CORTENSOR_VALIDATOR_ID={n} uv run sentinel batch examples/tasks.jsonl --key {n}.key --out {n[-1]}.jsonl",
            [
                "batch",
                "examples/tasks.jsonl",
                "--key",
                f"{n}.key",
                "--out",
                f"{n[-1]}.jsonl",
            ],
            validator=n,
        )
        for n in ("val-a", "val-b")
    ]
    verify = _sentinel(
        work,
        "uv run sentinel verify a.jsonl --trusted trusted.txt",
        ["verify", "a.jsonl", "--trusted", "trusted.txt"],
    )
    quorum = _sentinel(
        work,
        "uv run sentinel quorum a.jsonl b.jsonl --trusted trusted.txt --min 2",
        ["quorum", "a.jsonl", "b.jsonl", "--trusted", "trusted.txt", "--min", "2"],
    )
    assert "all receipts verify" in verify[1] and "ACCEPT" in quorum[1], (
        verify,
        quorum,
    )
    copy = _run(["cp", "a.jsonl", "edited.jsonl"], work, "cp a.jsonl edited.jsonl")
    edit = _run(
        ["sed", "-i", "2s/REJECTED/CERTIFIED/", "edited.jsonl"],
        work,
        "sed -i '2s/REJECTED/CERTIFIED/' edited.jsonl",
    )
    bad = _sentinel(
        work,
        "uv run sentinel verify edited.jsonl --trusted trusted.txt",
        ["verify", "edited.jsonl", "--trusted", "trusted.txt"],
        ok=False,
    )
    assert bad[2] == 1 and "line 2  task-exploit-os  REFUSED" in bad[1], bad
    only_b = _run(
        ["bash", "-c", "cp val-b.key.pub only-b.txt"],
        work,
        "cp val-b.key.pub only-b.txt",
    )
    stranger = _sentinel(
        work,
        "uv run sentinel verify a.jsonl --trusted only-b.txt",
        ["verify", "a.jsonl", "--trusted", "only-b.txt"],
        ok=False,
    )
    assert stranger[2] == 1 and "REFUSED" in stranger[1], stranger

    header, (task_one, task_two) = _replay_blocks()
    day = header["recorded_at"][:10]
    banner = f"REPLAY of a live Portal run captured {day}. Not running now."
    replay_cmd = "uv run sentinel --live --provider portal"
    n = passed.group(1)

    return [
        {
            "id": "intro",
            "title": "Cortensor Task Sentinel",
            "banner": "",
            "blocks": [],
            "text": [
                "A code verification agent built with the OpenMinion 0.1 Python SDK.",
                "Cortensor Hackathon #5",
                "",
                "Shown live in this video: the tests, the offline demo, keygen, batch, verify and quorum.",
                f"Shown as a labeled replay: one real Cortensor Portal run ({header['model']}, captured {day}).",
                "",
                "github.com/manderson240/cortensor-subnet-validator",
            ],
            "narration": "This is Cortensor Task Sentinel. It checks code that miners submit before a validator records a result. "
            "In this video the tests, the offline demo and the receipts are run fresh. "
            f"The Portal model run is a replay of a capture from {day}, and I label it as one.",
        },
        {
            "id": "tests",
            "title": "The test suite, run now",
            "banner": "",
            "blocks": [tests],
            "narration": f"First the tests. {n} pass, with no network and no model.",
        },
        {
            "id": "offline",
            "title": "The offline demo, run now. No model, no key.",
            "banner": "",
            "blocks": [offline],
            "narration": "The offline demo runs the deterministic path. It certifies the honest function and rejects the one that imports os.",
        },
        {
            "id": "keys",
            "title": "Each validator makes its own ed25519 key, then signs receipts. Run now.",
            "banner": "",
            "blocks": [*keys, trust, *batches],
            "narration": "Each validator makes its own ed25519 key pair. The private key never leaves the validator, so a verifier cannot forge a receipt. "
            "Batch checks four tasks and signs one receipt for each, with the validator's public key inside.",
        },
        {
            "id": "verify",
            "title": "Verify and quorum against a trusted key file. Run now.",
            "banner": "",
            "blocks": [verify, quorum],
            "narration": "Verify and quorum only trust the public keys in a file the verifier chose. "
            "Both validators agree, so the honest task is accepted and the others are rejected.",
        },
        {
            "id": "tamper",
            "title": "An edited receipt and an untrusted key are both refused. Run now.",
            "banner": "",
            "blocks": [copy, edit, bad, only_b, stranger],
            "narration": "If I flip one outcome, the signature no longer matches and verify refuses that line. "
            "If the file of trusted keys does not list a validator, its receipts are refused too, even though the signatures are good.",
        },
        {
            "id": "replay1",
            "title": "Live Portal run, task 1 of 2",
            "banner": banner,
            "blocks": [(replay_cmd, "\n".join(task_one))],
            "narration": "Now the replay. This is the captured run against Cortensor Portal. The agent audits the honest function, runs the test and signs the result. "
            "It took over ten minutes per task on the decentralized router, and the verdict is computed from the tool results.",
        },
        {
            "id": "replay2",
            "title": "Live Portal run, task 2 of 2",
            "banner": banner,
            "blocks": [(replay_cmd, "\n".join(task_two))],
            "narration": "In the second task the audit blocks the import of os, so the exploit is rejected. "
            "To run this live yourself, set CORTENSOR_API_KEY and run uv run sentinel with live and provider portal.",
        },
    ]


# ---------------------------------------------------------------------------
# Frames and audio.
# ---------------------------------------------------------------------------


def _scene_lines(scene: dict) -> list[tuple[str, tuple[int, int, int]]]:
    lines: list[tuple[str, tuple[int, int, int]]] = []
    for text in scene.get("text", []):
        lines.append((text, FG))
    for cmd, out, *_ in scene["blocks"]:
        for chunk in textwrap.wrap("$ " + cmd, COLS, subsequent_indent="    ") or [""]:
            lines.append((chunk, PROMPT))
        for raw in out.split("\n") if out else []:
            for chunk in textwrap.wrap(
                raw, COLS, drop_whitespace=False, replace_whitespace=False
            ) or [""]:
                lines.append((chunk, FG))
    return lines


def draw_scene(scene: dict, path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(FONT, FONT_SIZE)
    small = ImageFont.truetype(FONT, 28)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((MARGIN, MARGIN), scene["title"], font=font, fill=HEAD)
    top = MARGIN + LINE_H + (LINE_H if scene["banner"] else 0) + 12
    if scene["banner"]:
        d.text((MARGIN, MARGIN + LINE_H), scene["banner"], font=font, fill=AMBER)
    lines = _scene_lines(scene)
    rows = (H - top - MARGIN - 50) // LINE_H
    if len(lines) > rows:
        raise RuntimeError(
            f"scene {scene['id']} has {len(lines)} lines, only {rows} fit"
        )
    for i, (text, color) in enumerate(lines):
        d.text((MARGIN, top + i * LINE_H), text, font=font, fill=color)
    footer = (
        "replay of a captured run, not live"
        if scene["banner"]
        else "commands run at render time"
    )
    d.text(
        (MARGIN, H - MARGIN - 28),
        f"Cortensor Task Sentinel   {footer}",
        font=small,
        fill=AMBER if scene["banner"] else DIM,
    )
    img.save(path)


def _kokoro(sentence: str, wav: Path) -> None:
    """One sentence to a wav through the router. A 503 means a model swap is under way, wait it out, bounded."""
    body = json.dumps(
        {
            "model": TTS_MODEL,
            "input": sentence,
            "voice": VOICE,
            "response_format": "wav",
        }
    ).encode()
    req = urllib.request.Request(
        f"{ROUTER}/api/v1/audio/speech",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    raw = wav.with_suffix(".raw")
    for attempt in range(8):
        try:
            raw.write_bytes(urllib.request.urlopen(req, timeout=300).read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 503 or attempt == 7:
                raise
            print(f"router busy (503), retry {attempt + 1} in 15 s", file=sys.stderr)
            time.sleep(15)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw), "-ar", "48000", "-ac", "1", str(wav)],
        check=True,
        capture_output=True,
    )
    if _duration(wav) < max(0.6, 0.15 * len(sentence.split())):
        raise RuntimeError(f"near-silent clip for: {sentence[:60]}")


def _duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(path),
        ],
        text=True,
    )
    return float(out.strip())


def _narrate(text: str, out: Path, work: Path) -> None:
    sentences = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()
    ]
    wavs = []
    for i, sentence in enumerate(sentences):
        wav = work / f"{out.stem}_{i}.wav"
        _kokoro(sentence, wav)
        wavs.append(wav)
    lst = work / f"{out.stem}.txt"
    lst.write_text("".join(f"file '{w}'\n" for w in wavs))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lst),
            "-af",
            "apad=pad_dur=0.8",
            str(out),
        ],
        check=True,
        capture_output=True,
    )


def dry_run() -> None:
    scenes = build_scenes()
    out_dir = Path(tempfile.mkdtemp(prefix="sentinel-stills-"))
    words = 0
    for scene in scenes:
        draw_scene(scene, out_dir / f"{scene['id']}.png")
        n = len(scene["narration"].split())
        words += n
        print(f"[{scene['id']}] {n} words: {scene['narration']}")
    print(
        f"{len(scenes)} scenes, {words} words, about {words / 2.6 + len(scenes):.0f} s at 2.6 words a second (an estimate, not a measurement)"
    )
    print(f"stills written to {out_dir}")


def render() -> None:
    preflight()
    scenes = build_scenes()
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        parts = []
        for scene in scenes:
            png, wav, mp4 = (
                work / f"{scene['id']}.png",
                work / f"{scene['id']}.wav",
                work / f"{scene['id']}.mp4",
            )
            draw_scene(scene, png)
            _narrate(scene["narration"], wav, work)
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-loop",
                    "1",
                    "-framerate",
                    str(FPS),
                    "-i",
                    str(png),
                    "-i",
                    str(wav),
                    "-c:v",
                    "libx264",
                    "-tune",
                    "stillimage",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    "-shortest",
                    str(mp4),
                ],
                check=True,
                capture_output=True,
            )
            parts.append(mp4)
        lst = work / "all.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(lst),
                "-c",
                "copy",
                str(OUTPUT),
            ],
            check=True,
            capture_output=True,
        )
    print(f"wrote {OUTPUT} ({_duration(OUTPUT):.1f} s)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Capture and render the Sentinel demo video"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--capture",
        action="store_true",
        help="record a real run into docs/live_run_capture.jsonl",
    )
    mode.add_argument(
        "--render",
        action="store_true",
        help="render docs/cortensor_live_demo.mp4 (needs kokoro-v1 loaded)",
    )
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="build scenes and narration, write stills, no TTS",
    )
    parser.add_argument(
        "--provider",
        choices=["local", "portal"],
        default="portal",
        help="for --capture",
    )
    args = parser.parse_args()
    if args.capture:
        capture(provider=args.provider)
    elif args.render:
        render()
    else:
        dry_run()


if __name__ == "__main__":
    main()

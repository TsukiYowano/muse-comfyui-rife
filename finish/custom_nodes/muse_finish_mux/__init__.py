"""Muse Finish Mux — ComfyUI custom node.

Muxes a finished video with voice + SE following the proven local recipe:
  * The voice is NEVER cut. The video side is loop-extended (whole cycles)
    or trimmed so its length matches the voice.
  * SE sits in the centre at -14 dB (relative to the source file level),
    trimmed to its first audible hit and looped to cover the full length.
    Multiple SEs can be layered: the "se" input accepts a single name, a
    comma-separated list of names, or a list; each SE is trimmed/looped
    the same way and added at -14 dB (simple addition, no dynamics).
  * Each voice is gain-adjusted so its peak lands at -4 dBFS.
  * Pair mode: voice 1 -> left channel, voice 2 -> right channel delayed
    +0.7 s, SE centred. Mixing is simple addition (amerge + pan), NOT amix
    (ffmpeg's amix attenuates ~-2.9 dB even with normalize=0).
  * No dynamics processing.

Inputs are filenames inside ComfyUI's input directory (uploaded with the
job), or paths relative to the network-volume root when they contain "/".
SE files are read from the network volume: muse-assets/se/ (override with
the MUSE_SE_DIR environment variable).

The finished mp4 is written to ComfyUI's output directory and reported as
an "images" UI output, so worker-comfyui returns it as base64 like any
other output file.
"""

import math
import os
import subprocess
import time

try:
    import folder_paths
except Exception:  # local unit testing outside ComfyUI
    folder_paths = None

VOLUME_ROOT = os.environ.get("MUSE_VOLUME_ROOT", "/runpod-volume")
SE_DIR = os.environ.get("MUSE_SE_DIR", os.path.join(VOLUME_ROOT, "muse-assets", "se"))

SE_FILES = {
    "none": None,
    "piston_slow": "piston_slow.wav",
    "handjob_wet3": "handjob_wet3.wav",
    "handjob_wet2": "handjob_wet2.wav",
    "fellatio_031": "fellatio_031.wav",
    "wet_squelch": "wet_squelch.mp3",
    "fellatio_saliva": "fellatio_saliva.mp3",
    "fellatio_wet": "fellatio_wet.mp3",
    "skin_slap": "skin_slap.mp3",
}

VOICE_PEAK_DB = -4.0
SE_GAIN_DB = -14.0
PAIR_RIGHT_DELAY_MS = 700
SAMPLE_RATE = 48000


def _input_dir():
    if folder_paths is not None:
        return folder_paths.get_input_directory()
    return os.environ.get("MUSE_INPUT_DIR", ".")


def _output_dir():
    if folder_paths is not None:
        return folder_paths.get_output_directory()
    return os.environ.get("MUSE_OUTPUT_DIR", ".")


def _resolve_media(name):
    """Resolve a job-supplied media filename to an absolute path."""
    if not name:
        return None
    if os.path.isabs(name):
        return name
    if "/" in name:  # relative to the network-volume root
        return os.path.join(VOLUME_ROOT, name)
    return os.path.join(_input_dir(), name)


def _probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True)
    return float(out.stdout.strip())


def _probe_channels(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=channels", "-of", "csv=p=0", path],
        capture_output=True, text=True)
    txt = out.stdout.strip()
    if txt:
        # ffprobe csv output may carry trailing separators (e.g. "2,")
        txt = txt.splitlines()[0].split(",")[0].strip()
    return int(txt) if txt else 1


def _peak_db(path):
    """Peak level of the first audio stream in dBFS (max_volume)."""
    out = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect",
         "-f", "null", "-"],
        capture_output=True, text=True)
    for line in out.stderr.splitlines():
        if "max_volume:" in line:
            txt = line.split("max_volume:")[1].strip().split()[0]
            return float(txt)
    return 0.0


def _first_hit(path, threshold_db=-50.0):
    """Offset (seconds) of the first audible moment; SE files may open
    with ~2 s of near-silence and must be audible from the first moment."""
    out = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", path,
         "-af", f"silencedetect=noise={threshold_db}dB:d=0.1",
         "-f", "null", "-"],
        capture_output=True, text=True)
    for line in out.stderr.splitlines():
        if "silence_start:" in line:
            try:
                start = float(line.split("silence_start:")[1].strip().split()[0])
            except Exception:
                return 0.0
            # Only trim when the file actually opens with silence.
            return start if start < 0.05 else 0.0
        if "silence_end:" in line:
            return 0.0
    return 0.0


def _to_stereo(chain_in, label, path, gain_db, pan_expr=None, delay_ms=0):
    """Build filter steps turning an audio input into a gained stereo
    stream labelled [label]. Returns filter string."""
    steps = [f"{chain_in}aresample={SAMPLE_RATE}"]
    if _probe_channels(path) < 2:
        steps.append("pan=stereo|c0=c0|c1=c0")
    if delay_ms:
        steps.append(f"adelay={delay_ms}|{delay_ms}")
    steps.append(f"volume={gain_db:.2f}dB")
    if pan_expr:
        steps.append(f"pan=stereo|{pan_expr}")
    steps.append("aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo")
    return ",".join(steps) + f"[{label}]"


def _parse_se_paths(se_value):
    """Normalise the node's "se" input to a list of SE file paths.

    Accepts: "" / "none" (no SE), a single SE name ("piston_slow"), a
    comma-separated string ("piston_slow,wet_squelch"), or a list of
    names. Names are SE_FILES keys; a bare filename from SE_FILES values
    (e.g. "piston_slow.wav") is also accepted. Duplicates are dropped,
    order preserved. Raises RuntimeError on unknown names or files.
    """
    if se_value is None:
        return []
    if isinstance(se_value, (list, tuple)):
        paths = []
        for v in se_value:
            paths.extend(_parse_se_paths(v))
        return list(dict.fromkeys(paths))
    paths = []
    seen = set()
    for name in str(se_value).split(","):
        name = name.strip()
        if not name or name.lower() == "none":
            continue
        fname = SE_FILES.get(name)
        if fname is None and name in SE_FILES.values():
            fname = name
        if fname is None:
            raise RuntimeError(
                f"unknown SE '{name}' (known: {', '.join(sorted(SE_FILES))})")
        if fname in seen:
            continue
        seen.add(fname)
        p = os.path.join(SE_DIR, fname)
        if not os.path.exists(p):
            raise RuntimeError(f"SE file not found on volume: {p}")
        paths.append(p)
    return paths


def run_mux(video_path, voice_path, voice2_path, se_paths, mode, out_path):
    """Execute the mux. Returns out_path. Raises RuntimeError on failure."""
    vd = _probe_duration(video_path)
    v1d = _probe_duration(voice_path) if voice_path else 0.0
    v2d = _probe_duration(voice2_path) if voice2_path else 0.0
    pair = (mode == "pair") or (mode == "auto" and bool(voice2_path))

    if pair and voice2_path:
        target = max(v1d, v2d + PAIR_RIGHT_DELAY_MS / 1000.0)
    elif voice_path:
        target = v1d
    else:
        target = vd
    if target <= 0:
        target = vd

    loops = 0
    if target > vd + 0.02:
        loops = int(math.ceil(target / vd)) - 1

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if loops:
        cmd += ["-stream_loop", str(loops)]
    cmd += ["-i", video_path]

    inputs = []  # (index, path, label, gain_db, pan_expr, delay_ms)
    next_idx = 1
    if voice_path:
        cmd += ["-i", voice_path]
        gain = VOICE_PEAK_DB - _peak_db(voice_path)
        if pair:
            inputs.append((next_idx, voice_path, "vl", gain, "c0=c0|c1=0*c0", 0))
        else:
            inputs.append((next_idx, voice_path, "vm", gain, None, 0))
        next_idx += 1
    if pair and voice2_path:
        cmd += ["-i", voice2_path]
        gain = VOICE_PEAK_DB - _peak_db(voice2_path)
        inputs.append((next_idx, voice2_path, "vr", gain, "c0=0*c0|c1=c0",
                       PAIR_RIGHT_DELAY_MS))
        next_idx += 1
    se_inputs = []  # (ffmpeg input index, path), one per SE, each looped
    for p in se_paths:
        cmd += ["-stream_loop", "-1", "-i", p]
        se_inputs.append((next_idx, p))
        next_idx += 1

    filters = []
    labels = []
    for idx, path, label, gain, pan_expr, delay in inputs:
        filters.append(_to_stereo(f"[{idx}:a]", label, path, gain, pan_expr, delay))
        labels.append(label)
    for i, (idx, p) in enumerate(se_inputs):
        label = f"se{i}"
        skip = _first_hit(p)
        steps = [f"[{idx}:a]aresample={SAMPLE_RATE}"]
        if _probe_channels(p) < 2:
            steps.append("pan=stereo|c0=c0|c1=c0")
        if skip > 0.05:
            steps.append(f"atrim=start={skip:.3f},asetpts=PTS-STARTPTS")
        steps.append(f"volume={SE_GAIN_DB:.2f}dB")
        steps.append("aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo")
        filters.append(",".join(steps) + f"[{label}]")
        labels.append(label)

    if labels:
        if len(labels) == 1:
            filters.append(f"[{labels[0]}]anull[aout]")
        else:
            merge_in = "".join(f"[{l}]" for l in labels)
            n = len(labels)
            # amerge stacks channels; pan sums them back to stereo (simple
            # addition, matching the proven local mux behaviour).
            left = "+".join(f"c{2*i}" for i in range(n))
            right = "+".join(f"c{2*i+1}" for i in range(n))
            filters.append(
                f"{merge_in}amerge=inputs={n},pan=stereo|c0={left}|c1={right}[aout]")
        cmd += ["-filter_complex", ";".join(filters),
                "-map", "0:v:0", "-map", "[aout]"]
    else:
        cmd += ["-map", "0:v:0", "-an"]

    if loops or (voice_path and target < vd - 0.02):
        cmd += ["-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
                "-preset", "medium"]
    else:
        cmd += ["-c:v", "copy"]
    if labels:
        cmd += ["-c:a", "aac", "-b:a", "160k", "-ar", str(SAMPLE_RATE)]
    cmd += ["-t", f"{target:.3f}", "-movflags", "+faststart", out_path]

    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-1500:]}")
    return out_path


class MuseFinishMux:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video_file": ("STRING", {"default": "input.mp4"}),
                "voice_file": ("STRING", {"default": ""}),
                "voice2_file": ("STRING", {"default": ""}),
                "se": ("STRING", {"default": "",
                                  "placeholder": "piston_slow,wet_squelch"}),
                "mode": (["auto", "solo", "pair"], {"default": "auto"}),
                "output_prefix": ("STRING", {"default": "muse_finish"}),
            }
        }

    RETURN_TYPES = ()
    FUNCTION = "mux"
    OUTPUT_NODE = True
    CATEGORY = "muse/finish"

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def mux(self, video_file, voice_file, voice2_file, se, mode, output_prefix):
        video_path = _resolve_media(video_file)
        if not video_path or not os.path.exists(video_path):
            raise RuntimeError(f"video file not found: {video_file}")
        voice_path = _resolve_media(voice_file) if voice_file else None
        voice2_path = _resolve_media(voice2_file) if voice2_file else None
        for p, n in ((voice_path, voice_file), (voice2_path, voice2_file)):
            if p and not os.path.exists(p):
                raise RuntimeError(f"audio file not found: {n}")
        se_paths = _parse_se_paths(se)

        out_dir = _output_dir()
        os.makedirs(out_dir, exist_ok=True)
        out_name = f"{output_prefix}_{int(time.time())}.mp4"
        out_path = os.path.join(out_dir, out_name)
        run_mux(video_path, voice_path, voice2_path, se_paths, mode, out_path)
        return {"ui": {"images": [
            {"filename": out_name, "subfolder": "", "type": "output"}]}}


NODE_CLASS_MAPPINGS = {"MuseFinishMux": MuseFinishMux}
NODE_DISPLAY_NAME_MAPPINGS = {"MuseFinishMux": "Muse Finish Mux (voice + SE)"}

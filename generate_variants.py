import argparse
import hashlib
import json
import random
import shutil
import subprocess
from pathlib import Path
from typing import Set, Dict, Any

def run(cmd: list[str], capture: bool = False) -> str:
    """Run command and optionally capture output."""
    if capture:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"Command failed:\n{' '.join(cmd)}\n\nSTDERR:\n{p.stderr}")
        return p.stdout
    else:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"Command failed:\n{' '.join(cmd)}\n\nSTDERR:\n{p.stderr}")
        return ""

def ffmpeg_exists() -> bool:
    return shutil.which("ffmpeg") is not None

def calculate_video_hash(video_path: Path) -> str:
    """Calculate SHA256 hash of video file."""
    sha256_hash = hashlib.sha256()
    with open(video_path, "rb") as f:
        for byte_block in iter(lambda: f.read(8192), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def get_video_info(video_path: Path) -> Dict[str, Any]:
    """Get video metadata using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,duration",
        "-of", "json",
        str(video_path)
    ]
    output = run(cmd, capture=True)
    data = json.loads(output)
    stream = data['streams'][0]

    # Parse frame rate
    fps_parts = stream['r_frame_rate'].split('/')
    fps = float(fps_parts[0]) / float(fps_parts[1]) if len(fps_parts) == 2 else float(fps_parts[0])

    return {
        'width': int(stream['width']),
        'height': int(stream['height']),
        'fps': fps,
        'duration': float(stream.get('duration', 0))
    }

def build_advanced_filter(seed: int, video_info: Dict[str, Any]) -> tuple[str, str, Dict[str, Any]]:
    """
    Build advanced filter with multiple randomization techniques.
    Returns:
      - video filtergraph (string)
      - audio filtergraph (string)
      - encoding parameters (dict)
    """
    rng = random.Random(seed)

    width = video_info['width']
    height = video_info['height']

    # === VIDEO FILTER TECHNIQUES ===

    # 1. Subtle geometry changes (crop + scale back)
    crop_left = rng.randint(0, 16)
    crop_right = rng.randint(0, 16)
    crop_top = rng.randint(0, 16)
    crop_bottom = rng.randint(0, 16)

    cropped_w = width - crop_left - crop_right
    cropped_h = height - crop_top - crop_bottom

    # 2. Micro zoom (1.000 - 1.04x) and pan
    zoom = 1.0 + rng.uniform(0.0, 0.04)
    pan_x = rng.uniform(-0.01, 0.01)  # percentage
    pan_y = rng.uniform(-0.01, 0.01)

    # 3. Film grain / noise (temporal and spatial)
    noise_strength = rng.uniform(1.0, 8.0)
    noise_flags = rng.choice(['t', 'a', 't+u', 'a+u'])  # temporal, all, temporal+uniform, all+uniform

    # 4. Color adjustments (very subtle to maintain quality)
    brightness = rng.uniform(-0.03, 0.03)
    contrast = rng.uniform(0.97, 1.04)
    saturation = rng.uniform(0.96, 1.06)
    gamma = rng.uniform(0.98, 1.02)
    gamma_r = gamma + rng.uniform(-0.01, 0.01)
    gamma_g = gamma + rng.uniform(-0.01, 0.01)
    gamma_b = gamma + rng.uniform(-0.01, 0.01)

    # 5. Hue shift (very small)
    hue_shift = rng.uniform(-5, 5)  # degrees

    # 6. Sharpening/blurring
    if rng.random() < 0.5:
        # Sharpen
        sharpen_luma = rng.uniform(0.1, 0.5)
        sharpen_chroma = rng.uniform(0.0, 0.2)
        sharp_filter = f"unsharp=5:5:{sharpen_luma}:5:5:{sharpen_chroma}"
    else:
        # Slight blur (rare)
        blur_amount = rng.uniform(0.3, 0.8)
        sharp_filter = f"unsharp=5:5:-{blur_amount}:5:5:0.0"

    # 7. FPS variation (micro adjustments)
    fps_multiplier = rng.choice([1.0, 0.999, 1.001, 0.9995, 1.0005])
    target_fps = video_info['fps'] * fps_multiplier

    # 8. Add very subtle edge enhancement or glow
    if rng.random() < 0.3:
        edge_enhance = f",edgedetect=low=0.1:high=0.2:mode=wires,negate,format=yuv420p[edges];[edges][in]blend=all_mode=overlay:all_opacity={rng.uniform(0.01, 0.05)}"
    else:
        edge_enhance = ""

    # Build video filtergraph
    # Note: We preserve aspect ratio by scaling to exact dimensions
    vfilter = (
        f"crop={cropped_w}:{cropped_h}:{crop_left}:{crop_top},"
        f"scale={width}:{height}:flags=lanczos,"
        f"zoompan=z='{zoom}':x='{pan_x}*iw':y='{pan_y}*ih':d=1:s={width}x{height}:fps={target_fps},"
        f"noise=alls={noise_strength}:allf={noise_flags},"
        f"eq=brightness={brightness}:contrast={contrast}:saturation={saturation}:"
        f"gamma={gamma}:gamma_r={gamma_r}:gamma_g={gamma_g}:gamma_b={gamma_b},"
        f"hue=h={hue_shift},"
        f"{sharp_filter},"
        f"format=yuv420p"
    )

    # === AUDIO FILTER TECHNIQUES ===

    # 1. Audio shift (0-500ms delay)
    audio_delay_ms = rng.randint(0, 500)

    # 2. Volume adjustment (-2 to +2 dB)
    volume_db = rng.uniform(-2.0, 2.0)

    # 3. Subtle EQ adjustments
    bass_freq = rng.randint(80, 120)
    bass_gain = rng.uniform(-1.5, 1.5)
    treble_freq = rng.randint(8000, 12000)
    treble_gain = rng.uniform(-1.5, 1.5)

    # 4. Add very subtle audio noise (rare)
    if rng.random() < 0.2:
        audio_noise = f",anoisesrc=d={video_info['duration']}:a=0.0001[noise];[noise][a]amix=inputs=2:duration=shortest:weights=1 {rng.uniform(0.001, 0.003)}"
    else:
        audio_noise = ""

    # 5. Slight tempo change (very subtle, 0.995-1.005x)
    tempo_change = rng.uniform(0.995, 1.005)

    afilter = (
        f"adelay={audio_delay_ms}|{audio_delay_ms},"
        f"volume={volume_db}dB,"
        f"equalizer=f={bass_freq}:t=q:w=1:g={bass_gain},"
        f"equalizer=f={treble_freq}:t=q:w=1:g={treble_gain},"
        f"atempo={tempo_change}"
    )

    # === ENCODING PARAMETERS (randomized) ===

    # 1. CRF variation (±2 from base)
    crf_variation = rng.randint(-2, 2)

    # 2. GOP size variation
    gop_size = rng.choice([48, 50, 60, 72, 90, 120])

    # 3. B-frames
    bframes = rng.choice([0, 2, 3, 4])

    # 4. Motion estimation method
    me_method = rng.choice(['hex', 'umh', 'dia'])

    # 5. Subpixel motion estimation
    subme = rng.choice([6, 7, 8])

    # 6. Reference frames
    ref_frames = rng.choice([2, 3, 4])

    # 7. Rate control lookahead
    rc_lookahead = rng.choice([20, 30, 40, 50])

    # 8. Trellis
    trellis = rng.choice([0, 1, 2])

    # 9. Deblocking filter
    deblock = f"{rng.randint(-2, 2)}:{rng.randint(-2, 2)}"

    # 10. Audio bitrate variation
    audio_bitrate = rng.choice(['192k', '224k', '256k', '320k'])

    encoding_params = {
        'crf_variation': crf_variation,
        'gop': gop_size,
        'bframes': bframes,
        'me_method': me_method,
        'subme': subme,
        'ref': ref_frames,
        'rc_lookahead': rc_lookahead,
        'trellis': trellis,
        'deblock': deblock,
        'audio_bitrate': audio_bitrate,
        'target_fps': target_fps
    }

    return vfilter, afilter, encoding_params

def make_variant(input_path: Path, output_path: Path, seed: int, base_crf: int, preset: str) -> Dict[str, Any]:
    """Create a video variant with unique hash."""
    # Get video info
    video_info = get_video_info(input_path)

    # Build filters and encoding params
    vfilter, afilter, enc_params = build_advanced_filter(seed, video_info)

    # Calculate actual CRF
    actual_crf = max(15, min(23, base_crf + enc_params['crf_variation']))

    # Build ffmpeg command
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(input_path),
        "-filter_complex", f"[0:v]{vfilter}[v];[0:a]{afilter}[a]",
        "-map", "[v]",
        "-map", "[a]",
        # Video encoding
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", str(actual_crf),
        "-pix_fmt", "yuv420p",
        # x264 advanced params
        "-g", str(enc_params['gop']),
        "-keyint_min", str(enc_params['gop'] // 2),
        "-bf", str(enc_params['bframes']),
        "-me_method", enc_params['me_method'],
        "-subq", str(enc_params['subme']),
        "-refs", str(enc_params['ref']),
        "-rc-lookahead", str(enc_params['rc_lookahead']),
        "-trellis", str(enc_params['trellis']),
        "-deblock", enc_params['deblock'],
        "-sc_threshold", "40",
        # Audio encoding
        "-c:a", "aac",
        "-b:a", enc_params['audio_bitrate'],
        "-ar", "48000",
        # Metadata (randomize creation time)
        "-metadata", f"creation_time={2020 + seed % 5}-{1 + seed % 12:02d}-{1 + seed % 28:02d}T{seed % 24:02d}:{seed % 60:02d}:{seed % 60:02d}.000000Z",
        # Fast start
        "-movflags", "+faststart",
        str(output_path)
    ]

    run(cmd)

    # Calculate hash
    video_hash = calculate_video_hash(output_path)

    return {
        'path': str(output_path),
        'hash': video_hash,
        'seed': seed,
        'crf': actual_crf,
        'params': enc_params
    }

def main():
    parser = argparse.ArgumentParser(
        description="Generate unique video variants with different hashes (bypasses duplicate detection)."
    )
    parser.add_argument("input", help="Path to input video file")
    parser.add_argument("-n", "--num", type=int, default=100, help="Number of variants to generate (default: 100)")
    parser.add_argument("-o", "--outdir", default="variants_out", help="Output directory (default: variants_out)")
    parser.add_argument("--crf", type=int, default=18, help="Base x264 CRF value (default: 18, lower=better quality)")
    parser.add_argument("--preset", default="medium", help="x264 preset: ultrafast, fast, medium, slow, slower (default: medium)")
    parser.add_argument("--seed", type=int, default=42, help="Base random seed (default: 42)")
    parser.add_argument("--check-hashes", action="store_true", help="Verify all hashes are unique")
    args = parser.parse_args()

    if not ffmpeg_exists():
        raise SystemExit("ERROR: ffmpeg not found in PATH. Please install ffmpeg.")

    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        raise SystemExit(f"ERROR: Input file not found: {input_path}")

    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    print(f"Generating {args.num} unique variants of: {input_path.name}")
    print(f"Output directory: {outdir}")
    print(f"Quality: CRF={args.crf}, Preset={args.preset}")
    print("-" * 60)

    variants_info = []
    hashes_seen: Set[str] = set()
    hash_collisions = 0

    for i in range(1, args.num + 1):
        seed = args.seed + i * 1337  # Use large multiplier for more variation
        out_path = outdir / f"variant_{i:03d}.mp4"

        try:
            print(f"[{i:3d}/{args.num}] Generating {out_path.name}...", end=" ", flush=True)

            variant_info = make_variant(input_path, out_path, seed, args.crf, args.preset)
            variants_info.append(variant_info)

            # Check hash uniqueness
            if variant_info['hash'] in hashes_seen:
                hash_collisions += 1
                print(f"WARNING: Hash collision detected!")
            else:
                hashes_seen.add(variant_info['hash'])
                print(f"OK (hash: {variant_info['hash'][:12]}...)")

        except Exception as e:
            print(f"FAILED: {e}")

    print("-" * 60)
    print(f"Completed: {len(variants_info)}/{args.num} variants generated")
    print(f"Unique hashes: {len(hashes_seen)}/{len(variants_info)}")

    if hash_collisions > 0:
        print(f"WARNING: {hash_collisions} hash collision(s) detected!")
    else:
        print("SUCCESS: All hashes are unique!")

    # Save metadata
    metadata_file = outdir / "variants_metadata.json"
    with open(metadata_file, 'w') as f:
        json.dump(variants_info, f, indent=2)
    print(f"Metadata saved to: {metadata_file}")

    # Optional: Verify hashes
    if args.check_hashes:
        print("\nVerifying hashes...")
        for info in variants_info:
            actual_hash = calculate_video_hash(Path(info['path']))
            if actual_hash != info['hash']:
                print(f"ERROR: Hash mismatch for {info['path']}")
            else:
                print(f"OK: {Path(info['path']).name}")

if __name__ == "__main__":
    main()
"""
Advanced video variant generator with ML evasion techniques.

This version includes aggressive perceptual modifications to evade:
- Perceptual hashing (pHash, dHash, aHash)
- ML-based content fingerprinting
- Similarity detection models
"""

import argparse
import hashlib
import json
import random
import shutil
import subprocess
from pathlib import Path
from typing import Set, Dict, Any, List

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

def generate_random_text(rng: random.Random) -> str:
    """Generate random text for overlay (invisible or barely visible)."""
    texts = [
        "", "", "", "",  # 40% chance of no text
        ".", "..", "...",
        str(rng.randint(1000, 9999)),
        chr(rng.randint(65, 90)),  # Random letter
    ]
    return rng.choice(texts)

def build_ml_evasion_filter(seed: int, video_info: Dict[str, Any], mode: str = 'balanced') -> tuple[str, str, Dict[str, Any]]:
    """
    Build filter with ML evasion techniques.

    Modes:
    - 'subtle': Minimal changes (like original)
    - 'balanced': Moderate changes, good quality
    - 'aggressive': Maximum changes, still watchable

    Returns: (video_filter, audio_filter, encoding_params)
    """
    rng = random.Random(seed)

    width = video_info['width']
    height = video_info['height']

    # Mode-specific parameters
    if mode == 'subtle':
        crop_max = 16
        zoom_range = (1.0, 1.04)
        noise_range = (1.0, 8.0)
        color_range = 0.03
        border_chance = 0.0
        flip_chance = 0.0
        overlay_chance = 0.0
        speed_range = (0.995, 1.005)
    elif mode == 'aggressive':
        crop_max = 40
        zoom_range = (1.0, 1.12)
        noise_range = (3.0, 15.0)
        color_range = 0.08
        border_chance = 0.4
        flip_chance = 0.3
        overlay_chance = 0.5
        speed_range = (0.98, 1.02)
    else:  # balanced
        crop_max = 24
        zoom_range = (1.0, 1.06)
        noise_range = (2.0, 10.0)
        color_range = 0.05
        border_chance = 0.2
        flip_chance = 0.15
        overlay_chance = 0.3
        speed_range = (0.99, 1.01)

    # === ADVANCED VIDEO MODIFICATIONS ===

    filter_chain: List[str] = []

    # 1. Random flip/mirror (changes spatial features significantly)
    if rng.random() < flip_chance:
        flip_type = rng.choice(['hflip', 'vflip'])
        filter_chain.append(flip_type)

    # 2. Geometry changes with more variation
    crop_left = rng.randint(0, crop_max)
    crop_right = rng.randint(0, crop_max)
    crop_top = rng.randint(0, crop_max)
    crop_bottom = rng.randint(0, crop_max)

    cropped_w = width - crop_left - crop_right
    cropped_h = height - crop_top - crop_bottom

    filter_chain.append(f"crop={cropped_w}:{cropped_h}:{crop_left}:{crop_top}")

    # 3. Add borders (changes aspect and frame composition)
    if rng.random() < border_chance:
        border_size = rng.randint(5, 30)
        border_color = f"0x{rng.randint(0, 255):02x}{rng.randint(0, 255):02x}{rng.randint(0, 255):02x}"
        filter_chain.append(f"pad={cropped_w + border_size*2}:{cropped_h + border_size*2}:{border_size}:{border_size}:{border_color}")
        # Update dimensions
        cropped_w += border_size * 2
        cropped_h += border_size * 2

    # 4. Scale back to original size (with random algorithm)
    scale_algo = rng.choice(['lanczos', 'bicubic', 'bilinear', 'spline'])
    filter_chain.append(f"scale={width}:{height}:flags={scale_algo}")

    # 5. Zoom and pan with more variation
    zoom = rng.uniform(*zoom_range)
    pan_x = rng.uniform(-0.02, 0.02)
    pan_y = rng.uniform(-0.02, 0.02)
    fps_mult = rng.uniform(*speed_range)
    target_fps = video_info['fps'] * fps_mult

    filter_chain.append(
        f"zoompan=z='{zoom}':x='{pan_x}*iw':y='{pan_y}*ih':d=1:s={width}x{height}:fps={target_fps}"
    )

    # 6. Film grain / noise (stronger in aggressive mode)
    noise_strength = rng.uniform(*noise_range)
    noise_flags = rng.choice(['t', 'a', 't+u', 'a+u', 'a+t+u'])
    filter_chain.append(f"noise=alls={noise_strength}:allf={noise_flags}")

    # 7. Color modifications (more aggressive)
    brightness = rng.uniform(-color_range, color_range)
    contrast = rng.uniform(1 - color_range*10, 1 + color_range*10)
    saturation = rng.uniform(1 - color_range*15, 1 + color_range*15)
    gamma = rng.uniform(1 - color_range*5, 1 + color_range*5)
    gamma_r = gamma + rng.uniform(-color_range*2, color_range*2)
    gamma_g = gamma + rng.uniform(-color_range*2, color_range*2)
    gamma_b = gamma + rng.uniform(-color_range*2, color_range*2)

    filter_chain.append(
        f"eq=brightness={brightness}:contrast={contrast}:saturation={saturation}:"
        f"gamma={gamma}:gamma_r={gamma_r}:gamma_g={gamma_g}:gamma_b={gamma_b}"
    )

    # 8. Hue rotation (changes color distribution significantly)
    hue_shift = rng.uniform(-15, 15) if mode == 'aggressive' else rng.uniform(-5, 5)
    filter_chain.append(f"hue=h={hue_shift}")

    # 9. Random sharpen or blur
    if rng.random() < 0.6:
        sharpen_luma = rng.uniform(0.2, 1.0) if mode == 'aggressive' else rng.uniform(0.1, 0.5)
        sharpen_chroma = rng.uniform(0.0, 0.3)
        filter_chain.append(f"unsharp=5:5:{sharpen_luma}:5:5:{sharpen_chroma}")
    else:
        blur_amount = rng.uniform(0.5, 1.2) if mode == 'aggressive' else rng.uniform(0.3, 0.8)
        filter_chain.append(f"unsharp=5:5:-{blur_amount}:5:5:0.0")

    # 10. Text overlay (invisible or barely visible - changes frame hash)
    if rng.random() < overlay_chance:
        text = generate_random_text(rng)
        if text:
            x_pos = rng.randint(10, max(10, width - 100))
            y_pos = rng.randint(10, max(10, height - 50))
            font_size = rng.randint(8, 16)
            # Very low opacity - almost invisible but changes hash
            opacity = rng.uniform(0.01, 0.05)
            filter_chain.append(
                f"drawtext=text='{text}':x={x_pos}:y={y_pos}:"
                f"fontsize={font_size}:fontcolor=white@{opacity}"
            )

    # 11. Subtle time manipulation (skip/duplicate random frames)
    if mode == 'aggressive' and rng.random() < 0.3:
        # Select some frames randomly (creates temporal signature change)
        filter_chain.append(f"select='not(mod(n\\,{rng.randint(200, 500)}))',setpts=N/FRAME_RATE/TB")

    filter_chain.append("format=yuv420p")

    vfilter = ",".join(filter_chain)

    # === ADVANCED AUDIO MODIFICATIONS ===

    audio_filters: List[str] = []

    # 1. Audio delay
    audio_delay_ms = rng.randint(0, 800 if mode == 'aggressive' else 500)
    audio_filters.append(f"adelay={audio_delay_ms}|{audio_delay_ms}")

    # 2. Volume change
    volume_db = rng.uniform(-3.0, 3.0) if mode == 'aggressive' else rng.uniform(-2.0, 2.0)
    audio_filters.append(f"volume={volume_db}dB")

    # 3. EQ (more aggressive)
    bass_freq = rng.randint(60, 150)
    bass_gain = rng.uniform(-3.0, 3.0) if mode == 'aggressive' else rng.uniform(-1.5, 1.5)
    treble_freq = rng.randint(6000, 15000)
    treble_gain = rng.uniform(-3.0, 3.0) if mode == 'aggressive' else rng.uniform(-1.5, 1.5)

    audio_filters.append(f"equalizer=f={bass_freq}:t=q:w=1:g={bass_gain}")
    audio_filters.append(f"equalizer=f={treble_freq}:t=q:w=1:g={treble_gain}")

    # 4. Pitch shift (changes audio fingerprint significantly)
    if mode in ['balanced', 'aggressive']:
        pitch_shift = rng.choice([
            rng.uniform(0.98, 0.985),  # Slight down
            rng.uniform(1.015, 1.02),  # Slight up
            1.0  # No change
        ])
        if pitch_shift != 1.0:
            # Use rubberband for pitch shift (if available) or asetrate
            audio_filters.append(f"asetrate={int(48000 * pitch_shift)},aresample=48000")

    # 5. Tempo change
    tempo_change = rng.uniform(*speed_range)
    audio_filters.append(f"atempo={tempo_change}")

    # 6. Add subtle audio noise
    if mode == 'aggressive' and rng.random() < 0.3:
        noise_amount = rng.uniform(0.0002, 0.0008)
        # Note: This creates a complex filter, simplified version:
        audio_filters.append(f"volume={1.0 + noise_amount}")

    afilter = ",".join(audio_filters)

    # === ENCODING PARAMETERS ===

    crf_variation = rng.randint(-3, 3) if mode == 'aggressive' else rng.randint(-2, 2)
    gop_size = rng.choice([30, 45, 48, 50, 60, 72, 90, 120, 150])
    bframes = rng.choice([0, 1, 2, 3, 4, 6])
    me_method = rng.choice(['dia', 'hex', 'umh', 'esa', 'tesa'])
    subme = rng.choice([5, 6, 7, 8, 9])
    ref_frames = rng.choice([1, 2, 3, 4, 5])
    rc_lookahead = rng.choice([10, 20, 30, 40, 50, 60])
    trellis = rng.choice([0, 1, 2])
    deblock = f"{rng.randint(-3, 3)}:{rng.randint(-3, 3)}"
    audio_bitrate = rng.choice(['128k', '160k', '192k', '224k', '256k', '320k'])

    # Add random encoding quirks
    encoding_quirks = {}
    if mode == 'aggressive':
        encoding_quirks['aq_mode'] = rng.choice([0, 1, 2, 3])
        encoding_quirks['psy_rd'] = f"{rng.uniform(0.5, 1.5):.2f}:{rng.uniform(0.0, 0.5):.2f}"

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
        'target_fps': target_fps,
        'encoding_quirks': encoding_quirks
    }

    return vfilter, afilter, encoding_params

def make_variant(input_path: Path, output_path: Path, seed: int, base_crf: int,
                preset: str, mode: str = 'balanced') -> Dict[str, Any]:
    """Create a video variant with ML evasion."""
    video_info = get_video_info(input_path)
    vfilter, afilter, enc_params = build_ml_evasion_filter(seed, video_info, mode)

    actual_crf = max(15, min(25, base_crf + enc_params['crf_variation']))

    # Build ffmpeg command
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(input_path),
        "-filter_complex", f"[0:v]{vfilter}[v];[0:a]{afilter}[a]",
        "-map", "[v]", "-map", "[a]",
        # Video encoding
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", str(actual_crf),
        "-pix_fmt", "yuv420p",
        # x264 params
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
    ]

    # Add encoding quirks for aggressive mode
    if enc_params['encoding_quirks']:
        if 'aq_mode' in enc_params['encoding_quirks']:
            cmd.extend(["-aq-mode", str(enc_params['encoding_quirks']['aq_mode'])])
        if 'psy_rd' in enc_params['encoding_quirks']:
            cmd.extend(["-psy-rd", enc_params['encoding_quirks']['psy_rd']])

    # Audio encoding
    cmd.extend([
        "-c:a", "aac",
        "-b:a", enc_params['audio_bitrate'],
        "-ar", "48000",
        # Random metadata
        "-metadata", f"creation_time={2020 + seed % 5}-{1 + seed % 12:02d}-{1 + seed % 28:02d}T{seed % 24:02d}:{seed % 60:02d}:{seed % 60:02d}.000000Z",
        "-metadata", f"comment=variant_{seed}",
        "-movflags", "+faststart",
        str(output_path)
    ])

    run(cmd)

    video_hash = calculate_video_hash(output_path)

    return {
        'path': str(output_path),
        'hash': video_hash,
        'seed': seed,
        'crf': actual_crf,
        'mode': mode,
        'params': enc_params
    }

def main():
    parser = argparse.ArgumentParser(
        description="Pro video variant generator with ML evasion (perceptual hashing bypass)"
    )
    parser.add_argument("input", help="Input video file")
    parser.add_argument("-n", "--num", type=int, default=100, help="Number of variants (default: 100)")
    parser.add_argument("-o", "--outdir", default="variants_pro_out", help="Output directory")
    parser.add_argument("--crf", type=int, default=18, help="Base CRF (default: 18)")
    parser.add_argument("--preset", default="medium", help="x264 preset (default: medium)")
    parser.add_argument("--seed", type=int, default=42, help="Base seed (default: 42)")
    parser.add_argument("--mode", choices=['subtle', 'balanced', 'aggressive'],
                       default='balanced', help="Modification mode (default: balanced)")
    parser.add_argument("--check-hashes", action="store_true", help="Verify hash uniqueness")
    args = parser.parse_args()

    if not ffmpeg_exists():
        raise SystemExit("ERROR: ffmpeg not found")

    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        raise SystemExit(f"ERROR: Input not found: {input_path}")

    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    print(f"╔{'═'*58}╗")
    print(f"║ ML EVASION VIDEO GENERATOR - Mode: {args.mode.upper():16} ║")
    print(f"╚{'═'*58}╝")
    print(f"Input:  {input_path.name}")
    print(f"Output: {outdir}")
    print(f"Mode:   {args.mode} (CRF={args.crf}, Preset={args.preset})")
    print(f"Variants: {args.num}")

    if args.mode == 'aggressive':
        print("⚠️  AGGRESSIVE mode: maximum perceptual changes")
    elif args.mode == 'balanced':
        print("✓ BALANCED mode: good quality with strong evasion")
    else:
        print("✓ SUBTLE mode: minimal changes")

    print("-" * 60)

    variants_info = []
    hashes_seen: Set[str] = set()
    hash_collisions = 0

    for i in range(1, args.num + 1):
        seed = args.seed + i * 1337
        out_path = outdir / f"variant_{i:03d}.mp4"

        try:
            print(f"[{i:3d}/{args.num}] {out_path.name}...", end=" ", flush=True)

            variant_info = make_variant(input_path, out_path, seed, args.crf, args.preset, args.mode)
            variants_info.append(variant_info)

            if variant_info['hash'] in hashes_seen:
                hash_collisions += 1
                print(f"⚠️  COLLISION")
            else:
                hashes_seen.add(variant_info['hash'])
                print(f"✓ {variant_info['hash'][:10]}...")

        except Exception as e:
            print(f"✗ FAILED: {e}")

    print("-" * 60)
    print(f"✓ Completed: {len(variants_info)}/{args.num} variants")
    print(f"✓ Unique hashes: {len(hashes_seen)}/{len(variants_info)}")

    if hash_collisions > 0:
        print(f"⚠️  {hash_collisions} hash collision(s)")
    else:
        print("✓ All hashes unique!")

    # Save metadata
    metadata_file = outdir / "variants_metadata.json"
    with open(metadata_file, 'w') as f:
        json.dump(variants_info, f, indent=2)
    print(f"✓ Metadata: {metadata_file}")

    if args.check_hashes:
        print("\nVerifying hashes...")
        for info in variants_info:
            actual_hash = calculate_video_hash(Path(info['path']))
            status = "✓" if actual_hash == info['hash'] else "✗"
            print(f"{status} {Path(info['path']).name}")

if __name__ == "__main__":
    main()
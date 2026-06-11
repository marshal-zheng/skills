#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def uint8_value(value):
    number = int(value)
    if not 0 <= number <= 255:
        raise argparse.ArgumentTypeError("must be an integer from 0 to 255")
    return number


def build_checkerboard_mask(rgb, min_brightness, max_channel_diff):
    channel_min = rgb.min(axis=2)
    channel_max = rgb.max(axis=2)
    return (channel_min >= min_brightness) & (
        channel_max - channel_min <= max_channel_diff
    )


def build_halo_mask(rgb, halo_min, max_channel_diff):
    channel_min = rgb.min(axis=2)
    channel_max = rgb.max(axis=2)
    return (channel_min >= halo_min) & (
        channel_max - channel_min <= max_channel_diff
    )


def build_edge_connected_mask(mask):
    connected = np.zeros_like(mask, dtype=bool)
    connected[0, :] = mask[0, :]
    connected[-1, :] = mask[-1, :]
    connected[:, 0] = mask[:, 0]
    connected[:, -1] = mask[:, -1]

    while True:
        expanded = connected.copy()
        expanded[1:, :] |= connected[:-1, :]
        expanded[:-1, :] |= connected[1:, :]
        expanded[:, 1:] |= connected[:, :-1]
        expanded[:, :-1] |= connected[:, 1:]
        expanded &= mask

        if np.array_equal(expanded, connected):
            return connected
        connected = expanded


def build_edge_background_mask(
    rgb,
    seed_min_brightness,
    seed_max_channel_diff,
    grow_min_brightness,
    grow_max_channel_diff,
    grow_passes,
):
    seed = build_checkerboard_mask(
        rgb,
        min_brightness=seed_min_brightness,
        max_channel_diff=seed_max_channel_diff,
    )
    grow_candidate = build_halo_mask(
        rgb,
        halo_min=grow_min_brightness,
        max_channel_diff=grow_max_channel_diff,
    )
    connected = np.zeros_like(seed, dtype=bool)
    connected[0, :] = seed[0, :]
    connected[-1, :] = seed[-1, :]
    connected[:, 0] = seed[:, 0]
    connected[:, -1] = seed[:, -1]

    for _ in range(grow_passes):
        expanded = connected.copy()
        expanded[1:, :] |= connected[:-1, :]
        expanded[:-1, :] |= connected[1:, :]
        expanded[:, 1:] |= connected[:, :-1]
        expanded[:, :-1] |= connected[:, 1:]
        expanded &= grow_candidate

        if np.array_equal(expanded, connected):
            break
        connected = expanded

    return connected & ~seed


def remove_edge_halos(alpha, rgb, halo_min, max_channel_diff, passes):
    halo = build_halo_mask(rgb, halo_min, max_channel_diff)
    transparent = alpha == 0
    removed = 0
    for _ in range(passes):
        adjacent = np.zeros_like(transparent)
        adjacent[1:, :] |= transparent[:-1, :]
        adjacent[:-1, :] |= transparent[1:, :]
        adjacent[:, 1:] |= transparent[:, :-1]
        adjacent[:, :-1] |= transparent[:, 1:]
        remove = halo & adjacent & (alpha > 0)
        if not remove.any():
            break
        removed += int(remove.sum())
        alpha[remove] = 0
        transparent = alpha == 0
    return removed


def visible_run_stats(line):
    runs = 0
    longest = 0
    current = 0

    for value in line:
        if value:
            current += 1
            continue
        if current:
            runs += 1
            longest = max(longest, current)
            current = 0

    if current:
        runs += 1
        longest = max(longest, current)

    return runs, longest


def should_trim_edge_line(
    line,
    count,
    ref_count,
    min_ratio,
    fragment_ratio,
    fragment_min_runs,
    fragment_max_run_ratio,
):
    if ref_count == 0:
        return False
    if count < ref_count * min_ratio:
        return True
    if count >= ref_count * fragment_ratio:
        return False

    runs, longest = visible_run_stats(line)
    return (
        runs >= fragment_min_runs
        and longest <= count * fragment_max_run_ratio
    )


def trim_sparse_edges(
    alpha,
    min_ratio,
    lookahead,
    passes,
    fragment_ratio,
    fragment_min_runs,
    fragment_max_run_ratio,
):
    removed = 0
    h, w = alpha.shape

    for _ in range(passes):
        visible = alpha > 0
        ys, xs = np.where(visible)
        if len(xs) == 0:
            break

        changed = False
        top = int(ys.min())
        top_end = min(h, top + lookahead + 1)
        top_counts = [int((alpha[y, :] > 0).sum()) for y in range(top, top_end)]
        top_ref = max(top_counts[1:] or [0])
        if should_trim_edge_line(
            alpha[top, :] > 0,
            top_counts[0],
            top_ref,
            min_ratio,
            fragment_ratio,
            fragment_min_runs,
            fragment_max_run_ratio,
        ):
            removed += top_counts[0]
            alpha[top, :] = 0
            changed = True

        visible = alpha > 0
        ys, xs = np.where(visible)
        if len(xs) == 0:
            break

        bottom = int(ys.max())
        bottom_start = max(0, bottom - lookahead)
        bottom_counts = [
            int((alpha[y, :] > 0).sum())
            for y in range(bottom_start, bottom + 1)
        ]
        bottom_ref = max(bottom_counts[:-1] or [0])
        if should_trim_edge_line(
            alpha[bottom, :] > 0,
            bottom_counts[-1],
            bottom_ref,
            min_ratio,
            fragment_ratio,
            fragment_min_runs,
            fragment_max_run_ratio,
        ):
            removed += bottom_counts[-1]
            alpha[bottom, :] = 0
            changed = True

        visible = alpha > 0
        ys, xs = np.where(visible)
        if len(xs) == 0:
            break

        left = int(xs.min())
        left_end = min(w, left + lookahead + 1)
        left_counts = [int((alpha[:, x] > 0).sum()) for x in range(left, left_end)]
        left_ref = max(left_counts[1:] or [0])
        if should_trim_edge_line(
            alpha[:, left] > 0,
            left_counts[0],
            left_ref,
            min_ratio,
            fragment_ratio,
            fragment_min_runs,
            fragment_max_run_ratio,
        ):
            removed += left_counts[0]
            alpha[:, left] = 0
            changed = True

        visible = alpha > 0
        ys, xs = np.where(visible)
        if len(xs) == 0:
            break

        right = int(xs.max())
        right_start = max(0, right - lookahead)
        right_counts = [
            int((alpha[:, x] > 0).sum())
            for x in range(right_start, right + 1)
        ]
        right_ref = max(right_counts[:-1] or [0])
        if should_trim_edge_line(
            alpha[:, right] > 0,
            right_counts[-1],
            right_ref,
            min_ratio,
            fragment_ratio,
            fragment_min_runs,
            fragment_max_run_ratio,
        ):
            removed += right_counts[-1]
            alpha[:, right] = 0
            changed = True

        if not changed:
            break

    return removed


def feather_alpha(alpha, radius):
    if radius <= 0:
        return 0

    original_visible = alpha > 0
    blurred = np.array(
        Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(radius=radius))
    )
    alpha[:, :] = np.where(original_visible, blurred, 0).astype(np.uint8)
    return int(((alpha > 0) & (alpha < 255)).sum())


def same_path(left, right):
    return Path(left).resolve() == Path(right).resolve()


def convert_image(
    src_path,
    dst_path=None,
    min_brightness=230,
    max_channel_diff=10,
    edge_bg=True,
    edge_bg_min=160,
    edge_max_channel_diff=45,
    edge_bg_passes=6,
    dehalo=True,
    halo_min=200,
    halo_max_channel_diff=55,
    halo_passes=8,
    trim_sparse=True,
    sparse_edge_ratio=0.35,
    sparse_edge_lookahead=8,
    sparse_edge_passes=4,
    fragment_edge_ratio=0.55,
    fragment_edge_min_runs=8,
    fragment_edge_max_run_ratio=0.35,
    feather_radius=0.6,
    process_existing_alpha=False,
    overwrite=False,
    optimize=True,
):
    src_path = Path(src_path)
    if not src_path.exists():
        raise FileNotFoundError(src_path)

    if dst_path is None:
        dst_path = (
            src_path
            if overwrite
            else src_path.with_name(f"{src_path.stem}_truepng.png")
        )
    else:
        dst_path = Path(dst_path)

    if dst_path.suffix.lower() != ".png":
        raise ValueError(f"output file must be a PNG: {dst_path}")

    if same_path(dst_path, src_path) and not overwrite:
        raise FileExistsError("output path matches input path; pass --overwrite to replace it")

    if dst_path.exists() and not overwrite:
        raise FileExistsError(f"output file already exists: {dst_path}")

    img = ImageOps.exif_transpose(Image.open(src_path))
    src_alpha = np.array(img.convert("RGBA"))[:, :, 3]
    has_existing_alpha = bool((src_alpha < 255).any())
    out = np.array(img.convert("RGBA"))
    h, w = out.shape[:2]

    rgb = out[:, :, :3]
    bg_mask = np.zeros((h, w), dtype=bool)
    edge_bg_mask = np.zeros((h, w), dtype=bool)
    dehalo_removed = 0
    sparse_removed = 0
    feathered = 0

    if not has_existing_alpha or process_existing_alpha:
        bg_mask = build_checkerboard_mask(
            rgb,
            min_brightness=min_brightness,
            max_channel_diff=max_channel_diff,
        )
        edge_bg_mask = (
            build_edge_background_mask(
                rgb,
                seed_min_brightness=min_brightness,
                seed_max_channel_diff=max_channel_diff,
                grow_min_brightness=edge_bg_min,
                grow_max_channel_diff=edge_max_channel_diff,
                grow_passes=edge_bg_passes,
            )
            if edge_bg
            else np.zeros((h, w), dtype=bool)
        )
        bg_mask |= edge_bg_mask
        out[bg_mask, 3] = 0
        if dehalo:
            dehalo_removed = remove_edge_halos(
                out[:, :, 3],
                rgb,
                halo_min=halo_min,
                max_channel_diff=halo_max_channel_diff,
                passes=halo_passes,
            )
        if trim_sparse:
            sparse_removed = trim_sparse_edges(
                out[:, :, 3],
                min_ratio=sparse_edge_ratio,
                lookahead=sparse_edge_lookahead,
                passes=sparse_edge_passes,
                fragment_ratio=fragment_edge_ratio,
                fragment_min_runs=fragment_edge_min_runs,
                fragment_max_run_ratio=fragment_edge_max_run_ratio,
            )
        feathered = feather_alpha(out[:, :, 3], radius=feather_radius)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(dst_path, optimize=optimize)

    total = h * w
    transparent = int((out[:, :, 3] == 0).sum())
    removed = int(bg_mask.sum())
    return {
        "src": str(src_path),
        "dst": str(dst_path),
        "size": (w, h),
        "transparent": transparent,
        "opaque": total - transparent,
        "transparent_ratio": transparent / total,
        "removed": removed,
        "removed_ratio": removed / total,
        "edge_removed": int(edge_bg_mask.sum()),
        "dehalo_removed": dehalo_removed,
        "sparse_removed": sparse_removed,
        "feathered": feathered,
        "has_existing_alpha": has_existing_alpha,
        "processed_existing_alpha": has_existing_alpha and process_existing_alpha,
    }


def collect_inputs(paths, recursive=False):
    files = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            iterator = path.rglob("*") if recursive else path.iterdir()
            files.extend(
                sorted(
                    child
                    for child in iterator
                    if child.is_file() and child.suffix.lower() in IMAGE_SUFFIXES
                )
            )
        else:
            files.append(path)
    return files


def main():
    parser = argparse.ArgumentParser(
        description="Convert generated fake-transparent images to real transparent PNGs"
    )
    parser.add_argument("inputs", nargs="+", help="image files or directories")
    parser.add_argument("-o", "--output", help="output file for one input, or output directory for batches")
    parser.add_argument(
        "--min-brightness",
        type=uint8_value,
        default=230,
        help="minimum brightness for bright neutral background pixels, default 230",
    )
    parser.add_argument(
        "--max-diff",
        type=uint8_value,
        default=10,
        help="maximum RGB channel difference for neutral background pixels, default 10",
    )
    parser.add_argument(
        "--no-edge-bg",
        action="store_true",
        help="disable cleanup of light background connected to image edges",
    )
    parser.add_argument(
        "--edge-bg-min",
        type=uint8_value,
        default=160,
        help="minimum brightness for edge-connected background growth, default 160",
    )
    parser.add_argument(
        "--edge-max-diff",
        type=uint8_value,
        default=45,
        help="maximum RGB channel difference for edge background growth, default 45",
    )
    parser.add_argument(
        "--edge-bg-passes",
        type=int,
        default=6,
        help="number of passes for edge background growth, default 6",
    )
    parser.add_argument(
        "--no-dehalo",
        action="store_true",
        help="disable light halo cleanup",
    )
    parser.add_argument(
        "--halo-min",
        type=uint8_value,
        default=200,
        help="minimum brightness for light halo pixels, default 200",
    )
    parser.add_argument(
        "--halo-max-diff",
        type=uint8_value,
        default=55,
        help="maximum RGB channel difference for halo pixels, default 55",
    )
    parser.add_argument(
        "--halo-passes",
        type=int,
        default=8,
        help="number of halo cleanup passes, default 8",
    )
    parser.add_argument(
        "--no-trim-sparse",
        action="store_true",
        help="disable sparse outer-edge cleanup",
    )
    parser.add_argument(
        "--sparse-edge-ratio",
        type=float,
        default=0.35,
        help="trim outer rows or columns below this ratio of the inner reference, default 0.35",
    )
    parser.add_argument(
        "--sparse-edge-lookahead",
        type=int,
        default=8,
        help="number of inner rows or columns used as sparse-edge reference, default 8",
    )
    parser.add_argument(
        "--sparse-edge-passes",
        type=int,
        default=4,
        help="number of sparse-edge cleanup passes, default 4",
    )
    parser.add_argument(
        "--fragment-edge-ratio",
        type=float,
        default=0.55,
        help="candidate ratio for trimming fragmented outer rows or columns, default 0.55",
    )
    parser.add_argument(
        "--fragment-edge-min-runs",
        type=int,
        default=8,
        help="minimum visible runs for fragmented-edge detection, default 8",
    )
    parser.add_argument(
        "--fragment-edge-max-run-ratio",
        type=float,
        default=0.35,
        help="maximum longest-run share for fragmented-edge detection, default 0.35",
    )
    parser.add_argument(
        "--feather-radius",
        type=float,
        default=0.6,
        help="alpha feather radius; use 0 to disable, default 0.6",
    )
    parser.add_argument(
        "--process-existing-alpha",
        action="store_true",
        help="process images that already contain transparent pixels",
    )
    parser.add_argument("--overwrite", action="store_true", help="allow overwriting output files")
    parser.add_argument("--suffix", default="_truepng", help="batch output suffix, default _truepng")
    parser.add_argument("--recursive", action="store_true", help="scan directories recursively")
    parser.add_argument("--no-optimize", action="store_true", help="skip PNG optimization for faster saves")
    args = parser.parse_args()

    files = collect_inputs(args.inputs, recursive=args.recursive)
    if not files:
        print("no supported image files found", file=sys.stderr)
        return 1

    output_path = Path(args.output) if args.output else None
    if output_path and len(files) > 1 and output_path.exists() and not output_path.is_dir():
        print("--output must be a directory for batch processing", file=sys.stderr)
        return 1

    output_dir = output_path if output_path and (len(files) > 1 or output_path.is_dir()) else None
    single_output = output_path if output_path and output_dir is None else None

    for src in files:
        try:
            if single_output:
                dst = single_output
            elif output_dir:
                name = src.stem + ("" if args.overwrite else args.suffix) + ".png"
                dst = output_dir / name
            elif args.overwrite:
                dst = src
            else:
                dst = src.with_name(f"{src.stem}{args.suffix}.png")

            info = convert_image(
                src,
                dst_path=dst,
                min_brightness=args.min_brightness,
                max_channel_diff=args.max_diff,
                edge_bg=not args.no_edge_bg,
                edge_bg_min=args.edge_bg_min,
                edge_max_channel_diff=args.edge_max_diff,
                edge_bg_passes=args.edge_bg_passes,
                dehalo=not args.no_dehalo,
                halo_min=args.halo_min,
                halo_max_channel_diff=args.halo_max_diff,
                halo_passes=args.halo_passes,
                trim_sparse=not args.no_trim_sparse,
                sparse_edge_ratio=args.sparse_edge_ratio,
                sparse_edge_lookahead=args.sparse_edge_lookahead,
                sparse_edge_passes=args.sparse_edge_passes,
                fragment_edge_ratio=args.fragment_edge_ratio,
                fragment_edge_min_runs=args.fragment_edge_min_runs,
                fragment_edge_max_run_ratio=args.fragment_edge_max_run_ratio,
                feather_radius=args.feather_radius,
                process_existing_alpha=args.process_existing_alpha,
                overwrite=args.overwrite,
                optimize=not args.no_optimize,
            )
            print(
                f"OK {info['src']} -> {info['dst']} "
                f"removed {info['removed_ratio']:.1%} transparent {info['transparent_ratio']:.1%}"
            )
        except Exception as e:
            print(f"FAIL {src}: {e}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

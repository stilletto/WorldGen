import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import open3d as o3d
import torch
from PIL import Image

from worldgen import WorldGen


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _public_ref(public_url_prefix: str | None, filename: str) -> str:
    if not public_url_prefix:
        return filename
    return f"{public_url_prefix.rstrip('/')}/{filename}"


def _load_panorama(path: Path) -> Image.Image:
    if not path.exists():
        raise FileNotFoundError(f"Panorama not found: {path}")
    image = Image.open(path).convert("RGB")
    width, height = image.size
    if width < 2 or height < 1:
        raise ValueError(f"Invalid panorama dimensions: {width}x{height}")
    ratio = width / height
    if abs(ratio - 2.0) > 0.02:
        raise ValueError(
            f"Panorama must be equirectangular 2:1, got {width}x{height} ratio={ratio:.3f}"
        )
    return image


def _write_manifest(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build a WorldGen artifact from an ElixirQuest equirectangular panorama."
    )
    parser.add_argument("--object-id", required=True)
    parser.add_argument("--state-id", required=True)
    parser.add_argument("--scene-id", required=True)
    parser.add_argument("--input-panorama", required=True, help="Path to a 2:1 equirectangular panorama.")
    parser.add_argument("--clean-panorama", default=None, help="Optional clean no-NPC panorama path for manifest metadata.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--public-url-prefix", default="", help="Optional URL prefix used in manifest viewer.entryUrl.")
    parser.add_argument("--artifact-type", choices=["splat", "mesh"], default="splat")
    parser.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    parser.add_argument("--low-vram", action="store_true")
    parser.add_argument("--use-sharp", action="store_true")
    parser.add_argument("--inpaint-bg", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()

    if args.artifact_type == "mesh" and args.use_sharp:
        raise ValueError("--use-sharp currently returns a splat artifact; use --artifact-type splat")

    input_path = Path(args.input_panorama).expanduser().resolve()
    clean_path = Path(args.clean_panorama).expanduser().resolve() if args.clean_panorama else None
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    pano = _load_panorama(input_path)
    if clean_path:
        _load_panorama(clean_path)

    if args.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(args.device)

    worldgen = WorldGen(
        mode="pano",
        use_sharp=args.use_sharp,
        inpaint_bg=args.inpaint_bg,
        device=device,
        low_vram=True if args.low_vram else None,
    )

    if args.artifact_type == "mesh":
        artifact = worldgen._generate_world(pano_image=pano, return_mesh=True)
        artifact_filename = "mesh.glb"
        artifact_path = output_dir / artifact_filename
        o3d.io.write_triangle_mesh(str(artifact_path), artifact)
        viewer_type = "mesh"
    else:
        artifact = worldgen._generate_world(pano_image=pano, return_mesh=False)
        artifact_filename = "splat.ply"
        artifact_path = output_dir / artifact_filename
        artifact.save(str(artifact_path))
        viewer_type = "gaussian-splat"

    manifest = {
        "objectId": args.object_id,
        "stateId": args.state_id,
        "sceneId": args.scene_id,
        "inputPanorama": str(input_path),
        "cleanPanorama": str(clean_path) if clean_path else None,
        "artifactType": "worldgen",
        "viewer": {
            "type": viewer_type,
            "entryUrl": _public_ref(args.public_url_prefix, artifact_filename),
        },
        "files": {
            "artifact": str(artifact_path),
            "manifest": str(output_dir / "manifest.json"),
        },
        "worldgen": {
            "mode": "pano",
            "useSharp": args.use_sharp,
            "inpaintBg": args.inpaint_bg,
            "lowVram": worldgen.low_vram,
            "device": str(device),
            "inputSize": {"width": pano.width, "height": pano.height},
        },
        "createdAt": _utc_now(),
    }
    _write_manifest(output_dir / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

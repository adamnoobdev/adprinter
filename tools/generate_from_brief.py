# AdPrinter — by Adam Larson (adamsportfolio.digital)
"""
Generate image from a brief ID.

Extracts the visual block from a brief, writes a temporary prompt JSON,
runs generate_kie.py, and updates the brief's outputs.

Usage:
  python3 tools/generate_from_brief.py <brief_id> [--slide N]
  python3 tools/generate_from_brief.py BR-PR-001
  python3 tools/generate_from_brief.py BR-NA-013 --slide 1
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brief_manager import (
    BRIEFS_DIR, load_index, save_index, load_brief, save_brief,
    find_brief_path, add_to_index, now_iso
)

GENERATE_KIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generate_kie.py")
CAMPAIGNS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp", "campaigns")


def build_output_path(brief):
    """Determine where to save the generated image."""
    avatar = brief["avatar"]
    category = brief["category"]
    brief_id = brief["id"]
    fmt = brief.get("visual", {}).get("api_parameters", {}).get("output_format", "jpg")

    img_dir = os.path.join(CAMPAIGNS_DIR, avatar, "images", category)
    os.makedirs(img_dir, exist_ok=True)

    return os.path.join(img_dir, f"{brief_id}.{fmt}")


def extract_prompt(visual, slide=None):
    """Extract a generate_kie.py-compatible prompt dict from visual block."""
    if slide is not None and "slides" in visual:
        if slide < 1 or slide > len(visual["slides"]):
            print(f"Error: Slide {slide} out of range (1-{len(visual['slides'])})")
            sys.exit(1)
        slide_data = visual["slides"][slide - 1]
        return {
            "prompt": slide_data.get("prompt", ""),
            "negative_prompt": slide_data.get("negative_prompt", ""),
            "image_input": slide_data.get("image_input", []),
            "api_parameters": slide_data.get("api_parameters", visual.get("api_parameters", {}))
        }

    return {
        "prompt": visual.get("prompt", ""),
        "negative_prompt": visual.get("negative_prompt", ""),
        "image_input": visual.get("image_input", []),
        "api_parameters": visual.get("api_parameters", {})
    }


def run():
    parser = argparse.ArgumentParser(description="Generate image from brief")
    parser.add_argument("brief_id", help="Brief ID (e.g. BR-PR-001)")
    parser.add_argument("--slide", type=int, default=None, help="Slide number for carousel briefs")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without generating")
    args = parser.parse_args()

    # Load brief
    index = load_index()
    brief_path = find_brief_path(args.brief_id, index)
    if not brief_path:
        print(f"Error: Brief '{args.brief_id}' not found.")
        sys.exit(1)

    brief = load_brief(brief_path)
    visual = brief.get("visual", {})

    if not visual.get("prompt") and not visual.get("slides"):
        print(f"Error: Brief '{args.brief_id}' has no prompt or slides in visual block.")
        sys.exit(1)

    # Extract prompt
    prompt_data = extract_prompt(visual, args.slide)
    aspect_ratio = prompt_data.get("api_parameters", {}).get("aspect_ratio", "4:5")

    # Determine output path
    output_path = build_output_path(brief)
    if args.slide:
        base, ext = os.path.splitext(output_path)
        output_path = f"{base}_slide{args.slide}{ext}"

    if args.dry_run:
        print(f"Brief: {args.brief_id}")
        print(f"Prompt length: {len(prompt_data.get('prompt', ''))} chars")
        print(f"Image inputs: {len(prompt_data.get('image_input', []))}")
        print(f"Aspect ratio: {aspect_ratio}")
        print(f"Output: {output_path}")
        return

    # Write temporary prompt file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as tmp:
        json.dump(prompt_data, tmp, ensure_ascii=False)
        tmp_path = tmp.name

    try:
        # Update brief status
        brief["status"] = "generating"
        brief["updated"] = now_iso()
        save_brief(brief, brief_path)

        print(f"Generating {args.brief_id} -> {output_path}")
        print(f"  Aspect ratio: {aspect_ratio}")

        # Run generate_kie.py
        result = subprocess.run(
            [sys.executable, GENERATE_KIE, tmp_path, output_path, aspect_ratio],
            capture_output=True, text=True, timeout=300
        )

        if result.returncode != 0:
            print(f"Error generating image:\n{result.stderr}")
            brief["status"] = "draft"
            brief["updated"] = now_iso()
            save_brief(brief, brief_path)
            sys.exit(1)

        print(result.stdout)

        # Update brief with output path (relative to campaigns dir)
        rel_output = os.path.relpath(output_path, CAMPAIGNS_DIR)
        if args.slide:
            if "local_images" not in brief["outputs"]:
                brief["outputs"]["local_images"] = []
            while len(brief["outputs"]["local_images"]) < args.slide:
                brief["outputs"]["local_images"].append(None)
            brief["outputs"]["local_images"][args.slide - 1] = rel_output
        else:
            brief["outputs"]["local_image"] = rel_output

        brief["status"] = "review"
        brief["updated"] = now_iso()
        save_brief(brief, brief_path)
        add_to_index(index, brief, brief_path)
        save_index(index)

        print(f"Done! Brief {args.brief_id} -> review")

    finally:
        os.unlink(tmp_path)


if __name__ == "__main__":
    run()

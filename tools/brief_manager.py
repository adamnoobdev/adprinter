# AdPrinter — by Adam Larson (adamsportfolio.digital)
"""
Brief Manager — CRUD tool for the centralized ad briefs system.

Usage:
  python3 tools/brief_manager.py create --avatar <name> --category <cat> --name <short-name>
  python3 tools/brief_manager.py list [--avatar <name>] [--category <cat>] [--status <status>] [--tag <tag>]
  python3 tools/brief_manager.py get <brief_id>
  python3 tools/brief_manager.py update-status <brief_id> <status> [comment]
  python3 tools/brief_manager.py export-prompt <brief_id>
  python3 tools/brief_manager.py reindex
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from campaign_config import BRAND_CATEGORIES, AVATAR_CATEGORIES, ALL_CATEGORIES, BRAND_NAME

BRIEFS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "briefs")
INDEX_FILE = os.path.join(BRIEFS_DIR, "_index.json")

VALID_STATUSES = {"draft", "generating", "review", "needs_revision", "approved", "rejected"}

CATEGORY_PREFIXES = {
    "editorial": "ED",
    "promo": "PR",
    "native": "NA",
    "founder": "FO",
    "ugc": "UGC",
    "static": "ST",
}


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_index():
    if os.path.exists(INDEX_FILE):
        with open(INDEX_FILE, "r") as f:
            return json.load(f)
    return {"version": 1, "updated": None, "briefs": []}


def save_index(index):
    index["updated"] = now_iso()
    with open(INDEX_FILE, "w") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load_brief(brief_path):
    full_path = os.path.join(BRIEFS_DIR, brief_path)
    with open(full_path, "r") as f:
        return json.load(f)


def save_brief(brief, brief_path):
    full_path = os.path.join(BRIEFS_DIR, brief_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)
        f.write("\n")


def resolve_avatar_folder(avatar, category):
    """Determine the folder: _brand for brand categories, avatar name otherwise."""
    if category in BRAND_CATEGORIES:
        return "_brand"
    return avatar


def _avatar_prefix(avatar_folder):
    """Generate a prefix from avatar name. _brand -> BR, others from initials."""
    if avatar_folder == "_brand":
        return "BR"
    # Generate prefix from initials: the_budget_buyer -> BB
    parts = avatar_folder.replace("the_", "").split("_")
    return "".join(p[0].upper() for p in parts if p)


def generate_id(avatar_folder, category, index):
    """Generate next sequential ID for avatar+category combo."""
    avatar_prefix = _avatar_prefix(avatar_folder)
    cat_prefix = CATEGORY_PREFIXES.get(category, category[:2].upper())

    prefix = f"{avatar_prefix}-{cat_prefix}-"
    max_num = 0
    for entry in index.get("briefs", []):
        if entry["id"].startswith(prefix):
            try:
                num = int(entry["id"][len(prefix):])
                max_num = max(max_num, num)
            except ValueError:
                pass

    return f"{prefix}{max_num + 1:03d}"


def add_to_index(index, brief, brief_path):
    """Add or update a brief entry in the index."""
    index["briefs"] = [b for b in index["briefs"] if b["id"] != brief["id"]]

    index["briefs"].append({
        "id": brief["id"],
        "file": brief_path,
        "avatar": brief["avatar"],
        "category": brief["category"],
        "format": brief.get("format"),
        "status": brief["status"],
        "name": brief["name"],
        "tags": brief.get("tags", []),
        "created": brief["created"],
    })

    index["briefs"].sort(key=lambda b: b["id"])


def find_brief_path(brief_id, index):
    """Find the file path for a brief by ID."""
    for entry in index.get("briefs", []):
        if entry["id"] == brief_id:
            return entry["file"]
    return None


# --- Commands ---

def cmd_create(args):
    category = args.category.lower()
    if category not in ALL_CATEGORIES:
        print(f"Error: Invalid category '{category}'. Must be one of: {', '.join(sorted(ALL_CATEGORIES))}")
        sys.exit(1)

    avatar = args.avatar
    avatar_folder = resolve_avatar_folder(avatar, category)

    index = load_index()
    brief_id = generate_id(avatar_folder, category, index)

    brand = BRAND_NAME or "my_brand"

    brief = {
        "$schema": "brief-v1",
        "id": brief_id,
        "name": args.name,
        "version": 1,
        "brand": brand,
        "avatar": avatar if category not in BRAND_CATEGORIES else "_brand",
        "category": category,
        "format": args.format or "4:5",
        "status": "draft",
        "created": now_iso(),
        "updated": now_iso(),
        "visual": {
            "description": "",
            "prompt": "",
            "negative_prompt": "",
            "image_input": [],
            "image_input_guide": "",
            "api_parameters": {
                "aspect_ratio": args.format or "4:5",
                "resolution": "1K",
                "output_format": "jpg"
            }
        },
        "copy": {
            "primary_text": "",
            "headline": "",
            "description": ""
        },
        "outputs": {
            "local_image": None,
            "cloudinary_url": None
        },
        "feedback": [],
        "tags": [],
        "notes": ""
    }

    safe_name = args.name.lower().replace(" ", "-").replace("/", "-")
    brief_path = f"{avatar_folder}/{category}/{brief_id}_{safe_name}.json"

    save_brief(brief, brief_path)
    add_to_index(index, brief, brief_path)
    save_index(index)

    print(f"Created brief: {brief_id}")
    print(f"  File: briefs/{brief_path}")
    print(f"  Avatar: {avatar}")
    print(f"  Category: {category}")
    print(f"  Status: draft")


def cmd_list(args):
    index = load_index()
    briefs = index.get("briefs", [])

    if args.avatar:
        briefs = [b for b in briefs if b["avatar"] == args.avatar]
    if args.category:
        briefs = [b for b in briefs if b["category"] == args.category.lower()]
    if args.status:
        briefs = [b for b in briefs if b["status"] == args.status.lower()]
    if args.tag:
        briefs = [b for b in briefs if args.tag.lower() in [t.lower() for t in b.get("tags", [])]]

    if not briefs:
        print("No briefs found matching filters.")
        return

    print(f"{'ID':<15} {'Category':<12} {'Avatar':<28} {'Status':<16} {'Name'}")
    print("-" * 95)
    for b in briefs:
        print(f"{b['id']:<15} {b['category']:<12} {b['avatar']:<28} {b['status']:<16} {b['name']}")

    print(f"\nTotal: {len(briefs)} briefs")


def cmd_get(args):
    index = load_index()
    brief_path = find_brief_path(args.brief_id, index)

    if not brief_path:
        print(f"Error: Brief '{args.brief_id}' not found in index.")
        sys.exit(1)

    brief = load_brief(brief_path)
    print(json.dumps(brief, indent=2, ensure_ascii=False))


def cmd_update_status(args):
    new_status = args.status.lower()
    if new_status not in VALID_STATUSES:
        print(f"Error: Invalid status '{new_status}'. Must be one of: {', '.join(sorted(VALID_STATUSES))}")
        sys.exit(1)

    index = load_index()
    brief_path = find_brief_path(args.brief_id, index)

    if not brief_path:
        print(f"Error: Brief '{args.brief_id}' not found in index.")
        sys.exit(1)

    brief = load_brief(brief_path)

    brief["feedback"].append({
        "status": new_status,
        "comment": args.comment or "",
        "timestamp": now_iso()
    })

    brief["status"] = new_status
    brief["updated"] = now_iso()

    save_brief(brief, brief_path)
    add_to_index(index, brief, brief_path)
    save_index(index)

    print(f"Updated {args.brief_id} -> {new_status}")
    if args.comment:
        print(f"  Comment: {args.comment}")


def cmd_export_prompt(args):
    """Export the visual block as a standalone prompt JSON for generate_kie.py."""
    index = load_index()
    brief_path = find_brief_path(args.brief_id, index)

    if not brief_path:
        print(f"Error: Brief '{args.brief_id}' not found in index.")
        sys.exit(1)

    brief = load_brief(brief_path)
    visual = brief.get("visual", {})

    prompt_data = {
        "prompt": visual.get("prompt", ""),
        "negative_prompt": visual.get("negative_prompt", ""),
        "image_input": visual.get("image_input", []),
        "api_parameters": visual.get("api_parameters", {})
    }

    if "slides" in visual:
        print(json.dumps(visual["slides"], indent=2, ensure_ascii=False))
    else:
        print(json.dumps(prompt_data, indent=2, ensure_ascii=False))


def cmd_reindex(args):
    """Rebuild _index.json by scanning all brief files."""
    index = {"version": 1, "updated": None, "briefs": []}

    count = 0
    for root, dirs, files in os.walk(BRIEFS_DIR):
        for f in files:
            if f.endswith(".json") and f != "_index.json":
                rel_path = os.path.relpath(os.path.join(root, f), BRIEFS_DIR)
                try:
                    brief = load_brief(rel_path)
                    if "$schema" in brief and brief.get("id"):
                        add_to_index(index, brief, rel_path)
                        count += 1
                except (json.JSONDecodeError, KeyError) as e:
                    print(f"  Warning: Skipping {rel_path}: {e}")

    save_index(index)
    print(f"Reindexed {count} briefs")


# --- Main ---

def main():
    parser = argparse.ArgumentParser(description="Brief Manager — CRUD for ad briefs")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    p_create = subparsers.add_parser("create", help="Create a new brief")
    p_create.add_argument("--avatar", required=True, help="Avatar name (e.g. the_budget_buyer)")
    p_create.add_argument("--category", required=True, help=f"Category slug ({', '.join(sorted(ALL_CATEGORIES))})")
    p_create.add_argument("--name", required=True, help="Short descriptive name")
    p_create.add_argument("--format", default=None, help="Aspect ratio (default: 4:5)")

    p_list = subparsers.add_parser("list", help="List briefs with optional filters")
    p_list.add_argument("--avatar", help="Filter by avatar")
    p_list.add_argument("--category", help="Filter by category")
    p_list.add_argument("--status", help="Filter by status")
    p_list.add_argument("--tag", help="Filter by tag")

    p_get = subparsers.add_parser("get", help="Get full brief by ID")
    p_get.add_argument("brief_id", help="Brief ID (e.g. BR-PR-001)")

    p_status = subparsers.add_parser("update-status", help="Update brief status")
    p_status.add_argument("brief_id", help="Brief ID")
    p_status.add_argument("status", help="New status (draft, generating, review, needs_revision, approved, rejected)")
    p_status.add_argument("comment", nargs="?", default="", help="Optional feedback comment")

    p_export = subparsers.add_parser("export-prompt", help="Export visual block as prompt JSON")
    p_export.add_argument("brief_id", help="Brief ID")

    subparsers.add_parser("reindex", help="Rebuild index from all brief files")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "create": cmd_create,
        "list": cmd_list,
        "get": cmd_get,
        "update-status": cmd_update_status,
        "export-prompt": cmd_export_prompt,
        "reindex": cmd_reindex,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()

# AdPrinter — by Adam Larson (adamsportfolio.digital)
"""Manage Cloudinary assets: list, delete, move, and add references.

Usage:
  python3 tools/manage_cloudinary.py list [folder]
  python3 tools/manage_cloudinary.py delete <public_id>
  python3 tools/manage_cloudinary.py move <public_id> <new_folder>
  python3 tools/manage_cloudinary.py add-ref <category> <local_file> [--name custom-name]

Examples:
  python3 tools/manage_cloudinary.py list mybrand/products
  python3 tools/manage_cloudinary.py add-ref editorial my_ad.png --name editorial-v1
  python3 tools/manage_cloudinary.py delete mybrand/references/offer/offer-v3
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(__file__))
from upload_image import load_env, upload
from campaign_config import ALL_CATEGORIES, BRAND_NAME

import cloudinary
import cloudinary.api
import cloudinary.uploader

REGISTRY_PATH = os.path.join(os.path.dirname(__file__), '..', 'references', 'cloudinary_registry.json')


def init_cloudinary():
    env = load_env()
    cloudinary.config(
        cloud_name=env.get('CLOUDINARY_CLOUD_NAME'),
        api_key=env.get('CLOUDINARY_API_KEY'),
        api_secret=env.get('CLOUDINARY_API_SECRET')
    )


def load_registry():
    if not os.path.isfile(REGISTRY_PATH):
        return {"references": {}, "last_updated": None}
    with open(REGISTRY_PATH, 'r') as f:
        return json.load(f)


def save_registry(registry):
    registry['last_updated'] = __import__('datetime').date.today().isoformat()
    os.makedirs(os.path.dirname(REGISTRY_PATH), exist_ok=True)
    with open(REGISTRY_PATH, 'w') as f:
        json.dump(registry, f, indent=2, ensure_ascii=False)
    print(f"Registry updated: {REGISTRY_PATH}")


def cmd_list(folder=None):
    """List assets in a Cloudinary folder."""
    init_cloudinary()
    prefix = folder or (f'{BRAND_NAME}/' if BRAND_NAME else '')
    result = cloudinary.api.resources(type='upload', max_results=500, prefix=prefix)
    resources = sorted(result['resources'], key=lambda x: x['public_id'])

    if not resources:
        print(f"No resources found in {prefix or '(root)'}")
        return

    for r in resources:
        size_kb = r.get('bytes', 0) // 1024
        print(f"  {r['public_id']}.{r['format']}  ({size_kb}KB)")
    print(f"\nTotal: {len(resources)}")


def cmd_delete(public_id):
    """Delete a resource from Cloudinary and remove from registry."""
    init_cloudinary()

    try:
        result = cloudinary.api.delete_resources([public_id])
        status = result.get('deleted', {}).get(public_id, 'not_found')
        print(f"Cloudinary: {public_id} -> {status}")
    except Exception as e:
        print(f"Error deleting from Cloudinary: {e}")
        return

    registry = load_registry()
    changed = False
    for category, refs in registry.get('references', {}).items():
        if isinstance(refs, list):
            before = len(refs)
            registry['references'][category] = [r for r in refs if public_id not in r.get('url', '')]
            if len(registry['references'][category]) < before:
                changed = True
                print(f"Removed from registry: references.{category}")

    if changed:
        save_registry(registry)


def cmd_move(public_id, new_folder):
    """Move/rename a resource in Cloudinary."""
    init_cloudinary()
    filename = public_id.split('/')[-1]
    new_id = f"{new_folder}/{filename}"

    try:
        cloudinary.uploader.rename(public_id, new_id, overwrite=True)
        print(f"Moved: {public_id} -> {new_id}")
    except Exception as e:
        print(f"Error: {e}")


def cmd_add_ref(category, local_file, custom_name=None):
    """Upload a file as a reference ad and register it."""
    if category not in ALL_CATEGORIES:
        print(f"ERROR: Invalid category '{category}'. Valid: {', '.join(sorted(ALL_CATEGORIES))}")
        sys.exit(1)

    if not os.path.exists(local_file):
        print(f"ERROR: File not found: {local_file}")
        sys.exit(1)

    brand = BRAND_NAME or "my_brand"
    folder = f"{brand}/references/{category}"

    if custom_name:
        ext = os.path.splitext(local_file)[1]
        temp_dir = os.path.dirname(local_file) or '.'
        temp_path = os.path.join(temp_dir, f"{custom_name}{ext}")
        os.rename(local_file, temp_path)
        try:
            url = upload(temp_path, folder=folder)
        finally:
            os.rename(temp_path, local_file)
    else:
        url = upload(local_file, folder=folder)

    registry = load_registry()
    refs = registry.get('references', {}).get(category, [])

    name = custom_name or os.path.splitext(os.path.basename(local_file))[0]
    new_entry = {
        "id": name,
        "url": url,
        "notes": ""
    }

    if any(r['url'] == url for r in refs):
        print(f"Already in registry: {url}")
        return

    refs.append(new_entry)
    if 'references' not in registry:
        registry['references'] = {}
    registry['references'][category] = refs
    save_registry(registry)
    print(f"\nAdded to references.{category}: {name}")
    print(f"URL: {url}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == 'list':
        folder = sys.argv[2] if len(sys.argv) > 2 else None
        cmd_list(folder)
    elif cmd == 'delete':
        if len(sys.argv) < 3:
            print("Usage: manage_cloudinary.py delete <public_id>")
            sys.exit(1)
        cmd_delete(sys.argv[2])
    elif cmd == 'move':
        if len(sys.argv) < 4:
            print("Usage: manage_cloudinary.py move <public_id> <new_folder>")
            sys.exit(1)
        cmd_move(sys.argv[2], sys.argv[3])
    elif cmd == 'add-ref':
        if len(sys.argv) < 4:
            print("Usage: manage_cloudinary.py add-ref <category> <local_file> [--name custom-name]")
            sys.exit(1)
        category = sys.argv[2]
        local_file = sys.argv[3]
        custom_name = None
        if '--name' in sys.argv:
            idx = sys.argv.index('--name')
            if idx + 1 < len(sys.argv):
                custom_name = sys.argv[idx + 1]
        cmd_add_ref(category, local_file, custom_name)
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()

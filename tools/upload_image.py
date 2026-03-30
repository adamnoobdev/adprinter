# AdPrinter — by Adam Larson (adamsportfolio.digital)
import os
import sys
import hashlib
import json
import cloudinary
import cloudinary.uploader

CACHE_FILE = os.path.join(os.path.dirname(__file__), '..', '.tmp', 'upload_cache.json')

def load_env():
    env_path = os.path.join(os.path.dirname(__file__), '..', '.env')
    env = {}
    with open(env_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, val = line.split('=', 1)
                env[key.strip()] = val.strip().strip('"\'')
    return env

def file_hash(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()

def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_cache(cache):
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, 'w') as f:
        json.dump(cache, f, indent=2)

def upload(file_path, folder=None):
    """Upload a file to Cloudinary.

    Args:
        file_path: Local path to the image file.
        folder: Optional Cloudinary folder path (e.g. 'mybrand/products').
                If not provided, uploads to root with filename as public_id.
    """
    env = load_env()

    cloud_name = env.get('CLOUDINARY_CLOUD_NAME')
    api_key = env.get('CLOUDINARY_API_KEY')
    api_secret = env.get('CLOUDINARY_API_SECRET')

    if not all([cloud_name, api_key, api_secret]):
        print("ERROR: CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET must be set in .env")
        sys.exit(1)

    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret
    )

    abs_path = os.path.abspath(file_path)
    if not os.path.exists(abs_path):
        print(f"ERROR: File not found: {abs_path}")
        sys.exit(1)

    fhash = file_hash(abs_path)
    cache = load_cache()

    if fhash in cache:
        url = cache[fhash]
        print(f"CACHED: {url}")
        return url

    filename = os.path.splitext(os.path.basename(abs_path))[0]
    if folder:
        public_id = f"{folder}/{filename}"
    else:
        public_id = filename

    print(f"Uploading {abs_path} to Cloudinary ({public_id})...")
    result = cloudinary.uploader.upload(
        abs_path,
        public_id=public_id,
        overwrite=True,
        resource_type="image"
    )

    url = result['secure_url']
    cache[fhash] = url
    save_cache(cache)

    print(f"URL: {url}")
    return url

def run():
    args = sys.argv[1:]
    folder = None
    if '--folder' in args:
        idx = args.index('--folder')
        if idx + 1 < len(args):
            folder = args[idx + 1]
            args = args[:idx] + args[idx+2:]
        else:
            print("ERROR: --folder requires a value")
            sys.exit(1)

    if not args:
        print("Usage: python upload_image.py [--folder <cloudinary_folder>] <image_file> [image_file2] ...")
        print("Example: python upload_image.py --folder mybrand/products product-shot.png")
        sys.exit(1)

    urls = []
    for path in args:
        url = upload(path, folder=folder)
        urls.append(url)

    if len(urls) == 1:
        print(f"\n{urls[0]}")
    else:
        print(f"\nAll URLs:")
        for url in urls:
            print(url)

if __name__ == "__main__":
    run()

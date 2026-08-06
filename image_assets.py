"""
Image asset integration for the slide deck pipeline.

Pulls license-cleared images from the sim-asset-repo (GitHub) using its
asset_manifest.json, with a local disk cache so a 4,400-deck batch run
downloads each image at most once.

Content JSON can request images two ways:
    "image_id": "pexels_1148820"          # exact pick (preferred --
                                          # chosen at content-generation
                                          # time from the catalog)
    "image_query": "student at computer"  # fallback tag/keyword search

Usage in a fill script:
    from image_assets import AssetLibrary
    lib = AssetLibrary()                  # fetches + caches the manifest
    path = lib.resolve(d.get("image_id"), d.get("image_query"), subject="IT")
    if path:
        replace_picture_fill(shape, path)  # from fill_logic
"""
import hashlib
import json
import os
import re
import urllib.request

MANIFEST_URL = ("https://raw.githubusercontent.com/cameronmaharaj-h13/"
                "sim-asset-repo/main/asset_manifest.json")
CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "deck-assets")


class AssetLibrary:
    def __init__(self, manifest_url=None, manifest_path=None,
                 cache_dir=None):
        # Priority: explicit arg > user-chosen source (env) > built-in repo.
        manifest_url = (manifest_url
                        or os.environ.get("DECK_IMAGE_MANIFEST_URL")
                        or MANIFEST_URL)
        cache_dir = cache_dir or CACHE_DIR
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        if manifest_path:
            manifest = json.load(open(manifest_path))
        else:
            mcache = os.path.join(cache_dir, "asset_manifest.json")
            try:
                urllib.request.urlretrieve(manifest_url, mcache)
            except Exception:
                if not os.path.exists(mcache):
                    raise
            manifest = json.load(open(mcache))
        self.assets = manifest["assets"]
        self.by_id = {a["id"]: a for a in self.assets}
        self.used = []  # for per-deck attribution

    # -- selection ---------------------------------------------------------
    def resolve(self, image_id=None, query=None, subject=None):
        """Return a local file path for the requested image, or None."""
        asset = None
        if image_id:
            asset = self.by_id.get(image_id)
        if asset is None and query:
            asset = self.search(query, subject)
        if asset is None:
            return None
        return self._fetch(asset)

    def search(self, query, subject=None):
        """Best tag/description match. Deterministic: score then id-sort,
        so the same content JSON always yields the same deck."""
        words = set(re.findall(r"[a-z]+", (query or "").lower()))
        if not words:
            return None
        pool = [a for a in self.assets
                if subject is None or a["subject"].lower() == subject.lower()]
        if not pool:
            pool = self.assets
        def score(a):
            hay = set(a.get("tags", [])) | set(
                re.findall(r"[a-z]+", a.get("description", "").lower()))
            return len(words & hay)
        best = sorted(pool, key=lambda a: (-score(a), a["id"]))
        return best[0] if best and score(best[0]) > 0 else None

    # -- fetching ----------------------------------------------------------
    def _fetch(self, asset, retries=3):
        ext = os.path.splitext(asset["path"])[1] or ".jpg"
        key = hashlib.sha1(asset["url"].encode()).hexdigest()[:16]
        local = os.path.join(self.cache_dir, key + ext)
        if not os.path.exists(local):
            import time
            req = urllib.request.Request(
                asset["url"], headers={"User-Agent": "moe-deck-pipeline/1.0"})
            for attempt in range(retries):
                try:
                    with urllib.request.urlopen(req, timeout=30) as r, \
                            open(local + ".part", "wb") as f:
                        f.write(r.read())
                    os.replace(local + ".part", local)
                    break
                except Exception:
                    if attempt == retries - 1:
                        raise
                    time.sleep(2 ** attempt)
        self.used.append(asset)
        return local

    # -- attribution -------------------------------------------------------
    def credits_lines(self):
        """Deduplicated credit lines for everything used in this deck."""
        seen, lines = set(), []
        for a in self.used:
            k = a["id"]
            if k in seen:
                continue
            seen.add(k)
            line = f"{a['id']} -- {a['source']} ({a['license']})"
            if a.get("attribution_required"):
                line += " [attribution required]"
            lines.append(line)
        return lines

# Image integration (sim-asset-repo)

## How it works
1. `asset_manifest.json` in the GitHub asset repo indexes all 459 images:
   id, raw URL, subject, source, license, dimensions, description, tags.
2. Content generation includes the per-subject catalog (id + description)
   in the prompt; the model emits `"image_id"` in slide fields. Fallback:
   `"image_query": "students at computers"` does a tag search.
3. `image_assets.AssetLibrary` resolves ids -> local cached files
   (~/.cache/deck-assets, downloaded once per image across the whole
   batch run, retry + atomic writes).
4. `fill_logic.find_photo_frame(slide)` locates the slide's photo frame
   by geometry (largest picture-filled shape 2-13in wide, so backgrounds
   and icons are never touched); `replace_picture_fill` swaps the image
   preserving the template's mask/border, with center cover-crop.
5. `write_credits` appends per-deck attribution to the last slide's
   speaker notes.

## One-time setup (Cam)
1. In the asset repo: run `python generate_asset_manifest.py` (or use
   the committed manifest), then `python caption_assets.py submit` and
   later `python caption_assets.py collect <batch_id>` -- fills
   descriptions/tags via Haiku vision Batch API using api_key.txt.
2. Commit + push `asset_manifest.json`. The pipeline fetches it from
   the repo's raw URL; until it is pushed, pass
   `AssetLibrary(manifest_path=...)` to use a local copy.

## Content generation prompt snippet
Add to the per-subject generation prompt:
    Available images for this subject (pick by id where a slide benefits
    from a visual; omit image_id to keep the template's default image):
    <id>: <description>   (one line per asset, filtered to the subject)
The model should add "image_id" inside the slide's fields object.

## Wiring status
- IT: wired (introduction + real_world_application slides).
- Other subjects: call the same `_maybe_image(slide, None, fields)`
  pattern from IT's fill.py after filling each slide's text. Discovery
  is generic; no per-template shape names needed.

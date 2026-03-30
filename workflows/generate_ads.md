# Ad Generation Workflow

## Objective
Generate high-quality ad creatives using Kie.ai (Nano Banana 2) based on structured briefs. Each ad goes through: create brief -> fill brief -> generate image -> review -> iterate.

## Prerequisites
- `.env` configured with KIE_API_KEY and Cloudinary credentials
- `workflows/brand_brain.md` exists (created during onboarding)
- Product images uploaded to Cloudinary (URLs available)

## Step 1: Read Brand Context
Before creating any ad, ALWAYS read:
1. `workflows/brand_brain.md` — brand positioning, audience, voice, creative learnings
2. `workflows/prompt_library.md` — validated prompt templates
3. `references/cloudinary_registry.json` — available reference ads (if exists)

## Step 2: Create Brief
```bash
python3 tools/brief_manager.py create --avatar <avatar_name> --category <category> --name "<short-name>"
```

Categories:
- **Brand-level** (same for all audiences): `promo`, `static`
- **Avatar-level** (persona-specific): `editorial`, `native`, `founder`, `ugc`

Use `_brand` as avatar for brand-level categories.

## Step 3: Fill the Brief
Edit the created JSON file and fill in:

**Visual block:**
- `prompt` — Dense, specific narrative description. Be extremely detailed about composition, lighting, products, text, colors.
- `negative_prompt` — Comma-separated list of things to avoid (e.g., "blurry, low quality, ceramic cup, dark background")
- `image_input` — Array of Cloudinary URLs for product references, brand assets, and composition references
- `api_parameters` — aspect_ratio (default "4:5"), resolution (default "1K"), output_format (default "jpg")

**Copy block:**
- `primary_text` — Main ad copy (for Meta Ads, this is the text above the image)
- `headline` — Short punchy headline (shown below image)
- `description` — One-line description

### Prompt writing rules:
1. **Start from prompt_library.md templates** when available — use `{{VARIABLE}}` placeholders
2. **Always include product Cloudinary URLs** as `image_input` — this is how Nano Banana 2 knows what your product looks like
3. **Be microscopic in detail** — specify exact colors, materials, lighting direction, camera settings
4. **Include brand assets** (typography, color palette) in `image_input` when text appears in the image
5. **Use the negative_prompt** aggressively — block common AI artifacts and unwanted elements

## Step 4: Generate Image
```bash
python3 tools/generate_from_brief.py <BRIEF_ID>
```

This will:
1. Extract the visual block from the brief
2. Send it to Kie.ai (Nano Banana 2)
3. Save the image to `.tmp/campaigns/<avatar>/images/<category>/`
4. Update the brief status to "review"

For carousel/multi-slide briefs:
```bash
python3 tools/generate_from_brief.py <BRIEF_ID> --slide 1
python3 tools/generate_from_brief.py <BRIEF_ID> --slide 2
```

## Step 5: Review
Show the generated image to the user. Options:
- **Start the gallery**: `python3 tools/gallery.py` → http://localhost:8765
- **Open the image file** directly from `.tmp/campaigns/`

Get feedback and update status:
```bash
python3 tools/brief_manager.py update-status <BRIEF_ID> approved "Looks great"
python3 tools/brief_manager.py update-status <BRIEF_ID> needs_revision "Make the product bigger"
python3 tools/brief_manager.py update-status <BRIEF_ID> rejected "Wrong style entirely"
```

## Step 6: Iterate
If revisions needed:
1. **Copy the prompt exactly** — change ONLY what the feedback specifies
2. Never rewrite the entire prompt from scratch
3. Regenerate: `python3 tools/generate_from_brief.py <BRIEF_ID>`
4. After multiple iterations, distill learnings into `workflows/brand_brain.md` under `## Creative Learnings`

## Step 7: Organize & Browse
List all briefs:
```bash
python3 tools/brief_manager.py list
python3 tools/brief_manager.py list --category ugc --status approved
```

Browse in gallery:
```bash
python3 tools/gallery.py
```

## Image Input Best Practices
Every prompt should include relevant Cloudinary URLs as `image_input`:

1. **Product shots** (mandatory) — your actual product images
2. **Brand assets** (when text in image) — typography specimen, color palette, logo
3. **Reference ads** (recommended) — composition/mood guidance from references/
4. **Lifestyle/mood** (optional) — grounding images for realistic scenes

## Resolution
Always use **1K** as default. Only upgrade to 2K/4K for final approved versions if needed.

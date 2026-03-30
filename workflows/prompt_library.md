# Prompt Library — Reusable Templates

These templates use `{{VARIABLE}}` placeholders. Replace them with your brand-specific details.

---

## UGC / Native Organic

**Format:** 1:1
**Style:** Mobile selfie, authentic, deep focus

```json
{
  "prompt": "First-person selfie taken FROM the front camera of a smartphone. The viewer IS the phone screen. A {{GENDER}} aged {{AGE_RANGE}} with {{APPEARANCE_DETAILS}} looks directly into the camera with a relaxed slight smile. {{CLOTHING_DESCRIPTION}}. Holds {{PRODUCT_DESCRIPTION}} in their other hand. Arm slightly extended forward in classic selfie pose. Behind them a clean, tidy modern apartment {{ROOM}} — {{ROOM_DETAILS}}. Deep focus throughout the image, f/8 aperture, everything sharp like a phone camera. No bokeh. No blurry background. Natural warm daylight. No text, no graphics, no logos anywhere in image. Authentic, candid, real feeling photograph.",
  "negative_prompt": "shallow depth of field, bokeh, blurry background, professional lighting, studio lighting, text, graphics, logos, watermark, oversaturated, HDR, filter, professional camera look",
  "image_input": [
    "{{PRODUCT_CLOUDINARY_URL}}"
  ],
  "api_parameters": {
    "aspect_ratio": "1:1",
    "resolution": "1K",
    "output_format": "jpg"
  }
}
```

**Variables:**
| Variable | Example |
|----------|---------|
| `{{GENDER}}` | man, woman |
| `{{AGE_RANGE}}` | 28-35, 32-42 |
| `{{APPEARANCE_DETAILS}}` | light stubble and short brown hair |
| `{{CLOTHING_DESCRIPTION}}` | wearing a plain dark grey t-shirt |
| `{{PRODUCT_DESCRIPTION}}` | a glass of fresh juice |
| `{{ROOM}}` | kitchen, living room |
| `{{ROOM_DETAILS}}` | white countertops, stainless steel kettle |
| `{{PRODUCT_CLOUDINARY_URL}}` | Your product image URL from Cloudinary |

---

## News Editorial

**Format:** 4:5
**Style:** Article headline + dramatic product photo

```json
{
  "prompt": "Professional news editorial style ad. Split layout: top 40% is pure white background with large bold headline text '{{HEADLINE}}' in clean geometric sans-serif font, taking up most of the white space. Bottom 60% is a dramatic, moody close-up photograph of {{PRODUCT_DESCRIPTION}} with {{LIGHTING_DESCRIPTION}}. The product fills the frame with rich detail and texture. Cinematic color grading. Deep focus f/5.6. Professional editorial photography feel. No logos, no cluttered graphics.",
  "negative_prompt": "busy, cluttered, amateur, low quality, blurry, too many elements, neon, gradients, 3D effects",
  "image_input": [
    "{{PRODUCT_CLOUDINARY_URL}}",
    "{{TYPOGRAPHY_CLOUDINARY_URL}}"
  ],
  "api_parameters": {
    "aspect_ratio": "4:5",
    "resolution": "1K",
    "output_format": "jpg"
  }
}
```

---

## Promo / Offer

**Format:** 4:5
**Style:** Minimalist, price-focused, premium feel

```json
{
  "prompt": "Ultra-minimalist branded ad on a {{BACKGROUND_COLOR}} background. Center of image: {{PRODUCT_DESCRIPTION}}. Above the product: enormous bold {{TEXT_COLOR}} headline text '{{PRICE_OR_OFFER}}' in clean geometric sans-serif, taking up at least 30% of the image width. Below that in smaller but still large bold text: '{{SUBHEADLINE}}'. Below the product: a single line of {{SUBTEXT_COLOR}} text '{{TAGLINE}}'. Apple-level whitespace everywhere. Nothing else. No clutter. Warm soft side lighting with gentle shadows. Deep focus f/8. Premium, confident feel. The simplicity IS the statement.",
  "negative_prompt": "busy, cluttered, multiple products, dark background, neon, serif font, italic, small text, too many elements, bokeh, shallow depth of field, CGI, 3D render, watermark",
  "image_input": [
    "{{PRODUCT_CLOUDINARY_URL}}",
    "{{TYPOGRAPHY_CLOUDINARY_URL}}",
    "{{COLOR_PALETTE_CLOUDINARY_URL}}"
  ],
  "api_parameters": {
    "aspect_ratio": "4:5",
    "resolution": "1K",
    "output_format": "jpg"
  }
}
```

---

## Comparison

**Format:** 1:1
**Style:** Side-by-side value comparison

```json
{
  "prompt": "Clean modern infographic style ad on a warm neutral background. Two columns side by side. Left column: '{{LEFT_LABEL}}' with key stats listed below — {{LEFT_STATS}}. Right column: '{{RIGHT_LABEL}}' with your product looking vibrant and appealing, stats listed — {{RIGHT_STATS}}. At the bottom center: '{{BOTTOM_LINE}}' in bold. Clean sans-serif typography throughout. Professional graphic design layout. Minimalist and impactful. No before/after framing.",
  "negative_prompt": "cluttered, messy, low quality, blurry text, hard to read, too many elements, amateur design, neon, 3D effects, before after",
  "image_input": [
    "{{PRODUCT_CLOUDINARY_URL}}"
  ],
  "api_parameters": {
    "aspect_ratio": "1:1",
    "resolution": "1K",
    "output_format": "jpg"
  }
}
```

---

## Social Proof

**Format:** 4:5
**Style:** Review testimonials, stats-focused

```json
{
  "prompt": "Clean social proof ad on a {{BACKGROUND_COLOR}} background. Large star rating '{{RATING}}' at the top with star icons. Below: 3-4 short customer review quotes in clean sans-serif typography, each attributed to a name. Below the reviews: key stats in bold — '{{STAT_1}}', '{{STAT_2}}', '{{STAT_3}}'. Each stat has a checkmark icon. Product image subtly placed at the bottom. Professional, trustworthy, clean design.",
  "negative_prompt": "cluttered, busy, too many elements, hard to read, amateur, neon, gradients",
  "image_input": [
    "{{PRODUCT_CLOUDINARY_URL}}"
  ],
  "api_parameters": {
    "aspect_ratio": "4:5",
    "resolution": "1K",
    "output_format": "jpg"
  }
}
```

---

## Tips for All Templates

1. **Always include product Cloudinary URLs** — this is how the model knows what your product looks like
2. **Add brand typography and color palette URLs** when text appears in the image
3. **Add reference ad URLs** from your references/ folder for composition guidance
4. **Be specific about text** — spell out exactly what words should appear and how large
5. **The negative_prompt matters** — use it to block common AI artifacts specific to your product category

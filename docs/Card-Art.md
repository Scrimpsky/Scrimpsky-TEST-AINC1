# Adventures Inc. card art

Use the Stag illustration (D2-DRU-CMP-01) as the visual reference for every generation. Keep the original with the source artwork.

## Illustration

- Use bold, tapered dark outlines, saturated colors, angular cel shading and warm rim light. Keep surface texture simple.
- Show the distinctive action or item prominently. Keep recurring heroes recognizable. Vary the viewpoint, environment and lighting between cards.
- Make a single square, a pair of squares, or a 2 × 2 grid at most. Each panel must be independent, with no text, gutters, borders or card graphics.
- Leave headroom and keep the focal point within the center 80%. The Studio window crops the top and bottom of square art.
- Keep at least 600 native pixels on each side after separating panels. Prefer single illustrations for fine detail. Enlarging a tiny source does not restore detail.

## Production

1. Save lossless illustration PNGs separately, named by stable ID. Keep the Studio catalog JSON with the source files.
2. Render every finished face through Adventures Studio v23 at 1097 × 1536. Preserve text, card ID, classification, effects and border during art changes. Use the crop controls to keep focal details clear.
3. Check the complete face at both thumbnail and zoom size. Look for neighboring panel bleed, stray lettering, cropped faces and text overflow.
4. Package high quality WebP game copies in a versioned folder. Map by ID in js/card_rules.js and update the script version in index.html. Preserve existing artist overrides in js/card_faces.js. Keep older files available for rollback.
5. Run tests/studio_faces.py against the local game. Verify the deck builder and zoom use the same image. Check both a newly created character and an existing save at the table before release.

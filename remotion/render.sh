#!/bin/bash
# Render all demo videos and optimize with ffmpeg
# Usage: cd remotion && bash render.sh

set -e

OUT_DIR="../frontend/public/videos"
POSTER_DIR="../frontend/public/videos/posters"
mkdir -p "$OUT_DIR" "$POSTER_DIR"

COMPOSITIONS=(
  "HeroOverview:hero-overview"
  "ExpertAnalysis:expert-analysis"
  "OfferGeneration:offer-generation"
  "PostGeneration:post-generation"
  "ObjectionsHandling:objections"
  "ExpertSearch:expert-search"
)

for entry in "${COMPOSITIONS[@]}"; do
  ID="${entry%%:*}"
  NAME="${entry##*:}"

  echo "=== Rendering $ID → $NAME.mp4 ==="
  npx remotion render "$ID" "/tmp/remotion-${NAME}-raw.mp4"

  echo "=== Compressing $NAME.mp4 ==="
  ffmpeg -y -i "/tmp/remotion-${NAME}-raw.mp4" \
    -c:v libx264 -crf 23 -preset slow \
    -c:a aac -b:a 128k \
    -movflags +faststart \
    "$OUT_DIR/${NAME}.mp4"

  echo "=== Generating poster for $NAME ==="
  ffmpeg -y -i "$OUT_DIR/${NAME}.mp4" \
    -ss 3 -frames:v 1 \
    -q:v 2 \
    "$POSTER_DIR/${NAME}.jpg"

  rm -f "/tmp/remotion-${NAME}-raw.mp4"
  echo "=== Done: $NAME ==="
  echo ""
done

echo "All videos rendered and optimized!"
ls -lh "$OUT_DIR"/*.mp4

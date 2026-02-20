"""Image annotation engine: project constellations onto star field photos."""

import json
import logging
from functools import lru_cache
from pathlib import Path

from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
import astropy.units as u
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"

# Drawing style constants (base values at 1080p reference)
LINE_COLOR_GLOW = (0, 255, 255, 40)   # cyan, low alpha for glow
LINE_COLOR_CORE = (0, 255, 255, 180)  # cyan, high alpha for core
LABEL_COLOR = (0, 255, 255, 220)
_REF_SIZE = 1080  # reference short-edge for scaling


def _scale_factor(width: int, height: int) -> float:
    """Compute drawing scale factor based on image resolution."""
    short_edge = min(width, height)
    return max(short_edge / _REF_SIZE, 0.5)


@lru_cache(maxsize=1)
def _load_constellations() -> dict:
    """Load constellation line data from JSON, cached after first call."""
    path = DATA_DIR / "constellations.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _try_load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Try to load a TrueType font, fall back to default."""
    for font_path in [
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]:
        try:
            return ImageFont.truetype(font_path, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def annotate_image(image_path: str | Path, wcs_header: fits.Header) -> Path:
    """Draw constellation lines on the image and save annotated version.

    Args:
        image_path: Path to the original image.
        wcs_header: FITS header with WCS information from plate solving.

    Returns:
        Path to the annotated output image (PNG).
    """
    image_path = Path(image_path)
    constellations = _load_constellations()
    wcs = WCS(wcs_header)

    # Open original image and convert to RGBA
    original = Image.open(image_path).convert("RGBA")
    width, height = original.size

    # Scale drawing parameters to image resolution
    sf = _scale_factor(width, height)
    glow_width = max(round(6 * sf), 2)
    core_width = max(round(2 * sf), 1)
    font_size = max(round(16 * sf), 12)
    label_offset_x = round(8 * sf)
    label_offset_y = round(12 * sf)

    # Create transparent overlay for glow effect
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)

    # Create transparent overlay for core lines
    core_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    core_draw = ImageDraw.Draw(core_layer)

    # Create transparent overlay for labels
    label_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    label_draw = ImageDraw.Draw(label_layer)
    font = _try_load_font(font_size)

    margin = -50  # allow points slightly outside the frame

    for abbr, data in constellations.items():
        name = data["name"]
        lines = data["lines"]
        drawn_any = False
        px_sum_x, px_sum_y, px_count = 0.0, 0.0, 0

        for segment in lines:
            (ra1, dec1), (ra2, dec2) = segment

            coord1 = SkyCoord(ra=ra1 * u.deg, dec=dec1 * u.deg)
            coord2 = SkyCoord(ra=ra2 * u.deg, dec=dec2 * u.deg)

            px1 = wcs.world_to_pixel(coord1)
            px2 = wcs.world_to_pixel(coord2)

            x1, y1 = float(px1[0]), float(px1[1])
            x2, y2 = float(px2[0]), float(px2[1])

            # Check if at least one endpoint is within the image bounds
            if not (
                (margin <= x1 <= width - margin and margin <= y1 <= height - margin)
                or (margin <= x2 <= width - margin and margin <= y2 <= height - margin)
            ):
                continue

            # Draw glow line (wider, semi-transparent)
            glow_draw.line([(x1, y1), (x2, y2)], fill=LINE_COLOR_GLOW, width=glow_width)
            # Draw core line
            core_draw.line([(x1, y1), (x2, y2)], fill=LINE_COLOR_CORE, width=core_width)

            drawn_any = True
            for x, y in [(x1, y1), (x2, y2)]:
                if 0 <= x <= width and 0 <= y <= height:
                    px_sum_x += x
                    px_sum_y += y
                    px_count += 1

        # Draw constellation name label at centroid of visible points
        if drawn_any and px_count > 0:
            cx = px_sum_x / px_count
            cy = px_sum_y / px_count
            label_draw.text(
                (cx + label_offset_x, cy - label_offset_y),
                name,
                fill=LABEL_COLOR,
                font=font,
            )

    # Composite all layers
    result = Image.alpha_composite(original, glow_layer)
    result = Image.alpha_composite(result, core_layer)
    result = Image.alpha_composite(result, label_layer)

    # Save as PNG
    output_path = image_path.with_name(f"{image_path.stem}_annotated.png")
    result.save(str(output_path), "PNG")
    logger.info("Annotated image saved to %s", output_path)
    return output_path

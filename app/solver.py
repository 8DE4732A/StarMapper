"""Astrometry.net API wrapper for plate solving star field images."""

import os
import logging
from pathlib import Path

from astropy.io import fits

logger = logging.getLogger(__name__)

API_KEY = os.environ.get("ASTROMETRY_API_KEY", "")
SOLVE_TIMEOUT = 300  # seconds


def solve_image(image_path: str | Path) -> fits.Header | None:
    """Submit an image to Astrometry.net and return the WCS header.

    Args:
        image_path: Path to the image file (JPEG or PNG).

    Returns:
        A FITS Header containing WCS information, or None on failure.
    """
    from astroquery.astrometry_net import AstrometryNet

    if not API_KEY:
        raise RuntimeError(
            "ASTROMETRY_API_KEY environment variable is not set. "
            "Register at https://nova.astrometry.net to get a key."
        )

    ast = AstrometryNet()
    ast.api_key = API_KEY

    image_path = Path(image_path)
    logger.info("Submitting %s to Astrometry.net ...", image_path.name)

    try:
        wcs_header = ast.solve_from_image(
            str(image_path),
            solve_timeout=SOLVE_TIMEOUT,
            force_image_upload=True,
        )
    except Exception:
        logger.exception("Astrometry.net solve failed")
        return None

    if wcs_header is None or len(wcs_header) == 0:
        logger.warning("Astrometry.net returned empty header for %s", image_path.name)
        return None

    logger.info("Solve succeeded for %s", image_path.name)
    return wcs_header

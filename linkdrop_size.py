"""Screen sizing helpers (Qt logical pixels, not hardware pixels)."""
import math


def cm_pixels(dpi):
    """Round up to approximately one centimetre using logical physical DPI."""
    if not math.isfinite(dpi) or not 20 <= dpi <= 1000:
        dpi = 96.0
    return math.ceil(dpi / 2.54)


def resize_margin(width, height):
    """Keep a usable centre area even when the drop target is very small."""
    return max(2, min(8, min(width, height) // 6))


def enough_visible(width, height, visible_width, visible_height):
    return (visible_width >= min(60, max(1, (width + 1) // 2))
            and visible_height >= min(40, max(1, (height + 1) // 2)))

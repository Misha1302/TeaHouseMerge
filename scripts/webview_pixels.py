"""Independent visual oracle for the native Android board screenshot.

The exact board-outline color locates the square grid, and solid sprite fill
colors, with a small antialias tolerance, identify occupied cells. App DOM,
accessibility labels and CDP screenshot APIs are not used by this oracle.
"""
from PIL import Image, ImageChops

BOARD_COLOR = (158, 121, 87)  # style.css .board-wrap
SPRITE_COLORS = {
    "leaf": (120, 166, 106),  # src/presentation/art.ts
    "pot": (226, 167, 110),
}
COLOR_TOLERANCE = 5


def _mask(rgb, color, tolerance):
    masks = [channel.point([255 if abs(value - target) <= tolerance else 0
                            for value in range(256)])
             for channel, target in zip(rgb.split(), color)]
    return ImageChops.multiply(ImageChops.multiply(*masks[:2]), masks[2])


def board_pixels(path, cell_index):
    """Verify and describe the two leaves and pot in their expected grid cells.

    Bounds are PNG pixel coordinates (left, top, right-exclusive,
    bottom-exclusive). The moving leaf's expected cell comes from the shared
    workload's deterministic state, not from any observed sprite.
    """
    if type(cell_index) is not int or not 0 <= cell_index < 16 or cell_index in (1, 2, 15):
        raise ValueError(f"Invalid moving leaf cell: {cell_index}")

    with Image.open(path) as image:
        if image.format != "PNG":
            raise ValueError(f"Expected a PNG: {path}")
        rgba = image.convert("RGBA")
        rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
    board = _mask(rgb, BOARD_COLOR, 0)
    bounds = board.getbbox()
    if not bounds:
        raise ValueError(f"Board outline missing: {path}")
    left, top, right, bottom = bounds
    width, height = right - left, bottom - top
    if min(width, height) < 80 or abs(width - height) > .06 * max(width, height):
        raise ValueError(f"Board is not a visible square: {bounds}")
    if board.histogram()[255] < width * height * .04:
        raise ValueError(f"Insufficient board outline pixels: {path}")

    expected = {"leaf": {cell_index, 1}, "pot": {2}}
    found = {}
    for kind, color in SPRITE_COLORS.items():
        mask = _mask(rgb, color, COLOR_TOLERANCE)
        pixels = {}
        for index in range(16):
            x, y = index % 4, index // 4
            x1, x2 = (round(left + width * col / 4) for col in (x, x + 1))
            y1, y2 = (round(top + height * row / 4) for row in (y, y + 1))
            cell = mask.crop((x1, y1, x2, y2))
            count = cell.histogram()[255]
            area = (x2 - x1) * (y2 - y1)
            if index not in expected[kind]:
                if count >= max(12, area * .003):
                    raise ValueError(f"Unexpected {kind} pixels in cell {index}: {count}")
                continue
            minimum = max(50, area * .02)
            if count < minimum:
                raise ValueError(f"Missing {kind} pixels in cell {index}: {count} < {minimum}")
            a, b, c, d = cell.getbbox()
            if c - a < .10 * (x2 - x1) or d - b < .10 * (y2 - y1):
                raise ValueError(f"{kind} shape too small in cell {index}")
            # Each sprite must be contained inside its own cell rather than
            # merged with a neighbouring similarly coloured shape.
            if a <= 1 or b <= 1 or c >= x2 - x1 - 1 or d >= y2 - y1 - 1:
                raise ValueError(f"{kind} touches cell boundary in cell {index}")
            pixels[str(index)] = {"pixels": count, "bounds": [a+x1, b+y1, c+x1, d+y1]}
        found[kind] = pixels

    return {"width": rgb.width, "height": rgb.height, "boardBounds": list(bounds),
            "sprites": found}

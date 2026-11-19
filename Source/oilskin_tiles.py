"""Numbered rectangular atlas cells, counted across each row from the top left."""

from numbers import Integral
import re

from PIL import Image


MAX_AXIS = 64


def _integer(value):
    return isinstance(value, Integral) and not isinstance(value, bool)


def _check_grid(size, columns, rows):
    width, height = size
    if not all(_integer(n) for n in (width, height, columns, rows)):
        raise ValueError("Image and grid dimensions must be integers.")
    if not (1 <= columns <= min(width, MAX_AXIS) and 1 <= rows <= min(height, MAX_AXIS)):
        raise ValueError("Use 1 to 64 columns and rows, with at least one pixel in each cell.")


def cell_bounds(size, columns, rows, index):
    """Return (left, top, right, bottom); right and bottom are exclusive."""
    _check_grid(size, columns, rows)
    if not _integer(index) or not 1 <= index <= columns * rows:
        raise ValueError(f"Cell number must be between 1 and {columns * rows}.")
    width, height = size
    row, column = divmod(index - 1, columns)
    return (column * width // columns, row * height // rows,
            (column + 1) * width // columns, (row + 1) * height // rows)


def cell_at(size, columns, rows, x, y):
    """Return the one-based cell containing integer pixel (x, y)."""
    _check_grid(size, columns, rows)
    width, height = size
    if not (_integer(x) and _integer(y) and 0 <= x < width and 0 <= y < height):
        raise ValueError(f"Pixel ({x}, {y}) falls outside the atlas or is not an integer.")
    # Inverse of the floor-rounded boundaries used by cell_bounds.
    column = ((x + 1) * columns - 1) // width
    row = ((y + 1) * rows - 1) // height
    return row * columns + column + 1


def parse_cells(spec):
    """Parse a comma/space separated sequence of cell IDs or inclusive ranges."""
    spec = re.sub(r"\s*-\s*", "-", spec.strip())
    if not re.fullmatch(r"[0-9]+(?:-[0-9]+)?(?:(?:\s*,\s*|\s+)[0-9]+(?:-[0-9]+)?)*", spec):
        raise ValueError("Enter cell numbers or ranges, for example: 1,3-5 7")
    cells = set()
    for token in re.split(r"[,\s]+", spec):
        left, _, right = token.partition("-")
        start, end = int(left), int(right or left)
        if not 1 <= start <= end <= MAX_AXIS * MAX_AXIS:
            raise ValueError(f"Invalid atlas cell range: {token}")
        cells.update(range(start, end + 1))
    return sorted(cells)


def paint_cells(mask, columns, rows, indices, value=255):
    """Paint complete cells, preserving pixels in every other cell."""
    _check_grid(mask.size, columns, rows)
    if mask.mode != "L" or not _integer(value) or not 0 <= value <= 255:
        raise ValueError("Painting requires a grayscale L mask and a value from 0 to 255.")
    # Validate all indices before changing an existing mask.
    boxes = [cell_bounds(mask.size, columns, rows, index) for index in indices]
    for box in boxes:
        mask.paste(int(value), box)


def tile_mask(size, columns, rows, indices):
    """Create a grayscale mask with the selected cells set to white."""
    _check_grid(size, columns, rows)
    mask = Image.new("L", size, 0)
    paint_cells(mask, columns, rows, indices)
    return mask

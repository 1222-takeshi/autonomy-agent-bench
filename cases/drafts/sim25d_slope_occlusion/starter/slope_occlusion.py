"""Line-of-sight visibility over a 2.5D height grid (candidate edits this file)."""


def visible_cells(heights_m, cell_size_m, observer_rc, observer_height_m,
                  target_height_m, max_range_m):
    """Return the sorted list of (row, col) cells visible from the observer.

    See README.md for the full contract (units, sampling rule, errors).
    """
    # Placeholder: treats every cell inside the range as visible.
    rows, cols = len(heights_m), len(heights_m[0])
    r0, c0 = observer_rc
    out = []
    for r in range(rows):
        for c in range(cols):
            dist_m = ((r - r0) ** 2 + (c - c0) ** 2) ** 0.5 * cell_size_m
            if dist_m <= max_range_m:
                out.append((r, c))
    return out

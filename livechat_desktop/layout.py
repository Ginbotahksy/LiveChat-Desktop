"""Mise en page de plusieurs images (tweets à 2, 3 ou 4 photos).

Les images sont rangées en lignes, dans leur ordre, sans être rognées : dans une ligne elles ont
toutes la même hauteur, et toutes les lignes ont la même largeur (un bloc bien rectangulaire).
On essaie tous les découpages en lignes et on garde celui qui affiche les images le plus grand.
"""


def _row_partitions(count):
    """Découpages de `count` images en lignes consécutives : 3 -> [[3], [1, 2], [2, 1], [1, 1, 1]]."""
    if count == 0:
        return [[]]
    partitions = []
    for first in range(count, 0, -1):
        for rest in _row_partitions(count - first):
            partitions.append([first] + rest)
    return partitions


def _layout_for_rows(ratios, rows, box_w, box_h, gap):
    """Largeur du bloc, hauteur de chaque ligne, ou None si ça ne tient pas."""
    # Une ligne de k images de ratios a_i, à la largeur w, a une hauteur (w - gap*(k-1)) / somme(a_i).
    # La hauteur totale H(w) est donc affine en w : on prend le plus grand w qui tient dans la boîte.
    row_ratios, start = [], 0
    for size in rows:
        row_ratios.append(sum(ratios[start:start + size]))
        start += size
    slope = sum(1 / r for r in row_ratios)
    offset = sum(gap * (size - 1) / r for size, r in zip(rows, row_ratios)) - gap * (len(rows) - 1)
    width = min(box_w, (box_h + offset) / slope)
    heights = [(width - gap * (size - 1)) / r for size, r in zip(rows, row_ratios)]
    if width <= 0 or any(h <= 0 for h in heights):
        return None
    return width, heights


def grid_layout(sizes, box_w, box_h, gap=8):
    """
    sizes : [(largeur, hauteur)] des images, dans l'ordre du tweet.
    Retourne (largeur, hauteur, [(x, y, w, h)]) du bloc qui tient dans box_w x box_h.
    """
    ratios = [w / h if w > 0 and h > 0 else 16 / 9 for w, h in sizes]
    best = None
    for rows in _row_partitions(len(ratios)):
        result = _layout_for_rows(ratios, rows, box_w, box_h, gap)
        if not result:
            continue
        width, heights = result
        # Surface affichée : ratio * hauteur² pour chaque image
        area, index = 0, 0
        for size, height in zip(rows, heights):
            area += sum(ratios[index:index + size]) * height * height
            index += size
        if best is None or area > best[0]:
            best = (area, rows, width, heights)

    if best is None:
        return 0, 0, []

    _, rows, width, heights = best
    rects, index, y = [], 0, 0.0
    for size, height in zip(rows, heights):
        x = 0.0
        for ratio in ratios[index:index + size]:
            w = ratio * height
            rects.append((round(x), round(y), round(w), round(height)))
            x += w + gap
        index += size
        y += height + gap
    return round(width), round(y - gap), rects

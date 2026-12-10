import pytest

from livechat_desktop.layout import _row_partitions, grid_layout


def inside(rect, width, height):
    x, y, w, h = rect
    return x >= 0 and y >= 0 and x + w <= width + 1 and y + h <= height + 1


def overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw - 1 and bx < ax + aw - 1 and ay < by + bh - 1 and by < ay + ah - 1


def test_row_partitions_keep_image_order():
    assert _row_partitions(3) == [[3], [2, 1], [1, 2], [1, 1, 1]]
    assert len(_row_partitions(4)) == 8


@pytest.mark.parametrize("sizes", [
    [(1200, 800), (1200, 800)],
    [(800, 1200), (800, 1200), (800, 1200)],
    [(1920, 1080), (1080, 1920), (1000, 1000), (1600, 900)],
    [(4000, 500), (500, 4000)],
])
@pytest.mark.parametrize("box", [(1536, 600), (800, 900), (1920, 1080)])
def test_every_image_fits_in_the_box_without_overlap(sizes, box):
    width, height, rects = grid_layout(sizes, *box, gap=8)
    assert len(rects) == len(sizes)
    assert 0 < width <= box[0] + 1 and 0 < height <= box[1] + 1
    for i, rect in enumerate(rects):
        assert inside(rect, width, height)
        for other in rects[i + 1:]:
            assert not overlap(rect, other)


def test_images_keep_their_aspect_ratio():
    sizes = [(1920, 1080), (1080, 1920), (1000, 1000)]
    _, _, rects = grid_layout(sizes, 1536, 700)
    for (w, h), (_, _, rw, rh) in zip(sizes, rects):
        assert rw / rh == pytest.approx(w / h, rel=0.03)


def test_two_landscape_photos_in_a_wide_box_are_side_by_side():
    _, _, rects = grid_layout([(1200, 800), (1200, 800)], 1600, 500)
    assert rects[0][1] == rects[1][1]  # même ligne
    assert rects[1][0] > rects[0][0]


def test_two_landscape_photos_in_a_tall_box_are_stacked():
    _, _, rects = grid_layout([(1600, 900), (1600, 900)], 600, 1000)
    assert rects[0][0] == rects[1][0]  # même colonne
    assert rects[1][1] > rects[0][1]


def test_block_uses_the_full_width_or_height():
    width, height, _ = grid_layout([(800, 600)] * 4, 1200, 900)
    assert width >= 1199 or height >= 899


def test_invalid_sizes_do_not_crash():
    width, height, rects = grid_layout([(0, 0), (100, 100)], 800, 600)
    assert len(rects) == 2 and width > 0 and height > 0

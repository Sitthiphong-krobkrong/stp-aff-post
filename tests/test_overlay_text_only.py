from pathlib import Path

from PIL import Image

from scripts.overlay import overlay_callouts


def test_legacy_target_coordinates_do_not_draw_a_line_or_background(tmp_path: Path):
    source = tmp_path / "source.png"
    output = tmp_path / "annotated.png"
    Image.new("RGB", (400, 400), (90, 90, 90)).save(source)

    overlay_callouts(
        source,
        [{"text": "คำ หนึ่ง สอง", "x": 0.25, "y": 0.2,
          "target_x": 0.8, "target_y": 0.8}],
        output,
    )

    original = Image.open(source).convert("RGBA")
    annotated = Image.open(output).convert("RGBA")
    assert original.getpixel((320, 320)) == annotated.getpixel((320, 320))
    assert original.getpixel((250, 250)) == annotated.getpixel((250, 250))
    assert any(
        original.getpixel((x, y)) != annotated.getpixel((x, y))
        for y in range(40, 120) for x in range(10, 190)
    )

import io
import random
from typing import cast

import pytest
from PIL import Image, ImageDraw

from nltl_image import palette, read_scan_info
from nltl_image.scan import (
    ScanInfo,
    darkness,
    find_threshold,
    ink,
    ink_alpha,
    lift,
    save_scan,
    square,
    trim,
    upright,
)
from nltl_image.scan_cli import main

W, H = 400, 300
PEN = (40, 120, 360, 130)  # a dark horizontal stroke
PENCIL = (40, 200, 360, 206)  # a faint one


def photo(seed: int = 1) -> Image.Image:
    """A page lit unevenly (bright left, dim right), with sensor noise, a pen
    stroke and a faint pencil stroke."""
    rng = random.Random(seed)
    page = Image.new("L", (W, H))
    page.putdata(
        [round(235 - 90 * x / W + rng.gauss(0, 2)) for y in range(H) for x in range(W)]
    )
    draw = ImageDraw.Draw(page)
    draw.rectangle(PEN, fill=30)
    # Pencil: about 25% darker than the paper wherever it is.
    for x in range(PENCIL[0], PENCIL[2]):
        for y in range(PENCIL[1], PENCIL[3]):
            page.putpixel((x, y), round(cast(int, page.getpixel((x, y))) * 0.75))
    return page.convert("RGB")


def alpha_in(image: Image.Image, box: tuple[int, int, int, int]) -> tuple[int, int]:
    """(min, max) opacity inside ``box``, inset by 2 px from its edges."""
    left, top, right, bottom = box
    inner = (left + 2, top + 2, right - 2, bottom - 2)
    return cast(tuple[int, int], image.getchannel("A").crop(inner).getextrema())


def test_paper_has_no_darkness_despite_uneven_light():
    dark = darkness(photo())
    paper = dark.crop((0, 0, W, 100))  # above the strokes, bright to dim
    assert cast(tuple[int, int], paper.getextrema())[1] <= find_threshold(dark)


def test_lift_keeps_pen_and_pencil_and_drops_paper():
    image, threshold = lift(photo(), "#112233")
    assert 0 < threshold < 0.2
    assert image.mode == "RGBA"
    assert alpha_in(image, PEN) == (255, 255)
    assert alpha_in(image, PENCIL)[0] > 0, "pencil lost"
    assert image.getchannel("A").crop((0, 0, W, 100)).getbbox() is None
    assert image.getpixel(((PEN[0] + PEN[2]) // 2, 125)) == (0x11, 0x22, 0x33, 255)


def test_a_higher_threshold_drops_faint_marks():
    image, threshold = lift(photo(), "#000000", threshold=0.5)
    assert threshold == 0.5
    assert alpha_in(image, PENCIL) == (0, 0)
    assert alpha_in(image, PEN)[0] > 0


def test_zero_softness_is_all_or_nothing():
    alpha, _ = ink(photo(), softness=0)
    assert set(alpha.get_flattened_data()) <= {0, 255}


def test_more_softness_makes_faint_marks_fainter():
    hard, _ = ink(photo(), softness=0.1)
    soft, _ = ink(photo(), softness=1)
    pencil = (PENCIL[0], PENCIL[1] + 2, PENCIL[2], PENCIL[3] - 2)
    total = lambda a: sum(a.crop(pencil).get_flattened_data())
    assert total(soft) < total(hard)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [({"threshold": 1.0}, "threshold"), ({"softness": 2.0}, "softness")],
)
def test_rejects_out_of_range_settings(kwargs, message):
    with pytest.raises(ValueError, match=message):
        ink(photo(), **kwargs)


def test_threshold_is_above_noise_on_blank_paper():
    blank = Image.effect_noise((W, H), 4).point(lambda v: v + 100)
    dark = darkness(blank)
    assert ink_alpha(dark, find_threshold(dark), 0.25).getbbox() is None


def test_upright_applies_exif_rotation():
    sideways = Image.new("RGB", (30, 20))
    exif = sideways.getexif()
    exif[0x0112] = 6  # stored rotated: turn 90° clockwise to view
    buf = io.BytesIO()
    sideways.save(buf, "JPEG", exif=exif)
    assert upright(Image.open(buf)).size == (20, 30)


def test_trim_crops_to_writing_and_ignores_specks():
    image = Image.new("RGBA", (1000, 1000), (0, 0, 0, 0))
    image.paste((1, 2, 3, 255), (300, 400, 600, 500))
    image.putpixel((5, 5), (1, 2, 3, 255))  # lone speck of noise
    trimmed = trim(image, margin=0.1)
    assert trimmed.size == (360, 160)  # 300x100 + 30 a side
    assert trimmed.getbbox() == (30, 30, 330, 130)


def test_trim_leaves_empty_images_alone():
    empty = Image.new("RGBA", (50, 40), (0, 0, 0, 0))
    assert trim(empty).size == (50, 40)


def test_square_centres_on_transparency():
    tall = Image.new("RGBA", (20, 50), (9, 9, 9, 255))
    out = square(tall)
    assert out.size == (50, 50)
    assert out.getchannel("A").getbbox() == (15, 0, 35, 50)


def test_info_round_trips_through_png(tmp_path):
    info = ScanInfo(
        source="p.jpg",
        color="primary",
        threshold=0.1,
        softness=0.25,
        trim=False,
        square=True,
    )
    save_scan(Image.new("RGBA", (4, 4)), info, tmp_path / "s.png")
    assert read_scan_info(tmp_path / "s.png") == info


def test_save_refuses_jpeg(tmp_path):
    info = ScanInfo("p.jpg", "primary", 0.1, 0.25, False, False)
    with pytest.raises(ValueError, match="png"):
        save_scan(Image.new("RGBA", (4, 4)), info, tmp_path / "s.jpg")


# CLI


@pytest.fixture
def page(tmp_path):
    path = tmp_path / "page.jpg"
    photo().save(path, quality=95)
    return path


def scan(tmp_path, monkeypatch, *args):
    """Run nltl-scan in a fresh directory under tmp_path (the photos stay
    outside it) and return the files it wrote, by name."""
    here = tmp_path / "here"
    here.mkdir()
    monkeypatch.chdir(here)
    main([*map(str, args)])
    return {p.name: p for p in here.iterdir()}


def test_cli_fills_with_a_palette_colour(tmp_path, monkeypatch, page, capsys):
    made = scan(tmp_path, monkeypatch, page, "--color", "secondary")
    assert list(made) == ["page-scanned-secondary.png"]
    image = Image.open(made["page-scanned-secondary.png"])
    r, g, b, _ = cast(tuple[int, ...], image.getpixel((200, 125)))
    assert f"#{r:02X}{g:02X}{b:02X}" == palette.color("secondary")
    info = read_scan_info(made["page-scanned-secondary.png"])
    assert (info.source, info.color) == ("page.jpg", "secondary")
    assert f"(threshold {info.threshold:g})" in capsys.readouterr().out


def test_cli_makes_every_photo_in_every_colour(tmp_path, monkeypatch, page):
    other = tmp_path / "other.png"
    photo(2).save(other)
    made = scan(tmp_path, monkeypatch, page, other, "--color", "primary", "#FFFFFF")
    assert sorted(made) == [
        "other-scanned-FFFFFF.png",
        "other-scanned-primary.png",
        "page-scanned-FFFFFF.png",
        "page-scanned-primary.png",
    ]


def test_cli_trim_and_square(tmp_path, monkeypatch, page):
    made = scan(tmp_path, monkeypatch, page, "--trim", "--square")
    image = Image.open(made["page-scanned-primary.png"])
    assert image.width == image.height < W
    assert read_scan_info(made["page-scanned-primary.png"]).square


def test_cli_output_directory(tmp_path, page):
    out = tmp_path / "scans" / "today"
    main([str(page), "--output", str(out), "--color", "primary", "secondary"])
    assert sorted(p.name for p in out.iterdir()) == [
        "page-scanned-primary.png",
        "page-scanned-secondary.png",
    ]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--color", "nope"], "unknown color specifier"),
        (["--threshold", "1"], "threshold must be"),
        (["--softness", "-1"], "softness must be"),
    ],
)
def test_cli_reports_bad_values(tmp_path, page, capsys, args, message):
    with pytest.raises(SystemExit) as exc:
        main([str(page), *args])
    assert exc.value.code == 2
    assert message in capsys.readouterr().err


def test_cli_reports_missing_photo(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main([str(tmp_path / "nope.jpg")])
    assert "no such photo" in capsys.readouterr().err


def test_cli_output_rejects_a_file(page, capsys):
    with pytest.raises(SystemExit):
        main([str(page), "--output", str(page)])
    assert "--output must be a directory" in capsys.readouterr().err

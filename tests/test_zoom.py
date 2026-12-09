import random
from pathlib import Path
from typing import cast

import pytest
from PIL import Image

from nltl_image import ZoomInfo, read_zoom_info, save_zoom, zoom, zooms
from nltl_image.cli.zoom import main
from nltl_image.zoom import zoom_box

W, H = 256, 128


def ramp() -> Image.Image:
    """A greyscale image whose value at every pixel is its x coordinate."""
    image = Image.new("L", (W, H))
    image.putdata([x for _ in range(H) for x in range(W)])
    return image


# Library


@pytest.mark.parametrize("mode", ["L", "LA", "RGB", "RGBA"])
def test_output_has_the_input_size_and_mode(mode):
    zoomed, _ = zoom(ramp().convert(mode), 3, seed=1)
    assert (zoomed.size, zoomed.mode) == ((W, H), mode)


def test_palette_images_become_rgb_or_rgba():
    plain = ramp().convert("RGB").quantize(16)
    assert zoom(plain, 2)[0].mode == "RGB"
    clear = ramp().convert("RGBA").quantize(16)
    clear.info["transparency"] = 0
    assert zoom(clear, 2)[0].mode == "RGBA"


@pytest.mark.parametrize("factor", [1, 1.5, 2, 7.3])
def test_box_is_one_zoomth_of_the_image_and_inside_it(factor):
    for seed in range(50):
        left, top, right, bottom = zoom_box((W, H), factor, random.Random(seed))
        assert right - left == pytest.approx(W / factor)
        assert bottom - top == pytest.approx(H / factor)
        assert left >= 0 and top >= 0 and right <= W and bottom <= H


def test_place_is_random_across_seeds():
    lefts = {zoom(ramp(), 4, seed)[1][0] for seed in range(20)}
    assert len(lefts) == 20
    assert min(lefts) < W / 4 < max(lefts)  # spread across the free range


def test_the_same_seed_gives_the_same_zoom():
    a, box_a = zoom(ramp(), 2, seed=5)
    b, box_b = zoom(ramp(), 2, seed=5)
    assert box_a == box_b and a.tobytes() == b.tobytes()


def test_output_shows_the_box_enlarged():
    factor = 4
    zoomed, (left, *_) = zoom(ramp(), factor, seed=3)
    # Source x = left + (output x + 0.5) / factor - 0.5 on the ramp.
    for x in (8, W // 2, W - 8):
        expected = left + (x + 0.5) / factor - 0.5
        assert cast(int, zoomed.getpixel((x, H // 2))) == pytest.approx(expected, abs=1)


def test_zoom_one_is_the_whole_image():
    zoomed, box = zoom(ramp(), 1, seed=9)
    assert box == (0, 0, W, H)
    assert zoomed.tobytes() == ramp().tobytes()


def test_zoom_below_one_is_rejected():
    with pytest.raises(ValueError, match="at least 1"):
        zoom(ramp(), 0.5)


def test_exif_rotated_photos_are_zoomed_upright(tmp_path):
    path = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # stored sideways: rotate 90° clockwise to view
    Image.new("RGB", (40, 20)).save(path, exif=exif)
    with Image.open(path) as photo:
        assert zoom(photo, 2)[0].size == (20, 40)


def test_zooms_makes_one_per_seed():
    results = zooms(ramp(), 2, [1, 2, 3])
    assert [box for _, box in results] == [zoom(ramp(), 2, s)[1] for s in (1, 2, 3)]


@pytest.mark.parametrize("suffix", [".png", ".jpg"])
def test_info_round_trips(tmp_path, suffix):
    zoomed, box = zoom(ramp().convert("RGB"), 2, seed=4)
    info = ZoomInfo("ramp.png", 2, 4, box)
    save_zoom(zoomed, info, tmp_path / f"z{suffix}")
    assert read_zoom_info(tmp_path / f"z{suffix}") == info


def test_read_rejects_images_without_info(tmp_path):
    ramp().save(tmp_path / "plain.png")
    with pytest.raises(ValueError, match="no nltl zoom info"):
        read_zoom_info(tmp_path / "plain.png")


# CLI


def write(path: Path, image: Image.Image | None = None) -> Path:
    (image or ramp().convert("RGB")).save(path)
    return path


def test_cli_makes_count_zooms_of_every_image(tmp_path):
    a = write(tmp_path / "a.png")
    b = write(tmp_path / "b.jpg")
    out = tmp_path / "out"
    main(
        [
            str(a),
            str(b),
            "-n",
            "3",
            "--seed",
            "10",
            "--zoom",
            "2.5",
            "--output",
            str(out),
        ]
    )
    names = sorted(p.name for p in out.iterdir())
    assert names == [
        "a-zoom2.5-s10.png",
        "a-zoom2.5-s11.png",
        "a-zoom2.5-s12.png",
        "b-zoom2.5-s10.jpg",
        "b-zoom2.5-s11.jpg",
        "b-zoom2.5-s12.jpg",
    ]
    for path in out.iterdir():
        assert Image.open(path).size == (W, H)
    info = read_zoom_info(out / "b-zoom2.5-s11.jpg")
    assert (info.source, info.zoom, info.seed) == ("b.jpg", 2.5, 11)


def test_cli_seeds_put_each_image_zoom_in_the_same_place(tmp_path):
    a = write(tmp_path / "a.png")
    b = write(tmp_path / "b.png", ramp().convert("RGB").transpose(0))
    main([str(a), str(b), "--seed", "3", "--output", str(tmp_path / "out")])
    box_a = read_zoom_info(tmp_path / "out/a-zoom2-s3.png").box
    assert read_zoom_info(tmp_path / "out/b-zoom2-s3.png").box == box_a


def test_cli_defaults_to_one_random_zoom_in_the_current_directory(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    write(tmp_path / "a.png")
    main(["a.png"])
    (made,) = tmp_path.glob("a-zoom2-s*.png")
    assert f"saved {made.name}" in capsys.readouterr().out


def test_cli_keeps_transparency(tmp_path):
    a = write(tmp_path / "a.png", ramp().convert("RGBA"))
    main([str(a), "--seed", "1", "--output", str(tmp_path / "out")])
    assert Image.open(tmp_path / "out/a-zoom2-s1.png").mode == "RGBA"


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--zoom", "0.5"], "--zoom must be at least 1"),
        (["--count", "0"], "--count must be at least 1"),
        (["missing.png"], "no such image: missing.png"),
    ],
)
def test_cli_reports_bad_values_as_usage_errors(
    tmp_path, monkeypatch, capsys, args, message
):
    monkeypatch.chdir(tmp_path)
    write(tmp_path / "a.png")
    with pytest.raises(SystemExit) as exc:
        main(["a.png", *args])
    assert exc.value.code == 2
    assert message in capsys.readouterr().err
    assert list(tmp_path.glob("a-zoom*")) == []


def test_cli_reports_files_that_are_not_images(tmp_path, capsys):
    (tmp_path / "notes.txt").write_text("not an image")
    with pytest.raises(SystemExit):
        main([str(tmp_path / "notes.txt")])
    assert "cannot identify image file" in capsys.readouterr().err

import re
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from nltl_image import Canvas, Overlay, Screenprint, read_recipe
from nltl_image.cli.image import build_parser, main


def render_one(tmp_path, *args) -> Path:
    """Render one image into a fresh directory under tmp_path; its path."""
    out = Path(tempfile.mkdtemp(dir=tmp_path))
    main(["--size", "64", "--output", str(out), *args])
    (path,) = out.iterdir()
    return path


def run(tmp_path, *args):
    return read_recipe(render_one(tmp_path, *args))


def usage_error(capsys, *args):
    with pytest.raises(SystemExit) as exc:
        main(["--size", "64", *args])
    assert exc.value.code == 2
    return capsys.readouterr().err


def test_writes_png_with_recipe(tmp_path):
    path = render_one(tmp_path, "--shape", "space", "--seed", "3")
    recipe = read_recipe(path)
    assert (recipe.shape, recipe.size, recipe.seed) == ("space", 64, 3)
    assert path.suffix == ".png" and Image.open(path).mode == "RGBA"


def test_writes_jpeg_with_background(tmp_path):
    path = render_one(tmp_path, "--background", "#FFFFFF", "--format", "jpg")
    assert path.suffix == ".jpg" and Image.open(path).format == "JPEG"
    assert read_recipe(path).background == "#FFFFFF"


def test_rejects_jpeg_without_background(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert "background" in usage_error(capsys, "--format", "jpg")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--padding", "32"], "padding must be"),
        (["--background", "notacolour"], "unknown color specifier"),
        (["--print", "screenprint", "--ink", "2"], "ink must be"),
        (["--ink", "0.5"], "--ink needs --print screenprint"),
        (["--depth", "0.5"], "--depth needs --surface canvas"),
        (["--angle", "45"], "--angle needs --form overlay"),
        (["--preset", "nope"], "unknown preset"),
    ],
)
def test_reports_bad_values_as_usage_errors(args, message, capsys, tmp_path):
    assert message in usage_error(capsys, "--output", str(tmp_path), *args)


def test_print_and_surface_are_independent(tmp_path):
    assert run(tmp_path, "--print", "screenprint").surfaces == ()
    assert run(tmp_path, "--surface", "canvas").prints == ()
    both = run(tmp_path, "--print", "screenprint", "--surface", "canvas")
    assert both.prints == (Screenprint(),) and both.surfaces == (Canvas(),)


def test_options_adjust_their_effect(tmp_path):
    recipe = run(
        tmp_path, "--print", "screenprint", "--ink", "0.4", "--pull", "90",
        "--surface", "canvas", "--weave", "0.01", "--depth", "0.5",
    )  # fmt: skip
    assert recipe.prints == (Screenprint(ink=0.4, pull=90),)
    assert recipe.surfaces == (Canvas(weave=0.01, depth=0.5),)


def test_form_and_its_options(tmp_path):
    assert run(tmp_path, "--form", "overlay").forms == (Overlay(),)
    recipe = run(tmp_path, "--form", "overlay", "--angle", "45", "--combine", "union")
    assert recipe.forms == (Overlay(angle=45, combine="union"),)
    assert run(tmp_path, "--preset", "overlay", "--form", "none").forms == ()


def test_combine_choices(capsys):
    assert "invalid choice" in usage_error(
        capsys, "--form", "overlay", "--combine", "and"
    )


def test_varied_combine_is_in_the_name(tmp_path, monkeypatch):
    made = batch(
        tmp_path, monkeypatch, "--form", "overlay", "--combine", "xor", "union"
    )
    assert {r.forms[0].combine for r in made.values()} == {"xor", "union"}
    assert any("-combineunion-" in name for name in made)


def test_options_override_a_preset(tmp_path):
    recipe = run(tmp_path, "--preset", "canvas-print", "--ink", "0.4")
    assert recipe.prints[0].ink == 0.4
    assert recipe.prints[0].starve == 0.3  # still from the preset
    assert recipe.surfaces


def test_none_drops_an_effect_from_a_preset(tmp_path):
    recipe = run(tmp_path, "--preset", "canvas-print", "--surface", "none")
    assert recipe.prints and recipe.surfaces == ()


def test_choosing_an_active_effect_keeps_preset_settings(tmp_path):
    recipe = run(tmp_path, "--preset", "worn", "--print", "screenprint")
    assert recipe.prints[0].ink == 0.5


def test_default_name_has_preset_and_seed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["--size", "64", "--preset", "worn", "--seed", "123"])
    (path,) = tmp_path.iterdir()
    assert re.fullmatch(r"nltl-face-primary-worn-\d{8}-\d{6}-s123\.png", path.name)
    assert "(seed 123)" in capsys.readouterr().out


def test_help_lists_builtin_presets():
    assert "canvas-print" in build_parser().format_help()


def test_output_is_a_directory_created_if_needed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["--size", "64", "--count", "2", "--output", "renders/today"])
    made = list((tmp_path / "renders" / "today").iterdir())
    assert len(made) == 2
    assert all(p.name.startswith("nltl-face-primary-") for p in made)


def test_output_rejects_a_file(tmp_path, capsys):
    (tmp_path / "x.png").touch()
    err = usage_error(capsys, "--output", str(tmp_path / "x.png"))
    assert "--output must be a directory" in err


def test_color_choices_are_the_art_palette(capsys):
    assert "invalid choice" in usage_error(capsys, "--color", "accent")


def test_background_takes_a_palette_name(tmp_path):
    assert run(tmp_path, "--background", "canvas").background == "canvas"


def test_new_shape_variants(tmp_path):
    assert run(tmp_path, "--shape", "face3").shape == "face3"


def batch(tmp_path, monkeypatch, *args):
    """Run a batch in tmp_path and return {file name: recipe}."""
    monkeypatch.chdir(tmp_path)
    main(["--size", "32", *args])
    return {p.name: read_recipe(p) for p in tmp_path.iterdir()}


def test_count_renders_one_shape_with_different_seeds(tmp_path, monkeypatch):
    made = batch(
        tmp_path, monkeypatch, "--print", "screenprint", "--ink", "0.5", "-n", "4"
    )
    recipes = list(made.values())
    assert len(recipes) == 4
    assert len({r.seed for r in recipes}) == 4
    assert {r.prints for r in recipes} == {(Screenprint(ink=0.5),)}


def test_batch_covers_every_combination_count_times(tmp_path, monkeypatch):
    made = batch(
        tmp_path, monkeypatch,
        "--shape", "face", "space2", "--print", "screenprint",
        "--ink", "0.4", "0.7", "0.9", "--count", "2", "--seed", "10",
    )  # fmt: skip
    combos = [(r.shape, r.prints[0].ink, r.seed) for r in made.values()]
    assert sorted(combos) == sorted(
        (shape, ink, seed)
        for shape in ("face", "space2")
        for ink in (0.4, 0.7, 0.9)
        for seed in (10, 11)
    )


def test_varied_effect_options_are_in_the_name(tmp_path, monkeypatch):
    made = batch(
        tmp_path, monkeypatch,
        "--print", "screenprint", "--ink", "0.4", "0.7", "--pull", "90", "--seed", "5",
    )  # fmt: skip
    assert len(made) == 2
    for name, recipe in made.items():
        ink = recipe.prints[0].ink
        assert re.fullmatch(
            rf"nltl-face-primary-ink{ink:g}-\d{{8}}-\d{{6}}-s5\.png", name
        )


def test_repeated_values_render_once(tmp_path, monkeypatch):
    assert len(batch(tmp_path, monkeypatch, "--shape", "face", "face")) == 1


def test_batch_rejects_bad_value_before_rendering(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    err = usage_error(capsys, "--print", "screenprint", "--ink", "0.5", "2")
    assert "ink must be" in err
    assert list(tmp_path.iterdir()) == []


def test_count_must_be_positive(capsys, tmp_path):
    assert "at least 1" in usage_error(capsys, "-n", "0")

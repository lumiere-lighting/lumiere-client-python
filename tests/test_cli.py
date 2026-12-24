from click.testing import CliRunner

import animate
import cli


def test_list_marks_enabled_animations():
    result = CliRunner().invoke(cli.cli, ["list"])

    assert result.exit_code == 0
    assert "* shockwave" in result.output
    assert "  crossfade" in result.output


def test_preview_plays_in_the_terminal(monkeypatch):
    monkeypatch.setattr(animate.time, "sleep", lambda s: None)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)

    result = CliRunner().invoke(
        cli.cli,
        ["preview", "comet", "shockwave", "--from", "red,white", "--to", "#00ff00",
         "--pixels", "20", "--fps", "5"],
    )

    assert result.exit_code == 0, result.output
    assert "comet" in result.output
    assert "\x1b[38;2;0;255;0m" in result.output


def test_preview_rejects_unknown_names():
    result = CliRunner().invoke(cli.cli, ["preview", "nope"])

    assert result.exit_code != 0
    assert "unknown: nope" in result.output


def test_preview_rejects_bad_colors():
    result = CliRunner().invoke(cli.cli, ["preview", "comet", "--from", "notacolor"])

    assert result.exit_code != 0


def test_bench_reports_each_animation():
    result = CliRunner().invoke(cli.cli, ["bench", "comet", "--pixels", "10", "--runs", "1"])

    assert result.exit_code == 0
    assert "comet" in result.output

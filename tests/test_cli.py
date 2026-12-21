from typer.testing import CliRunner

from harness.cli import app

runner = CliRunner()


def test_hello():
    result = runner.invoke(app, ["hello"])
    assert result.exit_code == 0
    assert "alive" in result.output




def test_api_errors_are_shown_cleanly(monkeypatch):
    from harness.gateway import factory
    from harness.gateway.base import ModelAPIError

    class Broken:
        name = "broken"

        def chat(self, messages, tools=None, max_tokens=None):
            raise ModelAPIError("HTTP 400 from somewhere: boom")

    monkeypatch.setattr(factory, "make_client", lambda *args, **kwargs: (Broken(), "fake"))
    result = runner.invoke(app, ["ask", "hi"])
    assert result.exit_code == 1
    assert "boom" in result.output
    assert "Traceback" not in result.output    
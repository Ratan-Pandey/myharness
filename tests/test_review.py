from harness.checkpoints import Checkpoints
from harness.gateway.base import FakeClient, Message, ModelResponse, Usage
from harness.review import review
from harness.verify import Check, Report


def client(text):
    reply = ModelResponse(message=Message(role="assistant", content=text),
                          usage=Usage(5, 2), latency_s=0.1)
    return FakeClient([reply])


def report():
    return Report("checks_passed", [Check("tests", "pytest", "passed", "1 passed")])


def test_fail_lowers_the_status_and_explains():
    result = review(client("FAIL\nThe bug is still there."), "fix it", "+x", report())
    assert result.status == "review_failed" and result.failed
    assert "still there" in result.feedback()


def test_pass_and_unclear_change_nothing():
    assert review(client("**PASS**\nFine."), "t", "+x", report()).status == "checks_passed"
    unclear = review(client("I think it may pass."), "t", "+x", report())
    assert unclear.status == "checks_passed" and unclear.review["verdict"] == "unclear"


def test_pass_cannot_rescue_an_unverified_change():
    empty = Report("unverified", [])
    assert review(client("PASS"), "t", "+x", empty).status == "unverified"


def test_reviewer_sees_only_task_checks_and_diff_without_secrets():
    fake = client("PASS")
    seen = []
    original = fake.chat
    fake.chat = lambda messages, *a, **k: seen.extend(messages) or original(messages, *a, **k)
    review(fake, "add a key", '+key = "gsk_' + "a1B2" * 8 + '"', report())
    assert len(seen) == 2 and "add a key" in seen[1].content
    assert "a1B2a1B2" not in seen[1].content


def test_diff_since_shows_changed_and_new_files(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    (work / "a.py").write_text("x = 1\n", encoding="utf-8")
    store = Checkpoints(work, tmp_path / "store")
    start = store.save("start")
    (work / "a.py").write_text("x = 2\n", encoding="utf-8")
    (work / "b.py").write_text("y = 3\n", encoding="utf-8")
    diff = store.diff_since(start)
    assert "-x = 1" in diff and "+x = 2" in diff and "+y = 3" in diff

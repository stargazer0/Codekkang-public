import pytest

from backend.app.integrations import coursework_runner as runner


@pytest.mark.parametrize(("source", "reason"), [
    ("def f(x): return round(x)", "round"),
    ("def f(x): return [i for i in x]", "ListComp"),
    ("def f(x): return x.sort()", "append"),
    ("def f(x): return sorted(x, reverse=True)", "positional"),
    ("def f(x): x[0] = 4", "variable"),
    ("def f(x=0): return x", "default"),
    ("def f(x: dict): return x", "annotation"),
    ("def f(len): return 0", "builtin"),
])
def test_rejected_reference_reports_the_construct_to_replace(source, reason):
    with pytest.raises(runner.UnsupportedProgram) as failure:
        runner.function(source)
    assert reason in str(failure.value)


def test_feedback_omits_generated_identifiers_and_literals():
    with pytest.raises(runner.UnsupportedProgram) as failure:
        runner.function("def f(x): return private_helper_name(x, 'private example')")
    message = str(failure.value)
    assert "builtin" in message
    assert "private" not in message

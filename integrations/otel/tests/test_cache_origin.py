import pytest


@pytest.mark.parametrize(
    ("cached", "origin", "expected"),
    [
        (False, "B", "B"),
        (True, "A", "A"),
        (True, None, None),
        (False, None, "B"),
    ],
)
def test_model_attribution(pipeline, cached, origin, expected):
    processor = pipeline.attach(submit=False)
    tracer = pipeline.provider.get_tracer("cache-origin")
    attributes = {
        "gen_ai.provider.name": "example",
        "gen_ai.operation.name": "chat",
        "gen_ai.request.model": "B",
        "gen_ai.response.cached": cached,
    }
    if origin is not None:
        attributes["gen_ai.response.model"] = origin
    with processor.interaction() as interaction:
        with tracer.start_as_current_span("chat B", attributes=attributes):
            pass
        interaction.declare(token_count=1)
    assert interaction.outcome.operation == "chat"
    assert interaction.outcome.model_name == expected

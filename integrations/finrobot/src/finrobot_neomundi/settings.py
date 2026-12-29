"""Bind the recorder to FinRobot without patching FinRobot.

Every FinRobot V2 workflow takes a ``FinRobotSettings`` and calls one
method on it: ``create_model()``. ``measured_settings`` returns an object
that forwards every attribute to the real settings and overrides that one
method, so the workflow receives a measured model and notices nothing.

Nothing here imports ``finrobot``. The package has no published V2 wheel,
so a hard dependency on it could not be installed; the binding is
structural -- anything exposing ``create_model`` works, which is also
what makes it testable without a FinRobot checkout.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover - typing only
    from .recorder import FinRobotRecorder

__all__ = ["MeasuredSettings", "measured_settings"]


class MeasuredSettings:
    """A ``FinRobotSettings`` whose ``create_model`` is measured.

    Attribute access, assignment and ``isinstance``-free duck typing all
    fall through to the wrapped settings object, so a workflow that reads
    ``settings.model_name`` or any other field sees the real value.

    🔴 **It is a wrapper, not a subclass.** ``FinRobotSettings`` is a
    ``pydantic-settings`` model with validation on assignment; subclassing
    it would tie this package to a pydantic version FinRobot chooses.
    """

    __slots__ = ("_settings", "_recorder")

    def __init__(self, settings: Any, recorder: FinRobotRecorder) -> None:
        object.__setattr__(self, "_settings", settings)
        object.__setattr__(self, "_recorder", recorder)

    @property
    def neomundi_recorder(self) -> FinRobotRecorder:
        return object.__getattribute__(self, "_recorder")

    @property
    def wrapped_settings(self) -> Any:
        return object.__getattribute__(self, "_settings")

    def create_model(self, *args: Any, **kwargs: Any) -> Any:
        """``FinRobotSettings.create_model`` plus the measurement wrapper.

        The arguments are forwarded untouched, so a per-call model
        override (``create_model("openai:gpt-4o")``) keeps working.
        """
        settings = object.__getattribute__(self, "_settings")
        recorder = object.__getattribute__(self, "_recorder")
        return recorder.measure(settings.create_model(*args, **kwargs))

    def __getattr__(self, name: str) -> Any:
        return getattr(object.__getattribute__(self, "_settings"), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(object.__getattribute__(self, "_settings"), name, value)

    def __repr__(self) -> str:
        return f"MeasuredSettings({object.__getattribute__(self, '_settings')!r})"


def measured_settings(settings: Any, recorder: FinRobotRecorder) -> MeasuredSettings:
    """Wrap FinRobot settings so every workflow it drives is measured.

    ```python
    recorder = FinRobotRecorder(api_key=..., run_id="qa-001")
    measured = measured_settings(settings, recorder)
    with recorder.step("qa:FIN-001"):
        answer = await run_qa(data_layer, measured, "FINCO", question)
    print(recorder.last_outcome.status, recorder.last_outcome.request_id)
    ```
    """
    return MeasuredSettings(settings, recorder)

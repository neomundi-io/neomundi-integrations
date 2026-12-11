from collections.abc import Generator
from typing import Any

from dify_neomundi import core
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage


class MeasureLlmCallTool(Tool):
    # Extra submitted metadata; empty in Dify. The E2 probe subclasses it.
    extra_metadata: dict = {}  # noqa: RUF012

    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        call = core.Call(
            response=tool_parameters.get("llm_response"),
            prompt=tool_parameters.get("llm_prompt"),
            model_name=tool_parameters.get("model_name"),
            total_tokens=tool_parameters.get("total_tokens"),
            latency_seconds=tool_parameters.get("latency_seconds"),
            run_id=tool_parameters.get("run_id"),
        )
        rate = tool_parameters.get("sample_rate")
        settings = core.Settings(
            api_key=str(self.runtime.credentials.get("api_key") or ""),
            submit=tool_parameters.get("submit") is not False,
            sample_rate=1.0 if rate is None else float(rate),
            metadata=dict(self.extra_metadata),
        )
        outcome = core.measure(call, settings)
        result = outcome.as_dict()
        yield self.create_text_message(core.summary(outcome))
        yield self.create_json_message(result)
        for name in (
            "status",
            "submitted",
            "request_id",
            "decision",
            "measurement_status",
            "stability_score",
        ):
            yield self.create_variable_message(name, result[name])

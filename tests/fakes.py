from collections.abc import Generator

from app.llm.client import Message
from app.services.tool_loop import (
    ToolLoopError,
    ToolLoopResult,
    ToolLoopStreamCompleted,
    ToolLoopStreamEvent,
    ToolLoopTextDelta,
)
from app.tools.execution import (
    ToolAuditRecord,
    ToolConfirmationRequest,
    ToolExecutionResult,
    ToolExecutionStatus,
)


class FakeToolLoop:
    def __init__(self, confirmation: ToolConfirmationRequest | None = None) -> None:
        self.calls: list[list[Message]] = []
        self.confirmation = confirmation
        self.confirmed_ids: list[str] = []
        self.cancelled_ids: list[str] = []

    def stream(self, messages: list[Message]) -> Generator[ToolLoopStreamEvent, None, None]:
        self.calls.append(messages)
        parts: tuple[str, ...] = ("Ваш заказ ", "находится в пути.")
        tool_names: tuple[str, ...] = ()
        if self.confirmation is not None:
            parts = ("Подтвердите оформление возврата.",)
            tool_names = (self.confirmation.tool_name,)

        for part in parts:
            yield ToolLoopTextDelta(text=part)

        yield ToolLoopStreamCompleted(
            result=ToolLoopResult(
                text="".join(parts),
                model="fake-model",
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
                response_ids=("fake-response-id",),
                model_steps=1,
                tool_calls_count=len(tool_names),
                tool_names=tool_names,
                audit_records=(),
                confirmation=self.confirmation,
            )
        )

    def confirm(self, confirmation_id: str) -> ToolExecutionResult:
        self.confirmed_ids.append(confirmation_id)
        return ToolExecutionResult(
            content='{"status": "created"}',
            audit=self._audit(ToolExecutionStatus.SUCCESS),
        )

    def cancel(self, confirmation_id: str) -> ToolAuditRecord:
        self.cancelled_ids.append(confirmation_id)
        return self._audit(ToolExecutionStatus.CANCELLED, error_code="user_cancelled")

    def _audit(
            self,
            status: ToolExecutionStatus,
            error_code: str | None = None,
    ) -> ToolAuditRecord:
        assert self.confirmation is not None
        return ToolAuditRecord(
            call_id="fake-call-id",
            tool_name=self.confirmation.tool_name,
            started_at="2026-01-01T00:00:00Z",
            duration_seconds=0.01,
            status=status,
            error_code=error_code,
        )


class FailingAfterDeltaToolLoop:
    def stream(self, messages: list[Message]) -> Generator[ToolLoopStreamEvent, None, None]:
        yield ToolLoopTextDelta(text="Начало ответа")
        raise ToolLoopError("Искусственный сбой")


class UnusedSummaryService:
    def summarize(self, previous_summary: str | None, messages: list[Message]) -> str:
        raise AssertionError("Summary не должно вызываться")

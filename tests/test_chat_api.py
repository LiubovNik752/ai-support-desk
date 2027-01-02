from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.chat_history import SlidingWindowHistory, TokenCounter
from app.services.chat_service import ChatService
from app.tools.execution import ToolConfirmationRequest
from tests.fakes import (
    FailingAfterDeltaToolLoop,
    FakeToolLoop,
    UnusedSummaryService,
)


def test_chat_sessions_are_isolated(
        client: TestClient,
        fake_container: SimpleNamespace,
        chat_service: ChatService,
) -> None:
    fake_container.chat_service = chat_service

    first_id = client.post("/chat/sessions").json()["session_id"]
    second_id = client.post("/chat/sessions").json()["session_id"]

    response = client.post(
        f"/chat/sessions/{first_id}/messages",
        json={"message": "Где мой заказ?"},
    )

    assert response.status_code == 200
    assert response.json()["text"] == "Ваш заказ находится в пути."

    first = client.get(f"/chat/sessions/{first_id}")
    second = client.get(f"/chat/sessions/{second_id}")

    assert first.json()["history_messages"] == 2
    assert second.json()["history_messages"] == 0


def test_clear_and_delete_chat_session(
        client: TestClient,
        fake_container: SimpleNamespace,
        chat_service: ChatService,
) -> None:
    fake_container.chat_service = chat_service
    session_id = client.post("/chat/sessions").json()["session_id"]
    client.post(
        f"/chat/sessions/{session_id}/messages",
        json={"message": "Где мой заказ?"},
    )

    clear_response = client.delete(f"/chat/sessions/{session_id}/messages")
    assert clear_response.status_code == 204
    session = client.get(f"/chat/sessions/{session_id}")
    assert session.json()["history_messages"] == 0

    delete_response = client.delete(f"/chat/sessions/{session_id}")
    assert delete_response.status_code == 204
    assert client.get(f"/chat/sessions/{session_id}").status_code == 404


def test_stream_returns_deltas_and_completed_event(
        client: TestClient,
        fake_container: SimpleNamespace,
        chat_service: ChatService,
) -> None:
    fake_container.chat_service = chat_service
    session_id = client.post("/chat/sessions").json()["session_id"]

    with client.stream(
            "POST",
            f"/chat/sessions/{session_id}/messages/stream",
            json={"message": "Где мой заказ?"},
    ) as response:
        body = "".join(response.iter_text())

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "text/event-stream"
    )
    assert body.count("event: delta") == 2
    assert "Ваш заказ " in body
    assert "находится в пути." in body
    assert "event: completed" in body
    session = client.get(f"/chat/sessions/{session_id}")
    assert session.json()["history_messages"] == 2


def test_stream_error_does_not_save_history(
        client: TestClient,
        fake_container: SimpleNamespace,
) -> None:
    fake_container.chat_service = ChatService(
        tool_loop=FailingAfterDeltaToolLoop(),
        history_policy=SlidingWindowHistory(
            token_counter=TokenCounter(),
            input_token_budget=6_000,
        ),
        summary_service=UnusedSummaryService(),
    )
    session_id = client.post("/chat/sessions").json()["session_id"]

    with client.stream(
            "POST",
            f"/chat/sessions/{session_id}/messages/stream",
            json={"message": "Дайте длинный ответ."},
    ) as response:
        body = "".join(response.iter_text())

    assert response.status_code == 200
    assert "event: delta" in body
    assert "event: error" in body
    assert "chat_stream_failed" in body
    session = client.get(f"/chat/sessions/{session_id}")
    assert session.json()["history_messages"] == 0


def test_get_unknown_chat_session_returns_404(
        client: TestClient,
        fake_container: SimpleNamespace,
        chat_service: ChatService,
) -> None:
    fake_container.chat_service = chat_service
    session_id = uuid4().hex

    response = client.get(f"/chat/sessions/{session_id}")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "chat_session_not_found"
    assert body["error"]["request_id"] == response.headers["X-Request-ID"]


def _prepare_return_request(
        client: TestClient,
        fake_container: SimpleNamespace,
) -> tuple[str, FakeToolLoop, ToolConfirmationRequest]:
    confirmation = ToolConfirmationRequest(
        confirmation_id="fake-confirmation-id",
        tool_name="create_return_request",
        arguments_json='{"order_id": "1234", "reason": "damaged", "comment": null}',
    )
    tool_loop = FakeToolLoop(confirmation=confirmation)
    fake_container.chat_service = ChatService(
        tool_loop=tool_loop,
        history_policy=SlidingWindowHistory(
            token_counter=TokenCounter(),
            input_token_budget=6_000,
        ),
        summary_service=UnusedSummaryService(),
    )
    session_id = client.post("/chat/sessions").json()["session_id"]
    response = client.post(
        f"/chat/sessions/{session_id}/messages",
        json={"message": "Оформите возврат заказа 1234, товар повреждён."},
    )
    assert response.status_code == 200
    assert response.json()["requires_confirmation"] is True
    return session_id, tool_loop, confirmation


def test_confirm_chat_action_twice_returns_409(
        client: TestClient,
        fake_container: SimpleNamespace,
) -> None:
    session_id, tool_loop, confirmation = _prepare_return_request(client, fake_container)

    confirm_url = f"/chat/sessions/{session_id}/confirm"
    first = client.post(confirm_url)
    assert first.status_code == 200
    assert first.json()["status"] == "success"

    second = client.post(confirm_url)
    assert second.status_code == 409
    body = second.json()
    assert body["error"]["code"] == "chat_session_conflict"
    assert body["error"]["request_id"] == second.headers["X-Request-ID"]
    assert tool_loop.confirmed_ids == [confirmation.confirmation_id]


def test_cancel_pending_return_request(
        client: TestClient,
        fake_container: SimpleNamespace,
) -> None:
    session_id, tool_loop, confirmation = _prepare_return_request(client, fake_container)
    session_url = f"/chat/sessions/{session_id}"

    response = client.post(f"{session_url}/cancel")

    assert response.status_code == 200
    body = response.json()
    assert body["tool_name"] == confirmation.tool_name
    assert body["status"] == "cancelled"
    assert body["error_code"] == "user_cancelled"

    session = client.get(session_url)
    assert session.json()["pending_confirmation"] is False
    assert client.post(f"{session_url}/confirm").status_code == 409
    assert tool_loop.cancelled_ids == [confirmation.confirmation_id]
    assert tool_loop.confirmed_ids == []


def test_chat_rejects_empty_message(
        client: TestClient,
        fake_container: SimpleNamespace,
        chat_service: ChatService,
) -> None:
    fake_container.chat_service = chat_service
    session_id = client.post("/chat/sessions").json()["session_id"]

    response = client.post(
        f"/chat/sessions/{session_id}/messages",
        json={"message": ""},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["request_id"] == response.headers["X-Request-ID"]

    session = client.get(f"/chat/sessions/{session_id}")
    assert session.json()["history_messages"] == 0

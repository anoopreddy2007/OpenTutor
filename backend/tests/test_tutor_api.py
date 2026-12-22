from fastapi.testclient import TestClient

from app.ai.providers.base import LLMProvider
from app.ai.tutor import TutorService
from app.api.tutor import get_tutor_service
from app.main import app


class FakeLLMProvider(LLMProvider):
    def __init__(self, reply: str = "What step should you try first?"):
        self.reply = reply
        self.last_prompt = None
        self.last_system_prompt = None

    def generate(self, prompt: str, *, system_prompt: str | None = None) -> str:
        self.last_prompt = prompt
        self.last_system_prompt = system_prompt
        return self.reply


class FailingLLMProvider(LLMProvider):
    def generate(self, prompt: str, *, system_prompt: str | None = None) -> str:
        raise ConnectionError("LLM unavailable")


client = TestClient(app)


def test_tutor_endpoint_returns_socratic_response():
    fake = FakeLLMProvider("Try checking the base case first.")
    app.dependency_overrides[get_tutor_service] = lambda: TutorService(fake)
    try:
        res = client.post(
            "/tutor",
            json={
                "user_id": 999999,
                "concept_id": 999999,
                "question": "How does recursion stop?",
                "hints_used": 0,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["response"] == "Try checking the base case first."
        assert data["socratic_level"] == 3
        assert data["socratic_level_name"] == "partial_example"
        assert data["fallback_used"] is False
    finally:
        app.dependency_overrides.clear()


def test_tutor_endpoint_falls_back_when_llm_unavailable():
    app.dependency_overrides[get_tutor_service] = lambda: TutorService(
        FailingLLMProvider()
    )
    try:
        res = client.post(
            "/tutor",
            json={
                "user_id": 999999,
                "concept_id": 999999,
                "question": "I still don't get it.",
                "hints_used": 3,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["socratic_level"] == 4
        assert data["socratic_level_name"] == "full_explanation"
        assert data["fallback_used"] is True
    finally:
        app.dependency_overrides.clear()

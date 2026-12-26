import os

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.providers.openai_compat import OpenAICompatibleProvider
from app.ai.socratic import select_socratic_level
from app.ai.tutor import TutorService
from app.database.connection import SessionLocal
from app.models.learner_state import LearnerState
from app.rag.retriever import ConceptRetriever

router = APIRouter(prefix="/tutor", tags=["tutor"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class TutorTurn(BaseModel):
    role: str
    text: str


class TutorRequest(BaseModel):
    user_id: int
    concept_id: int
    question: str = Field(min_length=1)
    course_id: int | None = None
    hints_used: int = Field(default=0, ge=0)
    misconception_detected: bool = False
    retrieved_context: str | None = None
    history: list[TutorTurn] = Field(default_factory=list)


class TutorResponse(BaseModel):
    response: str
    socratic_level: int
    socratic_level_name: str
    fallback_used: bool = False
    retrieved_concepts: list[str] = Field(default_factory=list)


def get_tutor_service() -> TutorService:
    provider = OpenAICompatibleProvider(
        base_url=os.getenv("OPENTUTOR_LLM_BASE_URL", "http://127.0.0.1:8080/v1"),
        model=os.getenv("OPENTUTOR_LLM_MODEL", "default"),
        api_key=os.getenv("OPENTUTOR_LLM_API_KEY"),
    )
    return TutorService(provider=provider)


def _format_retrieved_context(results: list[dict]) -> str | None:
    if not results:
        return None
    lines = []
    for item in results:
        desc = item.get("concept_description") or ""
        lines.append(
            f"- {item['topic_name']} / {item['concept_name']}: {desc}".strip()
        )
    return "\n".join(lines)


def _format_history(history: list[TutorTurn], limit: int = 6) -> str | None:
    if not history:
        return None
    lines = []
    for turn in history[-limit:]:
        label = "Student" if turn.role == "student" else "Tutor"
        lines.append(f"{label}: {turn.text.strip()}")
    return "Recent conversation:\n" + "\n".join(lines)


@router.post("", response_model=TutorResponse)
def ask_tutor(
    payload: TutorRequest,
    db: Session = Depends(get_db),
    tutor_service: TutorService = Depends(get_tutor_service),
) -> TutorResponse:
    learner_state = (
        db.query(LearnerState)
        .filter(
            LearnerState.user_id == payload.user_id,
            LearnerState.concept_id == payload.concept_id,
        )
        .first()
    )

    mastery = learner_state.mastery if learner_state else 0.0
    confidence = learner_state.confidence if learner_state else 0.0

    level = select_socratic_level(
        mastery=mastery,
        confidence=confidence,
        hints_used=payload.hints_used,
        misconception_detected=payload.misconception_detected,
    )

    retrieved_context = payload.retrieved_context
    retrieved_concepts: list[str] = []

    if retrieved_context is None:
        retriever = ConceptRetriever()
        matches = retriever.retrieve(
            db=db,
            query=payload.question,
            course_id=payload.course_id,
            limit=3,
        )
        retrieved_context = _format_retrieved_context(matches)
        retrieved_concepts = [m["concept_name"] for m in matches]

    history_block = _format_history(payload.history)
    if history_block:
        retrieved_context = (
            f"{retrieved_context}\n\n{history_block}"
            if retrieved_context
            else history_block
        )

    try:
        answer = tutor_service.generate_response(
            db=db,
            user_id=payload.user_id,
            concept_id=payload.concept_id,
            question=payload.question,
            hints_used=payload.hints_used,
            misconception_detected=payload.misconception_detected,
            retrieved_context=retrieved_context,
        )
        return TutorResponse(
            response=answer,
            socratic_level=level.level,
            socratic_level_name=level.name,
            fallback_used=False,
            retrieved_concepts=retrieved_concepts,
        )
    except Exception:
        return TutorResponse(
            response=level.instruction,
            socratic_level=level.level,
            socratic_level_name=level.name,
            fallback_used=True,
            retrieved_concepts=retrieved_concepts,
        )

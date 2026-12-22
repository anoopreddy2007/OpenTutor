from sqlalchemy.orm import Session

from app.ai.providers import LLMProvider
from app.ai.socratic import select_socratic_level
from app.models.learner_state import LearnerState


class TutorService:
    """Coordinates learner context, Socratic policy, and an LLM provider."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    def generate_response(
        self,
        db: Session,
        user_id: int,
        concept_id: int,
        question: str,
        *,
        hints_used: int = 0,
        misconception_detected: bool = False,
        retrieved_context: str | None = None,
    ) -> str:
        learner_state = (
            db.query(LearnerState)
            .filter(
                LearnerState.user_id == user_id,
                LearnerState.concept_id == concept_id,
            )
            .first()
        )

        if learner_state is None:
            mastery = 0.0
            confidence = 0.0
        else:
            mastery = learner_state.mastery
            confidence = learner_state.confidence

        level = select_socratic_level(
            mastery=mastery,
            confidence=confidence,
            hints_used=hints_used,
            misconception_detected=misconception_detected,
        )

        system_prompt = (
            "You are OpenTutor, an adaptive AI tutor. "
            f"Follow Socratic level L{level.level} ({level.name}): "
            f"{level.instruction}"
        )

        prompt_parts = [
            f"Learner mastery: {mastery:.2f}",
            f"Learner confidence: {confidence:.2f}",
            f"Socratic level: L{level.level} ({level.name})",
        ]

        if retrieved_context:
            prompt_parts.append(
                f"\nApproved course context:\n{retrieved_context}"
            )

        prompt_parts.append(f"\nStudent question:\n{question}")
        prompt = "\n".join(prompt_parts)

        return self.provider.generate(
            prompt,
            system_prompt=system_prompt,
        )

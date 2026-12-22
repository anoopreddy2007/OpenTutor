from app.ai.providers.base import LLMProvider
from app.ai.socratic import select_socratic_level
from app.ai.tutor import TutorService
from app.database.connection import SessionLocal
from app.models.concept import Concept
from app.models.course import Course
from app.models.learner_state import LearnerState
from app.models.topic import Topic
from app.models.user import User
import uuid


class RecordingLLMProvider(LLMProvider):
    def __init__(self):
        self.calls: list[dict] = []

    def generate(self, prompt: str, *, system_prompt: str | None = None) -> str:
        self.calls.append(
            {
                "prompt": prompt,
                "system_prompt": system_prompt or "",
            }
        )
        return f"OK: {system_prompt}"


def _setup_user_and_concept(db, mastery: float, confidence: float):
    tag = uuid.uuid4().hex[:8]
    user = User(username=f"eval_{tag}", email=f"eval_{tag}@example.com")
    course = Course(name=f"Eval Course {tag}")
    db.add_all([user, course])
    db.flush()

    topic = Topic(course_id=course.id, name=f"Topic {tag}")
    db.add(topic)
    db.flush()

    concept = Concept(topic_id=topic.id, name=f"Concept {tag}", difficulty=2)
    db.add(concept)
    db.flush()

    state = LearnerState(
        user_id=user.id,
        concept_id=concept.id,
        mastery=mastery,
        confidence=confidence,
        attempts_count=5,
        correct_count=int(round(mastery * 5)),
    )
    db.add(state)
    db.flush()
    return user, concept


def test_socratic_ladder_personalization_scenarios():
    student_a = select_socratic_level(mastery=0.85, confidence=0.80, hints_used=0)
    student_b = select_socratic_level(mastery=0.25, confidence=0.40, hints_used=2)
    student_c = select_socratic_level(
        mastery=0.40,
        confidence=1.0,
        hints_used=0,
        misconception_detected=True,
    )
    escalated = select_socratic_level(mastery=0.25, confidence=0.20, hints_used=3)

    assert student_a.level == 1
    assert student_a.name == "leading_question"

    assert student_b.level == 3
    assert student_b.name == "partial_example"

    assert student_c.level == 2
    assert student_c.name == "prerequisite_hint"

    assert escalated.level == 4
    assert escalated.name == "full_explanation"


def test_tutor_service_produces_distinct_prompts_per_student_state():
    db = SessionLocal()
    provider = RecordingLLMProvider()
    tutor = TutorService(provider=provider)
    question = "Why does a recursive function need a base case?"

    try:
        user_a, concept_a = _setup_user_and_concept(db, mastery=0.85, confidence=0.80)
        user_b, concept_b = _setup_user_and_concept(db, mastery=0.25, confidence=0.40)
        user_c, concept_c = _setup_user_and_concept(db, mastery=0.40, confidence=1.00)

        tutor.generate_response(db, user_a.id, concept_a.id, question, hints_used=0)
        tutor.generate_response(db, user_b.id, concept_b.id, question, hints_used=2)
        tutor.generate_response(
            db,
            user_c.id,
            concept_c.id,
            question,
            hints_used=0,
            misconception_detected=True,
        )

        assert len(provider.calls) == 3
        assert "L1 (leading_question)" in provider.calls[0]["system_prompt"]
        assert "L3 (partial_example)" in provider.calls[1]["system_prompt"]
        assert "L2 (prerequisite_hint)" in provider.calls[2]["system_prompt"]
    finally:
        db.rollback()
        db.close()

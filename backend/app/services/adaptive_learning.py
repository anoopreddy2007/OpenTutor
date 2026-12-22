from sqlalchemy.orm import Session

from app.models import LearnerState, Question
from app.services.learning_action import LearningAction, get_next_learning_action
from app.services.question_selection import select_next_question
from app.services.recommendation_service import recommend_next_concept


def select_next_learning_question(
    db: Session,
    user_id: int,
    learning_action: LearningAction | None = None,
) -> Question | None:
    """
    Select the next question for a learner.

    Pass an already-computed learning_action to avoid redundant
    recommendation and action lookups.
    """
    if learning_action is None:
        concept_id = recommend_next_concept(
            db=db,
            user_id=user_id,
        )
        if concept_id is None:
            return None

        learning_action = get_next_learning_action(
            db=db,
            user_id=user_id,
        )
        if learning_action.concept_id != concept_id:
            return None
    else:
        concept_id = learning_action.concept_id
        if concept_id is None:
            return None

    action = learning_action.action

    if action == "REVIEW_PREREQUISITES":
        return None

    questions = (
        db.query(Question)
        .filter(
            Question.concept_id == concept_id,
        )
        .all()
    )

    if not questions:
        return None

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

    return select_next_question(
        questions=questions,
        mastery=mastery,
        confidence=confidence,
        action=action,
    )

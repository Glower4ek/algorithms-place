import logging

from fastapi import APIRouter, Depends, HTTPException, status
from kombu.exceptions import OperationalError
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from backend.dependencies import check_teacher_role, get_current_user, get_db
from backend.models import GroupProblemLink, Problem, ReviewStatus, Submission, UsersRole
from backend.schemas import CurrentUser, ProblemAttemptsResponse, SubmissionCreate, SubmissionResponse, TaskStatus
from backend.worker import process_submission_dummy


router = APIRouter(tags=["Решения"])
logger = logging.getLogger(__name__)


def has_accepted_review(submission: Submission) -> bool:
    return bool(submission.reviews and submission.reviews[-1].status == ReviewStatus.ACCEPTED)


def get_task_status(attempts: list[Submission]) -> TaskStatus:
    if not attempts:
        return TaskStatus.NOT_STARTED
    if any(has_accepted_review(attempt) for attempt in attempts):
        return TaskStatus.ACCEPTED

    latest = attempts[0]
    if latest.reviews:
        return TaskStatus.REJECTED
    if latest.status == "PENDING":
        return TaskStatus.TESTING
    if latest.status == "ACCEPTED":
        return TaskStatus.ON_REVIEW
    return TaskStatus.REJECTED


@router.get("/submissions/my", response_model=list[SubmissionResponse])
def get_my_submissions(db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    statement = (
        select(Submission)
        .where(Submission.user_id == current_user.user_id)
        .options(selectinload(Submission.reviews))
        .order_by(Submission.send_time.desc(), Submission.id.desc())
    )
    return db.scalars(statement).all()


@router.get("/submissions", response_model=list[SubmissionResponse])
def get_all_submissions(db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    statement = select(Submission).options(selectinload(Submission.reviews)).order_by(Submission.id.desc())
    return db.scalars(statement).all()


@router.get("/submissions/{id}", response_model=SubmissionResponse)
def get_single_submission(id: int, db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    submission = db.get(Submission, id)
    if submission is None or (current_user.role != UsersRole.TEACHER and submission.user_id != current_user.user_id):
        raise HTTPException(status_code=404, detail="Решение не найдено")
    return submission


@router.post("/submissions", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
def create_submission(item: SubmissionCreate, db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    if db.get(Problem, item.problem_id) is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    if current_user.role == UsersRole.STUDENT and not db.scalar(select(GroupProblemLink.id).where(
        GroupProblemLink.group_id == current_user.group_id,
        GroupProblemLink.problem_id == item.problem_id,
    )):
        raise HTTPException(status_code=403, detail="Задача не назначена вашей группе")

    submission = Submission(**item.model_dump(), user_id=current_user.user_id)
    db.add(submission)
    db.flush()
    submission_id = submission.id
    db.commit()

    try:
        process_submission_dummy.delay(submission_id)
    except OperationalError:
        logger.exception("Could not queue submission %s", submission_id)
        db.execute(
            update(Submission)
            .where(Submission.id == submission_id, Submission.status == "PENDING")
            .values(status="ERROR", output="Не удалось запустить тестирование. Отправьте решение ещё раз.")
        )
        db.commit()
    return submission


@router.get("/problems/{problem_id}/attempts", response_model=ProblemAttemptsResponse)
def get_problem_attempts(problem_id: int, db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    if db.get(Problem, problem_id) is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    statement = (
        select(Submission)
        .where(Submission.problem_id == problem_id, Submission.user_id == current_user.user_id)
        .options(selectinload(Submission.reviews))
        .order_by(Submission.send_time.desc(), Submission.id.desc())
    )
    attempts = db.scalars(statement).all()
    latest = attempts[0] if attempts else None
    return ProblemAttemptsResponse(
        is_passed=get_task_status(attempts) == TaskStatus.ACCEPTED,
        current_status=latest.status if latest else None,
        latest_attempt=latest,
        attempts=attempts,
    )

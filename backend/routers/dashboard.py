from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.dependencies import get_current_user, get_db
from backend.models import GroupProblemLink, Problem, Review, Submission, Topic, User
from backend.routers.submissions import get_task_status
from backend.schemas import (
    CurrentUser,
    DashboardProgress,
    DashboardResponse,
    ProblemDashboard,
    TaskStatus,
    TeacherReply,
    TopicDashboardResponse,
)


router = APIRouter(tags=["Дашборд"])


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    assigned = db.execute(
        select(Problem, Topic, GroupProblemLink.deadline)
        .select_from(GroupProblemLink)
        .join(GroupProblemLink.problem)
        .outerjoin(Problem.topic)
        .where(GroupProblemLink.group_id == current_user.group_id)
        .order_by(Topic.id.nulls_last(), Problem.id, GroupProblemLink.id.desc())
    ).all()

    problem_ids = {problem.id for problem, _, _ in assigned}
    attempts_by_problem = defaultdict(list)
    if problem_ids:
        attempts = db.scalars(
            select(Submission)
            .where(Submission.user_id == current_user.user_id, Submission.problem_id.in_(problem_ids))
            .options(selectinload(Submission.reviews))
            .order_by(Submission.send_time.desc(), Submission.id.desc())
        )
        for attempt in attempts:
            attempts_by_problem[attempt.problem_id].append(attempt)

    topics: dict[int | None, TopicDashboardResponse] = {}
    statuses: dict[int, TaskStatus] = {}
    for problem, topic, deadline in assigned:
        if problem.id in statuses:
            continue
        task_status = get_task_status(attempts_by_problem[problem.id])
        statuses[problem.id] = task_status
        topic_id = topic.id if topic else None
        if topic_id not in topics:
            topics[topic_id] = TopicDashboardResponse(id=topic_id, name=topic.name if topic else "Без темы", problem=[])
        topics[topic_id].problem.append(
            ProblemDashboard(id=problem.id, title=problem.title, difficulty=problem.difficulty, status=task_status, deadline=deadline)
        )

    replies = []
    if problem_ids:
        rows = db.execute(
            select(Review, Submission, Problem, User)
            .join(Review.submission)
            .join(Submission.problem)
            .join(User, Review.user_id == User.id)
            .where(
                Submission.user_id == current_user.user_id,
                Submission.problem_id.in_(problem_ids),
                func.trim(Review.comment) != "",
            )
            .order_by(Review.id.desc())
            .limit(5)
        )
        replies = [
            TeacherReply(
                id=review.id,
                problem_id=problem.id,
                problem_title=problem.title,
                submission_id=submission.id,
                status=review.status,
                comment=review.comment,
                teacher_name=f"{teacher.last_name} {teacher.first_name}",
                send_time=submission.send_time,
            )
            for review, submission, problem, teacher in rows
        ]

    accepted = sum(value == TaskStatus.ACCEPTED for value in statuses.values())
    on_review = sum(value in {TaskStatus.TESTING, TaskStatus.ON_REVIEW} for value in statuses.values())
    return DashboardResponse(
        topics=list(topics.values()),
        progress=DashboardProgress(
            total=len(statuses),
            accepted=accepted,
            on_review=on_review,
            remaining=len(statuses) - accepted - on_review,
        ),
        teacher_replies=replies,
    )

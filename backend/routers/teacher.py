from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.dependencies import check_teacher_role, get_db
from backend.models import Group, GroupProblemLink, Problem, Review, Submission, User, UsersRole
from backend.routers.submissions import has_accepted_review
from backend.schemas import (
    CurrentUser,
    ReviewCreate,
    ReviewResponse,
    TeacherGroupResponse,
    TeacherGroupStudentSummary,
    TeacherProblemResponse,
    TeacherProblemSubmissionItem,
    TeacherStudentResponse,
    TeacherStudentSubmissionItem,
    TeacherSubmissionItem,
)


router = APIRouter(prefix="/teacher", tags=["Преподаватель"])


@router.get("/groups/{group_id}", response_model=TeacherGroupResponse)
def get_teacher_group_overview(group_id: int, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    group = db.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")

    students = db.scalars(
        select(User).where(User.group_id == group_id, User.role == UsersRole.STUDENT).order_by(User.last_name, User.id)
    ).all()
    submissions_by_student = defaultdict(list)
    if students:
        submissions = db.scalars(
            select(Submission)
            .where(Submission.user_id.in_([student.id for student in students]))
            .options(selectinload(Submission.reviews))
        )
        for submission in submissions:
            submissions_by_student[submission.user_id].append(submission)

    problems = db.scalars(
        select(Problem).join(GroupProblemLink).where(GroupProblemLink.group_id == group_id).order_by(Problem.id)
    ).unique().all()
    return TeacherGroupResponse(
        group_id=group.id,
        group_name=group.name,
        problems=problems,
        students=[
            TeacherGroupStudentSummary(
                student_id=student.id,
                student_name=f"{student.last_name} {student.first_name}",
                email=student.email,
                solved_problems_count=len({
                    submission.problem_id
                    for submission in submissions_by_student[student.id]
                    if has_accepted_review(submission)
                }),
                total_submissions=len(submissions_by_student[student.id]),
            )
            for student in students
        ],
    )


@router.get("/students/{student_id}", response_model=TeacherStudentResponse)
def get_teacher_student_submissions(student_id: int, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    student = db.get(User, student_id)
    if student is None or student.role != UsersRole.STUDENT:
        raise HTTPException(status_code=404, detail="Студент не найден")

    rows = db.execute(
        select(Submission, Problem)
        .join(Submission.problem)
        .where(Submission.user_id == student_id)
        .options(selectinload(Submission.reviews))
        .order_by(Submission.send_time.desc(), Submission.id.desc())
    )
    return TeacherStudentResponse(
        student_id=student.id,
        student_name=f"{student.last_name} {student.first_name}",
        email=student.email,
        group_id=student.group_id,
        submissions=[
            TeacherStudentSubmissionItem(
                **TeacherSubmissionItem.model_validate(submission).model_dump(),
                problem_id=problem.id,
                problem_title=problem.title,
            )
            for submission, problem in rows
        ],
    )


@router.get("/problems/{problem_id}", response_model=TeacherProblemResponse)
def get_teacher_problem_submissions(
    problem_id: int,
    group_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: CurrentUser = Depends(check_teacher_role),
):
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    statement = (
        select(Submission, User)
        .join(Submission.user)
        .where(Submission.problem_id == problem_id, User.role == UsersRole.STUDENT)
        .options(selectinload(Submission.reviews))
        .order_by(Submission.send_time.desc(), Submission.id.desc())
    )
    if group_id is not None:
        statement = statement.where(User.group_id == group_id)

    return TeacherProblemResponse(
        problem_id=problem.id,
        problem_title=problem.title,
        submissions=[
            TeacherProblemSubmissionItem(
                **TeacherSubmissionItem.model_validate(submission).model_dump(),
                student_id=student.id,
                student_name=f"{student.last_name} {student.first_name}",
                group_id=student.group_id,
            )
            for submission, student in db.execute(statement)
        ],
    )


@router.post("/reviews", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
def create_review(item: ReviewCreate, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    submission = db.get(Submission, item.submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail="Решение не найдено")
    if submission.status == "PENDING":
        raise HTTPException(status_code=409, detail="Тестирование решения ещё не завершено")

    review = Review(submission=submission, user_id=teacher.user_id, status=item.status, comment=item.comment.strip())
    db.add(review)
    db.commit()
    return review

from csv import Error as CSVError
from secrets import token_hex

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.dependencies import check_teacher_role, get_current_user, get_db
from backend.models import Group, GroupProblemLink, Problem, Test, Topic, UsersRole
from backend.problem_input import InputFormat, prepare_stdin
from backend.schemas import (
    CurrentUser,
    GroupCreate,
    GroupProblemLinkCreate,
    GroupResponse,
    ProblemCreate,
    ProblemDetailResponse,
    ProblemResponse,
    ProblemUpdate,
    TestCreate,
    TestResponse,
    TopicCreate,
    TopicResponse,
)


router = APIRouter()


def problem_details(problem: Problem, db: Session) -> ProblemDetailResponse:
    examples = db.execute(
        select(Test.input_data, Test.output_data)
        .where(Test.problem_id == problem.id, Test.is_hidden.is_(False))
        .order_by(Test.id)
    ).mappings().all()
    return ProblemDetailResponse.model_validate({
        **ProblemResponse.model_validate(problem).model_dump(),
        "examples": examples,
        "starter_code": problem.starter_code,
    })


@router.get("/problems/{id}", response_model=ProblemDetailResponse, tags=["Задачи"])
def get_single_problem(id: int, db: Session = Depends(get_db)):
    problem = db.get(Problem, id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return problem_details(problem, db)


@router.patch("/problems/{id}", response_model=ProblemDetailResponse, tags=["Задачи"])
def update_problem(
    id: int,
    changes: ProblemUpdate,
    db: Session = Depends(get_db),
    teacher: CurrentUser = Depends(check_teacher_role),
):
    # Keep the input format and existing tests consistent with concurrent test creation.
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    problem = db.get(Problem, id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    if "topic_id" in changes and db.get(Topic, changes["topic_id"]) is None:
        raise HTTPException(status_code=404, detail="Тема не найдена")

    previous_format = problem.resolved_input_format
    for name, value in changes.items():
        setattr(problem, name, value)
    if previous_format != InputFormat.CSV and problem.resolved_input_format == InputFormat.CSV:
        inputs = db.scalars(select(Test.input_data).where(Test.problem_id == id))
        try:
            for input_data in inputs:
                prepare_stdin(input_data, InputFormat.CSV)
        except CSVError as error:
            raise HTTPException(status_code=422, detail="В одном из тестов неверный формат входных данных для CSV.") from error

    result = problem_details(problem, db)
    db.commit()
    return result


@router.get("/problems", response_model=list[ProblemResponse], tags=["Задачи"])
def get_problems(db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    statement = select(Problem).order_by(Problem.id)
    if current_user.role != UsersRole.TEACHER:
        statement = statement.join(GroupProblemLink).where(GroupProblemLink.group_id == current_user.group_id)
    return db.scalars(statement).unique().all()


@router.post("/problems/create", response_model=ProblemResponse, status_code=status.HTTP_201_CREATED, tags=["Задачи"])
def create_problem(item: ProblemCreate, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    if db.get(Topic, item.topic_id) is None:
        raise HTTPException(status_code=404, detail="Тема не найдена")
    problem = Problem(**item.model_dump())
    db.add(problem)
    db.commit()
    return problem


@router.post("/problems/link", response_model=GroupProblemLinkCreate, status_code=status.HTTP_201_CREATED, tags=["Задачи"])
def link_problem_to_group(
    item: GroupProblemLinkCreate,
    db: Session = Depends(get_db),
    teacher: CurrentUser = Depends(check_teacher_role),
):
    if db.get(Group, item.group_id) is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    if db.get(Problem, item.problem_id) is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    # Begin with a write so concurrent requests cannot both create the same link in SQLite.
    existing = db.execute(
        update(GroupProblemLink)
        .where(GroupProblemLink.group_id == item.group_id, GroupProblemLink.problem_id == item.problem_id)
        .values(deadline=item.deadline)
    )
    if not existing.rowcount:
        db.add(GroupProblemLink(**item.model_dump()))
    db.commit()
    return item


@router.post("/problems/{id}/tests", response_model=TestResponse, status_code=status.HTTP_201_CREATED, tags=["Задачи"])
def create_test(id: int, item: TestCreate, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    problem = db.get(Problem, id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    try:
        prepare_stdin(item.input_data, problem.resolved_input_format)
    except CSVError as error:
        raise HTTPException(status_code=422, detail="Проверьте разделители и кавычки во входных данных теста.") from error
    test = Test(problem_id=id, **item.model_dump())
    db.add(test)
    db.commit()
    return test


@router.get("/groups", response_model=list[GroupResponse], tags=["Группы"])
def get_groups(db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    return db.scalars(select(Group).order_by(Group.id)).all()


@router.post("/groups", response_model=GroupResponse, status_code=status.HTTP_201_CREATED, tags=["Группы"])
def create_group(item: GroupCreate, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    for _ in range(3):
        group = Group(name=item.name, invite_code=token_hex(8).upper())
        db.add(group)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            return group
    raise HTTPException(status_code=503, detail="Не удалось создать код приглашения. Попробуйте ещё раз.")


@router.get("/topics", response_model=list[TopicResponse], tags=["Темы"])
def get_topics(db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    return db.scalars(select(Topic).order_by(Topic.id)).all()


@router.post("/topics", response_model=TopicResponse, status_code=status.HTTP_201_CREATED, tags=["Темы"])
def create_topic(item: TopicCreate, db: Session = Depends(get_db), teacher: CurrentUser = Depends(check_teacher_role)):
    topic = Topic(name=item.name)
    db.add(topic)
    db.commit()
    return topic

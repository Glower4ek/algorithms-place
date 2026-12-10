import uvicorn
from fastapi import FastAPI, Depends, HTTPException, status
from backend.dependencies import get_db, get_current_user, check_teacher_role
from backend.schemas import *
from sqlalchemy.orm import Session, contains_eager
from backend.models import Submission, Problem, User, GroupProblemLink, Topic, Group
from sqlalchemy import select, exists, desc
from backend.security import get_password_hash, verify_password, create_access_token
from fastapi.security import OAuth2PasswordRequestForm
from backend.worker import process_submission_dummy
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Разрешает запросы отовсюду
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.get("/submissions/my", response_model=list[SubmissionResponse], tags=["Решения"])
def get_my_submissions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    stmt = select(Submission).where(Submission.user_id == current_user.id)

    submissions = db.scalars(stmt).all()

    return submissions

#для учителя
@app.get("/submissions", response_model=list[SubmissionResponse], tags=["Решения"])
def get_all_submissions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "TEACHER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ разрешён только преподавателю"
        )

    stmt = select(Submission).order_by(Submission.id.desc())
    return db.scalars(stmt).all()


@app.get("/submissions/{id}", response_model=SubmissionResponse, tags=["Решения"])
def get_single_submission(id: int, db: Session = Depends(get_db)):
    stmt = select(Submission).where(Submission.id == id)

    submission = db.scalar(stmt)
    if not submission:
        raise HTTPException(status_code=404, detail="Решение не найдено")

    return submission


@app.post("/submissions", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED, tags=["Решения"])
def create_submission(item: SubmissionCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    new_submission = Submission(
        input_code=item.input_code,
        problem_id=item.problem_id,
        notes=item.notes,
        user_id=current_user.id
    )
    db.add(new_submission)
    db.commit()
    db.refresh(new_submission)

    process_submission_dummy.delay(new_submission.id)

    return new_submission

@app.get("/problems/{id}", response_model=ProblemResponse, tags=["Проблемы"])
def get_single_problem(id: int, db: Session = Depends(get_db)):
    stmt = select(Problem).where(Problem.id == id)

    problem = db.scalar(stmt)
    if not problem:
        raise HTTPException(status_code=404, detail="Проблема не найдена")

    return problem


@app.get("/problems", response_model=list[ProblemResponse], tags=["Проблемы"])
def get_problems(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    stmt = select(Problem).join(GroupProblemLink).where(GroupProblemLink.group_id == current_user.group_id)
    problem = db.scalars(stmt).all()
    return problem


@app.post("/problems/create", response_model=ProblemResponse, status_code=status.HTTP_201_CREATED, tags=["Проблемы"])
def create_problem(item: ProblemCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role == "STUDENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Отказано в доступе."
        )

    new_problem = Problem(
        title=item.title,
        description=item.description,
        difficulty=item.difficulty,
        topic_id=item.topic_id
    )
    db.add(new_problem)
    db.commit()
    db.refresh(new_problem)
    return new_problem


@app.get("/index")
def index():
    return "Типо главная"


@app.get("/dashboard", response_model=list[TopicDashboardResponse], tags=["Дашборд"])
def get_dashboard(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    stmt = (
        select(Topic)
        .join(Topic.problem)
        .join(GroupProblemLink, GroupProblemLink.problem_id == Problem.id)
        .where(GroupProblemLink.group_id == current_user.group_id)
        # Указываем SQLAlchemy упаковать отфильтрованные задачи внутрь тем
        .options(contains_eager(Topic.problem))
    )

    # Вызов .unique() обязателен при джоине связей один-ко-многим,
    # чтобы темы не дублировались в итоговом списке
    topics = db.scalars(stmt).unique().all()

    return topics


@app.post("/problems/link", response_model=GroupProblemLinkCreate, status_code=status.HTTP_201_CREATED, tags=["Проблемы"])
def link_problem_to_group(item: GroupProblemLinkCreate, db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    if current_user.role == "STUDENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Отказано в доступе."
        )
    stmt = (select(GroupProblemLink).where(GroupProblemLink.group_id == item.group_id,
                                           GroupProblemLink.problem_id == item.problem_id))
    existing_link = db.scalar(stmt)
    if not existing_link:
        new_link = GroupProblemLink(
            group_id=item.group_id,
            problem_id=item.problem_id,
            deadline=item.deadline
        )
        db.add(new_link)
        db.commit()
        db.refresh(new_link)
        return new_link
    else:
        existing_link.deadline = item.deadline
        db.commit()
        db.refresh(existing_link)
        return existing_link


@app.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=RegisterNewUserResponse, tags=["Auth"])
def create_new_user(user_data: RegisterNewUser, db: Session = Depends(get_db)):
    stmt = select(exists().where(User.email == user_data.email))
    is_exists = db.scalar(stmt)
    if is_exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь уже зарегистрирован."
        )
    else:
        hash_pass = get_password_hash(user_data.password)

        new_user = User(
            email=user_data.email,
            group_id=user_data.group_id,
            password_hash=hash_pass,
            first_name=user_data.first_name,
            middle_name=user_data.middle_name,
            last_name=user_data.last_name,
            role="STUDENT"
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user


@app.post("/auth/login", status_code=status.HTTP_202_ACCEPTED, response_model=TokenResponse, tags=["Auth"])
def login_user(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    stmt = select(User).where(User.email == form_data.username)
    user = db.scalar(stmt)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь ещё не зарегистрирован."
        )
    else:

        is_pass_correct = verify_password(form_data.password, user.password_hash)
        if is_pass_correct:
            payload = {
                "sub": str(user.id),
                "role": user.role,
                "group_id": user.group_id
            }
            access_token = create_access_token(payload)
            return {"access_token": access_token, "token_type": "bearer"}
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Неверный логин или пароль"
            )


# Отдаём папки со скриптами, стилями и картинками
app.mount("/js", StaticFiles(directory="frontend/js"), name="js")
app.mount("/css", StaticFiles(directory="frontend/css"), name="css")
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")

# Отдаём HTML-страницы из папки frontend/html
app.mount("/html", StaticFiles(directory="frontend/html", html=True), name="html")

@app.get(
    "/problems/{problem_id}/attempts",
    response_model=ProblemAttemptsResponse,
    tags=["Решения"]
)
def get_problem_attempts(
    problem_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user)
):
    stmt = (
        select(Submission)
        .where(
            Submission.problem_id == problem_id,
            Submission.user_id == current_user.user_id
        )
        .order_by(desc(Submission.send_time))
    )
    attempts = db.scalars(stmt).all()

    if not attempts:
        return ProblemAttemptsResponse(
            is_passed=False,
            current_status=None,
            latest_attempt=None,
            attempts=[]
        )

    latest = attempts[0]
    return ProblemAttemptsResponse(
        is_passed=(latest.status == "ACCEPTED"),
        current_status=latest.status,
        latest_attempt=latest,
        attempts=attempts
    )

from backend.dependencies import get_db, get_current_user, check_teacher_role

# 1. Просмотр по группе: список студентов и их прогресс
@app.get(
    "/teacher/groups/{group_id}",
    response_model=TeacherGroupResponse,
    tags=["Преподаватель"]
)
def get_teacher_group_overview(
    group_id: int,
    db: Session = Depends(get_db),
    teacher: CurrentUser = Depends(check_teacher_role)
):
    group = db.scalar(select(Group).where(Group.id == group_id))
    if not group:
        raise HTTPException(status_code=404, detail="Группа не найдена")

    students = db.scalars(
        select(User).where(User.group_id == group_id, User.role == "STUDENT")
    ).all()

    student_ids = [s.id for s in students]
    submissions = []
    if student_ids:
        submissions = db.scalars(
            select(Submission).where(Submission.user_id.in_(student_ids))
        ).all()

    # Группируем сабмишены по student_id
    subs_by_student: dict[int, list[Submission]] = {sid: [] for sid in student_ids}
    for sub in submissions:
        subs_by_student[sub.user_id].append(sub)

    result_students = []
    for student in students:
        st_subs = subs_by_student.get(student.id, [])
        solved_ids = {s.problem_id for s in st_subs if s.status == "ACCEPTED"}
        result_students.append(
            TeacherGroupStudentSummary(
                student_id=student.id,
                student_name=f"{student.last_name} {student.first_name}",
                email=student.email,
                solved_problems_count=len(solved_ids),
                total_submissions=len(st_subs)
            )
        )

    return TeacherGroupResponse(
        group_id=group.id,
        group_name=group.name,
        students=result_students
    )


# 2. Просмотр по каждому студенту: все его решения с кодом и выводом
@app.get(
    "/teacher/students/{student_id}",
    response_model=TeacherStudentResponse,
    tags=["Преподаватель"]
)
def get_teacher_student_submissions(
    student_id: int,
    db: Session = Depends(get_db),
    teacher: CurrentUser = Depends(check_teacher_role)
):
    student = db.scalar(select(User).where(User.id == student_id))
    if not student:
        raise HTTPException(status_code=404, detail="Студент не найден")

    rows = db.execute(
        select(Submission, Problem)
        .join(Problem, Submission.problem_id == Problem.id)
        .where(Submission.user_id == student_id)
        .order_by(desc(Submission.send_time))
    ).all()

    items = [
        TeacherStudentSubmissionItem(
            submission_id=sub.id,
            problem_id=prob.id,
            problem_title=prob.title,
            status=sub.status,
            input_code=sub.input_code,
            output=sub.output,
            speed=sub.speed,
            memory=sub.memory,
            send_time=sub.send_time
        )
        for sub, prob in rows
    ]

    return TeacherStudentResponse(
        student_id=student.id,
        student_name=f"{student.last_name} {student.first_name}",
        email=student.email,
        group_id=student.group_id,
        submissions=items
    )


# 3. Просмотр по проблеме: кто и как её сдавал (можно дополнительно отфильтровать по group_id)
@app.get(
    "/teacher/problems/{problem_id}",
    response_model=TeacherProblemResponse,
    tags=["Преподаватель"]
)
def get_teacher_problem_submissions(
    problem_id: int,
    group_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: CurrentUser = Depends(check_teacher_role)
):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))
    if not problem:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    stmt = (
        select(Submission, User)
        .join(User, Submission.user_id == User.id)
        .where(Submission.problem_id == problem_id)
        .order_by(desc(Submission.send_time))
    )

    if group_id is not None:
        stmt = stmt.where(User.group_id == group_id)

    rows = db.execute(stmt).all()

    items = [
        TeacherProblemSubmissionItem(
            submission_id=sub.id,
            student_id=user.id,
            student_name=f"{user.last_name} {user.first_name}",
            group_id=user.group_id,
            status=sub.status,
            input_code=sub.input_code,
            output=sub.output,
            speed=sub.speed,
            memory=sub.memory,
            send_time=sub.send_time
        )
        for sub, user in rows
    ]

    return TeacherProblemResponse(
        problem_id=problem.id,
        problem_title=problem.title,
        submissions=items
    )


# страница по умолчанию
@app.get("/")
async def read_root():
    return FileResponse("frontend/html/login.html")


@app.get("/index.html")
async def read_index():
    return FileResponse("frontend/html/index.html")

@app.get("/task.html")
async def read_task():
    return FileResponse("frontend/html/task.html")

@app.get("/login.html")
async def read_login():
    return FileResponse("frontend/html/login.html")

@app.get("/reg.html")
async def read_login():
    return FileResponse("frontend/html/reg.html")

if __name__ == "__main__":
    uvicorn.run('backend.main:app', reload=True)
    uvicorn.run('backend.main:app', reload=True)
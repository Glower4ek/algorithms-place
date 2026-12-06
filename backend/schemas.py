from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field



# Схема для приема данных от клиента (прием решения кода)
class SubmissionCreate(BaseModel):
    input_code: str = Field(examples=["print('Hello World!')\n"])
    problem_id: int
    notes: str | None = None
    # ID пользователя будет браться из токена авторизации,
    # а время и статус (PENDING) база проставит сама.

    model_config = ConfigDict(from_attributes=True)

class SubmissionResponse(BaseModel):
    id: int
    status: str
    speed: int | None = None
    memory: float | None = None
    notes: str | None = None
    # строка ниже делает так, что Pydantic понимает объекты SQLAlchemy

    model_config = ConfigDict(from_attributes=True)

class ProblemResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    difficulty: str

    model_config = ConfigDict(from_attributes=True)

class ProblemCreate(BaseModel):
    # ID создается базой данных самостоятельно
    title: str
    description: str | None = None
    difficulty: str
    topic_id: int | None = None

    model_config = ConfigDict(from_attributes=True)

class ProblemDashboard(BaseModel):
    id: int
    title: str
    difficulty: str

    model_config = ConfigDict(from_attributes=True)


class TopicDashboardResponse(BaseModel):
    id: int
    name: str
    problem: list[ProblemDashboard]

    model_config = ConfigDict(from_attributes=True)

class GroupProblemLinkCreate(BaseModel):
    # ID создается базой данных самостоятельно
    group_id: int
    problem_id: int

    deadline: datetime | None = None



class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"

class RegisterNewUser(BaseModel):
    email: EmailStr
    first_name: str
    middle_name: str
    last_name: str
    password: str
    group_id: int | None = None

class RegisterNewUserResponse(BaseModel):
    email: EmailStr
    first_name: str
    middle_name: str
    last_name: str
    role: str
    password_hash: str
    group_id: int | None = None

# Схема для dependencies.py
class CurrentUser(BaseModel):
    user_id: int
    group_id: int | None = None
    role: str

class ProblemAttemptsResponse(BaseModel):
    is_passed: bool
    current_status: str | None = None
    latest_attempt: SubmissionResponse | None = None
    attempts: list[SubmissionResponse]


# --- 1. Просмотр по группе ---
class TeacherGroupStudentSummary(BaseModel):
    student_id: int
    student_name: str
    email: str
    solved_problems_count: int   # Сколько уникальных задач сдано (ACCEPTED)
    total_submissions: int       # Всего попыток

class TeacherGroupResponse(BaseModel):
    group_id: int
    group_name: str
    students: list[TeacherGroupStudentSummary]


# --- 2. Просмотр по конкретному студенту ---
class TeacherStudentSubmissionItem(BaseModel):
    submission_id: int
    problem_id: int
    problem_title: str
    status: str
    input_code: str
    output: str | None = None
    speed: int | None = None
    memory: float | None = None
    send_time: datetime

class TeacherStudentResponse(BaseModel):
    student_id: int
    student_name: str
    email: str
    group_id: int | None = None
    submissions: list[TeacherStudentSubmissionItem]


# --- 3. Просмотр по задаче ---
class TeacherProblemSubmissionItem(BaseModel):
    submission_id: int
    student_id: int
    student_name: str
    group_id: int | None = None
    status: str
    input_code: str
    output: str | None = None
    speed: int | None = None
    memory: float | None = None
    send_time: datetime

class TeacherProblemResponse(BaseModel):
    problem_id: int
    problem_title: str
    submissions: list[TeacherProblemSubmissionItem]

#TODO ручки(и схемы) для входа препода и студента должны быть разными, и схемы для них тоже,
# ибо схема на вход студента будет учитывать group_id, а регистрация препода нет.
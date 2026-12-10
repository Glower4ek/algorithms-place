from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, AliasChoices, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, field_validator
from typing_extensions import TypedDict

from backend.models import ReviewStatus
from backend.problem_input import InputFormat


def add_utc_offset(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def round_legacy_speed(value):
    return round(value) if isinstance(value, float) else value


SubmissionTime = Annotated[datetime, AfterValidator(add_utc_offset)]
SubmissionSpeed = Annotated[int, BeforeValidator(round_legacy_speed)]


class ReviewCreate(BaseModel):
    submission_id: int
    status: ReviewStatus
    comment: str = ""


class ReviewResponse(ReviewCreate):
    id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)


class SubmissionCreate(BaseModel):
    input_code: str = Field(examples=["print('Hello World!')\n"], min_length=1)
    problem_id: int
    notes: str | None = None


class SubmissionResponse(BaseModel):
    id: int
    problem_id: int
    status: str
    input_code: str
    output: str | None = None
    send_time: SubmissionTime
    speed: SubmissionSpeed | None = None
    memory: float | None = None
    notes: str | None = None
    reviews: list[ReviewResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ProblemResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    difficulty: str
    topic_id: int | None = None
    input_format: InputFormat = Field(default=InputFormat.RAW, validation_alias=AliasChoices("resolved_input_format", "input_format"))

    model_config = ConfigDict(from_attributes=True)


class ProblemExample(BaseModel):
    input_data: str
    output_data: str


class ProblemDetailResponse(ProblemResponse):
    examples: list[ProblemExample]
    starter_code: str | None = None


ProblemTitle = Annotated[str, Field(min_length=1, max_length=120)]
ProblemDifficulty = Annotated[str, Field(min_length=1, max_length=30)]


class ProblemCreate(BaseModel):
    title: ProblemTitle
    description: str | None = None
    starter_code: str | None = None
    input_format: InputFormat | None = None
    difficulty: ProblemDifficulty
    topic_id: int


class ProblemUpdate(TypedDict, total=False):
    title: ProblemTitle
    description: str | None
    starter_code: str | None
    input_format: InputFormat | None
    difficulty: ProblemDifficulty
    topic_id: int


class TestCreate(BaseModel):
    input_data: str
    output_data: str
    is_hidden: bool = True


class TestResponse(TestCreate):
    id: int
    problem_id: int

    model_config = ConfigDict(from_attributes=True)


class TaskStatus(StrEnum):
    NOT_STARTED = "NOT_STARTED"
    TESTING = "TESTING"
    ON_REVIEW = "ON_REVIEW"
    REJECTED = "REJECTED"
    ACCEPTED = "ACCEPTED"


class ProblemDashboard(BaseModel):
    id: int
    title: str
    difficulty: str
    status: TaskStatus
    deadline: datetime | None = None


class TopicDashboardResponse(BaseModel):
    id: int | None
    name: str
    problem: list[ProblemDashboard]


class DashboardProgress(BaseModel):
    total: int
    accepted: int
    on_review: int
    remaining: int


class TeacherReply(BaseModel):
    id: int
    problem_id: int
    problem_title: str
    submission_id: int
    status: ReviewStatus
    comment: str
    teacher_name: str
    send_time: SubmissionTime


class DashboardResponse(BaseModel):
    topics: list[TopicDashboardResponse]
    progress: DashboardProgress
    teacher_replies: list[TeacherReply]


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=30)

    model_config = ConfigDict(str_strip_whitespace=True)


class GroupResponse(GroupCreate):
    id: int
    invite_code: str

    model_config = ConfigDict(from_attributes=True)


class TopicCreate(BaseModel):
    name: str = Field(min_length=1)

    model_config = ConfigDict(str_strip_whitespace=True)


class TopicResponse(TopicCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)


class GroupProblemLinkCreate(BaseModel):
    group_id: int
    problem_id: int
    deadline: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"


class RegisterTeacher(BaseModel):
    email: EmailStr = Field(max_length=60)
    first_name: str = Field(min_length=1, max_length=30)
    middle_name: str | None = Field(default=None, max_length=30)
    last_name: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Пароль не должен превышать 72 байта")
        return value


class RegisterNewUser(RegisterTeacher):
    invite_code: str = Field(min_length=1, max_length=16)


class RegisterNewUserResponse(BaseModel):
    email: EmailStr
    first_name: str
    middle_name: str | None = None
    last_name: str
    role: str
    group_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class CurrentUser(BaseModel):
    user_id: int
    group_id: int | None = None
    role: str


class UserProfile(CurrentUser):
    first_name: str
    middle_name: str | None = None
    last_name: str


class ProblemAttemptsResponse(BaseModel):
    is_passed: bool
    current_status: str | None = None
    latest_attempt: SubmissionResponse | None = None
    attempts: list[SubmissionResponse]


class TeacherGroupStudentSummary(BaseModel):
    student_id: int
    student_name: str
    email: str
    solved_problems_count: int
    total_submissions: int


class TeacherGroupResponse(BaseModel):
    group_id: int
    group_name: str
    students: list[TeacherGroupStudentSummary]
    problems: list[ProblemResponse]


class TeacherSubmissionItem(BaseModel):
    submission_id: int = Field(validation_alias=AliasChoices("submission_id", "id"))
    status: str
    input_code: str
    output: str | None = None
    speed: SubmissionSpeed | None = None
    memory: float | None = None
    send_time: SubmissionTime
    reviews: list[ReviewResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class TeacherStudentSubmissionItem(TeacherSubmissionItem):
    problem_id: int
    problem_title: str


class TeacherStudentResponse(BaseModel):
    student_id: int
    student_name: str
    email: str
    group_id: int | None = None
    submissions: list[TeacherStudentSubmissionItem]


class TeacherProblemSubmissionItem(TeacherSubmissionItem):
    student_id: int
    student_name: str
    group_id: int | None = None


class TeacherProblemResponse(BaseModel):
    problem_id: int
    problem_title: str
    submissions: list[TeacherProblemSubmissionItem]

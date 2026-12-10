from sqlalchemy import Integer, Float, String, Text, ForeignKey, Boolean, func, DateTime
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import declarative_base, Mapped, mapped_column
from sqlalchemy.orm import relationship
import enum

from backend.problem_input import InputFormat, infer_legacy_input_format


Base = declarative_base()

class Group(Base):
    __tablename__ = "groups"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(30))
    invite_code: Mapped[str] = mapped_column(String(16), unique=True)

    # relationship для получения всех студентов группы (group.users)
    users: Mapped[list["User"]] = relationship(back_populates="group")
    problem_links: Mapped[list["GroupProblemLink"]] = relationship(back_populates="group")

class UsersRole(str, enum.Enum):
    TEACHER = "TEACHER"
    STUDENT = "STUDENT"
    MODERATOR = "MODERATOR"

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(60), unique=True)
    first_name: Mapped[str] = mapped_column(String(30))
    middle_name: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    last_name: Mapped[str] = mapped_column(String(30))
    role: Mapped[UsersRole] = mapped_column(default=UsersRole.STUDENT)
    password_hash: Mapped[str] = mapped_column(Text)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id"), nullable=True)

    # relationship для получения группы студента (user.group)
    group: Mapped["Group | None"] = relationship(back_populates="users")

class Problem(Base):
    __tablename__ = 'problems'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    starter_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_format: Mapped[str | None] = mapped_column(String(3), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(30))
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id"))

    # relationship для получения всех тестов у проблемы (problem.tests)
    tests: Mapped[list["Test"]] = relationship(back_populates="problem")
    # relationship для получения темы у проблемы (problem.topic)
    topic: Mapped["Topic"] = relationship(back_populates="problem")
    group_links: Mapped[list["GroupProblemLink"]] = relationship(back_populates="problem")

    @property
    def resolved_input_format(self) -> InputFormat:
        if self.input_format is not None:
            return InputFormat(self.input_format)
        return infer_legacy_input_format(self.starter_code)

class Test(Base):
    __tablename__ = "tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    input_data: Mapped[str] = mapped_column(Text)
    output_data: Mapped[str] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(Boolean)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"))

    # relationship для получения всех проблем у  (problem.tests)
    problem: Mapped["Problem"] = relationship(back_populates="tests")

class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    input_code: Mapped[str] = (mapped_column(Text))
    status: Mapped[str] = mapped_column(default="PENDING")
    # Пока не будет выбора ЯП.
    #code_lang: Mapped[#SubmissionLangSelect] = mapped_column(Enum(SubmissionLangSelect))
    send_time: Mapped[datetime] = mapped_column(server_default=func.now())
    speed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="Скорость решения задачи в мс")
    memory: Mapped[Optional[float]] = mapped_column(Float, nullable=True, comment="Пиковая память в мегабайтах")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    # Связи для получения ФИО студента, названия задачи и ревью
    user: Mapped["User"] = relationship()
    problem: Mapped["Problem"] = relationship()
    reviews: Mapped[list["Review"]] = relationship(back_populates="submission", order_by="Review.id")

class ReviewStatus(str, enum.Enum):
    ACCEPTED = "ACCEPTED"
    INCORRECT = "INCORRECT"

class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer , primary_key=True)

    status: Mapped[ReviewStatus] = mapped_column()
    comment: Mapped[str] = mapped_column(Text)

    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    submission: Mapped["Submission"] = relationship(back_populates="reviews")

class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(Integer , primary_key=True)
    name: Mapped[str] = mapped_column(Text)

    problem: Mapped[list["Problem"]] = relationship(back_populates="topic")

class GroupProblemLink(Base):
    __tablename__ = "group_problems_links"

    id: Mapped[int] = mapped_column(Integer , primary_key=True)

    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"))


    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Двусторонние связи
    group: Mapped["Group"] = relationship(back_populates="problem_links")
    problem: Mapped["Problem"] = relationship(back_populates="group_links")

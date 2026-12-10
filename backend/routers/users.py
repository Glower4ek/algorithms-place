import os
from secrets import compare_digest

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import insert, literal, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.dependencies import get_current_user, get_db, get_optional_current_user
from backend.models import Group, User, UsersRole
from backend.schemas import CurrentUser, RegisterNewUser, RegisterNewUserResponse, RegisterTeacher, TokenResponse, UserProfile
from backend.security import create_access_token, get_password_hash, verify_password


router = APIRouter(tags=["Auth"])


def registration_values(data: RegisterTeacher, role: UsersRole, group_id: int | None = None) -> dict:
    return {
        "email": data.email,
        "first_name": data.first_name,
        "middle_name": data.middle_name,
        "last_name": data.last_name,
        "password_hash": get_password_hash(data.password),
        "role": role,
        "group_id": group_id,
    }


def register_user(db: Session, values: dict) -> User:
    user = User(**values)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Пользователь уже зарегистрирован.") from error
    return user


@router.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=RegisterNewUserResponse)
def create_student(data: RegisterNewUser, db: Session = Depends(get_db)):
    invite_code = data.invite_code.strip()
    group_id = db.scalar(select(Group.id).where(Group.invite_code == invite_code))
    if group_id is None and invite_code != invite_code.upper():
        group_id = db.scalar(select(Group.id).where(Group.invite_code == invite_code.upper()))
    if group_id is None:
        raise HTTPException(status_code=400, detail="Неверный код приглашения.")
    return register_user(db, registration_values(data, UsersRole.STUDENT, group_id))


@router.post("/auth/register/teacher", status_code=status.HTTP_201_CREATED, response_model=RegisterNewUserResponse)
def create_teacher(
    data: RegisterTeacher,
    db: Session = Depends(get_db),
    current_user: CurrentUser | None = Depends(get_optional_current_user),
    x_teacher_bootstrap_token: str | None = Header(default=None),
):
    if current_user and current_user.role == UsersRole.TEACHER:
        teacher = db.get(User, current_user.user_id)
        if teacher and teacher.role == UsersRole.TEACHER:
            return register_user(db, registration_values(data, UsersRole.TEACHER))

    bootstrap_token = os.getenv("TEACHER_BOOTSTRAP_TOKEN")
    if not (bootstrap_token and x_teacher_bootstrap_token and compare_digest(
        bootstrap_token.encode(), x_teacher_bootstrap_token.encode()
    )):
        raise HTTPException(status_code=403, detail="Для регистрации требуются права преподавателя.")

    # The eligibility check and insert are one statement, including during concurrent bootstrap requests.
    values = registration_values(data, UsersRole.TEACHER)
    teacher_exists = select(User.id).where(User.role == UsersRole.TEACHER).exists()
    new_teacher = select(*[literal(value) for value in values.values()]).where(~teacher_exists)
    try:
        teacher = db.scalar(insert(User).from_select(list(values), new_teacher).returning(User))
        if teacher is None:
            raise HTTPException(status_code=403, detail="Первый преподаватель уже зарегистрирован.")
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Пользователь уже зарегистрирован.") from error
    return teacher


@router.post("/auth/login", status_code=status.HTTP_202_ACCEPTED, response_model=TokenResponse)
def login_user(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    user = db.scalar(select(User).where(User.email == form_data.username))
    if user is None or len(form_data.password.encode("utf-8")) > 72 or not verify_password(
        form_data.password, user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token({"sub": str(user.id), "role": user.role, "group_id": user.group_id})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserProfile)
def get_profile(db: Session = Depends(get_db), current_user: CurrentUser = Depends(get_current_user)):
    user = db.get(User, current_user.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Пользователь не найден")
    return UserProfile(
        user_id=user.id,
        role=user.role,
        group_id=user.group_id,
        first_name=user.first_name,
        middle_name=user.middle_name,
        last_name=user.last_name,
    )

import os

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from backend.database import Session as SessionLocal
from backend.schemas import CurrentUser

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUser:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Требуется вход в аккаунт",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        group_id: int | None = payload.get("group_id")
        role: str = payload.get("role")

        if user_id is None or role is None:
            raise credentials_exception

        return CurrentUser(user_id=int(user_id), group_id=group_id, role=role)

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Срок действия токена истёк",
            headers={"WWW-Authenticate": "bearer"}
        )

    except (jwt.PyJWTError, ValueError):
        raise credentials_exception


def get_optional_current_user(token: str | None = Depends(optional_oauth2_scheme)) -> CurrentUser | None:
    return get_current_user(token) if token else None

def check_teacher_role(data: CurrentUser = Depends(get_current_user)):
    if data.role != "TEACHER":
        raise HTTPException(status_code=403, detail="Доступ запрещён. Требуются права преподавателя.")
    return data

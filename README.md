# algorithms-place
## создание venv
> py -m venv .venv 
> .venv\Scripts\activate

## установка зависимостей  
> pip install -r requirements.txt

## Настройка авторизации

Создайте `.env` в корне проекта и задайте `ALGORITHM=HS256` и `SECRET_KEY`. Случайный ключ можно сгенерировать командой `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

## Запуск сервера

> python -m backend.main

Страница входа доступна по адресу `http://127.0.0.1:8000/login`, дашборд студента по `/index`, панель преподавателя по `/teacher`.

Для разработки с автоперезапуском запустите `python -m uvicorn backend.main:app --reload --reload-dir backend` из корня проекта. Uvicorn будет следить за `backend` и пропускать изменения в `.venv`.

## запуск редиса и селери в докере
> docker compose up -d
> 
> celery -A backend.worker.celery_app worker --loglevel=info --pool=solo

Обе команды запускаются из корня проекта. Docker Compose поднимает Redis и контейнер для проверки решений. Celery запускается в отдельной консоли.

После обновления проекта перезапустите FastAPI и воркер Celery. Воркер загружает код проверки решений при запуске.

## Регистрация пользователей

Для пустой базы задайте отдельный случайный `TEACHER_BOOTSTRAP_TOKEN` в `.env`. В `/docs` вызовите `POST /auth/register/teacher` с данными нового преподавателя и передайте токен в заголовке `X-Teacher-Bootstrap-Token`. После создания первой учётной записи преподаватели могут пользоваться этой ручкой с обычным Bearer-токеном.

Создайте группу в панели преподавателя и передайте её код приглашения студентам. Студенты вводят код на странице `/reg`.

## Базовый user-flow
> clck.ru/3W3rwC





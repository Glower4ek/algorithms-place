import logging
import re
from csv import Error as CSVError

from celery import Celery
from docker.errors import DockerException
from sqlalchemy import select

from backend.database import Session
from backend.models import Submission, Test
from backend.problem_input import InputFormat, prepare_stdin
from backend.sandbox import run_test_in_docker


logger = logging.getLogger(__name__)

celery_app = Celery(
    "tasks",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0",
)


def output_matches(actual: str, expected: str) -> bool:
    actual = actual.replace("\r\n", "\n").rstrip("\n")
    expected = expected.replace("\r\n", "\n").rstrip("\n")
    # Whitespace written at the edges of the expected output is part of the answer.
    if expected != expected.strip():
        return actual == expected
    return actual.strip() == expected


@celery_app.task(ignore_result=True)
def process_submission_dummy(submission_id: int):
    with Session() as db:
        submission = db.get(Submission, submission_id)
        if submission is None or submission.status != "PENDING":
            return

        test_cases = db.scalars(select(Test).where(Test.problem_id == submission.problem_id).order_by(Test.id)).all()
        if not test_cases:
            submission.status = "ERROR"
            submission.output = "У задачи пока нет тестов."
            db.commit()
            return

        log = []
        verdict = "ACCEPTED"
        input_format = submission.problem.resolved_input_format if submission.problem else InputFormat.RAW
        for index, test in enumerate(test_cases, start=1):
            try:
                stdin = prepare_stdin(test.input_data, input_format)
                exit_code, output, time_output = run_test_in_docker(submission_id, stdin, submission.input_code)
            except CSVError:
                logger.warning("Invalid CSV in test %s for submission %s", test.id, submission_id)
                log.append("Проверьте формат входных данных теста.")
                verdict = "ERROR"
                break
            except (DockerException, OSError):
                logger.exception("Could not run test %s for submission %s", test.id, submission_id)
                log.append("Не удалось выполнить тестирование. Отправьте решение ещё раз.")
                verdict = "ERROR"
                break

            time_match = re.search(r"User time \(seconds\):\s*([\d.]+)", time_output)
            if time_match:
                elapsed_ms = round(float(time_match.group(1)) * 1000)
                submission.speed = max(submission.speed or 0, elapsed_ms)
            memory_match = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", time_output)
            if memory_match:
                memory_mb = round(int(memory_match.group(1)) / 1024, 2)
                submission.memory = max(submission.memory or 0, memory_mb)

            if exit_code == 124:
                verdict = "Time Limit Exception"
                result = "превышено время выполнения"
            elif exit_code != 0:
                verdict = "Runtime Error"
                result = "ошибка выполнения"
                if not test.is_hidden:
                    error_output = time_output.split("\n\tCommand being timed:", maxsplit=1)[0].strip()
                    output = "\n".join(part for part in (output, error_output) if part)
            elif not output_matches(output, test.output_data):
                verdict = "Wrong Answer"
                result = "неверный ответ"
            else:
                result = "пройден"

            label = "Скрытый тест" if test.is_hidden else "Тест"
            log.append(f"{label} {index}: {result}.")
            if not test.is_hidden and output:
                log.append(output.rstrip("\r\n"))
            if verdict != "ACCEPTED":
                break

        submission.status = verdict
        submission.output = "\n".join(log)
        db.commit()

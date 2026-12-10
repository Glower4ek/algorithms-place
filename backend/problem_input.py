import csv
from enum import StrEnum


class InputFormat(StrEnum):
    RAW = "RAW"
    CSV = "CSV"


def infer_legacy_input_format(starter_code: str | None) -> InputFormat:
    assignments, separator, remainder = (starter_code or "").replace("\r\n", "\n").partition("\n\n")
    if not separator or remainder.split("\n", 1)[0] != "# Напишите решение здесь":
        return InputFormat.RAW

    # The former generator used sequential input() assignments with this exact suffix.
    lines = assignments.split("\n")
    suffix = " = input()"
    if len(lines) >= 2 and all(line.endswith(suffix) and line.removesuffix(suffix).isidentifier() for line in lines):
        return InputFormat.CSV
    return InputFormat.RAW


def prepare_stdin(input_data: str, input_format: InputFormat) -> str:
    if input_format == InputFormat.RAW:
        return input_data

    record = input_data.removesuffix("\r\n") if input_data.endswith("\r\n") else input_data.removesuffix("\n")
    if "\n" in record or "\r" in record:
        # Previously stored multiline tests already have one value per input() call.
        return input_data

    fields = next(csv.reader([record], skipinitialspace=True, strict=True))
    return "\n".join(fields) + "\n" if fields else input_data

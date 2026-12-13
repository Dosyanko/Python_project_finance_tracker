from collections.abc import Mapping
from typing import Any

from fastapi import Request
from pydantic import BaseModel, ValidationError

FIELD_MESSAGES = {
    "missing": "Обязательное поле",
    "string_too_short": "Слишком короткое значение",
    "string_too_long": "Слишком длинное значение",
    "string_pattern_mismatch": "Недопустимое значение",
    "greater_than": "Должно быть больше 0",
    "decimal_parsing": "Введите число",
    "decimal_max_places": "Не больше двух знаков после запятой",
    "decimal_max_digits": "Слишком большое число",
    "int_parsing": "Выберите значение из списка",
    "date_from_datetime_parsing": "Введите дату",
    "date_parsing": "Введите дату",
}


def only_strings(mapping: Mapping[str, Any]) -> dict[str, str]:
    return {k: v for k, v in mapping.items() if isinstance(v, str)}


def validate_values[T: BaseModel](
    model: type[T], values: dict[str, str]
) -> tuple[T | None, dict[str, str]]:
    try:
        return model.model_validate(values), {}
    except ValidationError as exc:
        errors: dict[str, str] = {}
        for error in exc.errors():
            field = str(error["loc"][0]) if error["loc"] else "form"
            errors.setdefault(field, FIELD_MESSAGES.get(error["type"], error["msg"]))
        return None, errors


async def parse_form[T: BaseModel](
    request: Request, model: type[T]
) -> tuple[T | None, dict[str, str], dict[str, str]]:
    values = only_strings(await request.form())
    obj, errors = validate_values(model, values)
    return obj, errors, values

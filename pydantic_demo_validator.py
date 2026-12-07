from typing import Any, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)


class CustomerMessage(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError(
                "Сообщение должно содержать минимум три символа."
            )
        return cleaned


print("\n1. Проверка готового поля")

message = CustomerMessage(
    text="  Не работает экран  "
)

print(message)
print(repr(message.text))

try:
    CustomerMessage(text="  Я  ")
except ValidationError as error:
    print(error)


class Tags(BaseModel):
    values: list[str]

    @field_validator("values", mode="before")
    @classmethod
    def prepare_tags(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [
                item.strip()
                for item in value.split(",")
                if item.strip()
            ]
        return value


print("\n2. Подготовка поля")

tags = Tags(values="hardware, monitor")
print(tags)
print(tags.values)

class LegacyRecord(BaseModel):
    code: int

    @field_validator("code", mode="plain")
    @classmethod
    def parse_code(cls, value: Any) -> int:
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
        raise ValueError("Код должен быть целым числом.")


print("\n3. Полная проверка поля")

record = LegacyRecord(code="42")
print(record)
print(type(record.code))


class ShortMessage(BaseModel):
    text: str = Field(max_length=20)

    @field_validator("text", mode="wrap")
    @classmethod
    def validate_text(
        cls,
        value: Any,
        handler: ValidatorFunctionWrapHandler,
    ) -> str:
        try:
            return handler(value)
        except ValidationError as error:
            first_error = error.errors()[0]
            if first_error["type"] == "string_too_long":
                raise ValueError(
                    "Сообщение длиннее 20 символов."
                ) from error
            raise


print("\n4. Проверка вокруг поля")

try:
    ShortMessage(
        text="Это сообщение намного длиннее двадцати символов."
    )
except ValidationError as error:
    print(error)


class OrderState(BaseModel):
    order_id: str | None
    order_id_is_missing: bool

    @model_validator(mode="after")
    def check_order_id(self) -> Self:
        if self.order_id is None and not self.order_id_is_missing:
            raise ValueError(
                "Отсутствующий номер должен быть отмечен."
            )

        if self.order_id is not None and self.order_id_is_missing:
            raise ValueError(
                "Заполненный номер не может считаться отсутствующим."
            )

        return self


print("\n5. Проверка всей модели")

try:
    OrderState(
        order_id="8041",
        order_id_is_missing=True,
    )
except ValidationError as error:
    print(error)


class PublicPayload(BaseModel):
    text: str

    @model_validator(mode="before")
    @classmethod
    def reject_secret(cls, data: Any) -> Any:
        if isinstance(data, dict) and "api_key" in data:
            raise ValueError(
                "Поле api_key запрещено."
            )
        return data


print("\n6. Проверка до создания модели")

try:
    PublicPayload(
        text="Обычный текст",
        api_key="secret",
    )
except ValidationError as error:
    print(error)

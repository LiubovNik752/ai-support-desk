from pydantic import BaseModel, ConfigDict, Field, ValidationError


class SupportTicket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket_id: int
    title: str = Field(min_length=3, max_length=100)
    priority: int = Field(ge=1, le=5)
    comment: str | None = None


print("1. Правильные данные")

ticket = SupportTicket(
    ticket_id="42",
    title="Не включается монитор",
    priority=3,
)

print(ticket)
print(ticket.ticket_id)
print(type(ticket.ticket_id))
print(ticket.comment)

print(ticket.title)
print(ticket.priority)

print("\n2. Ошибочные данные")

try:
    SupportTicket(
        ticket_id="не число",
        title="Я",
        priority=10,
        unknown_field="лишнее значение",
    )
except ValidationError as error:
    for issue in error.errors(include_url=False):
        print(
            f"{issue['loc']}: "
            f"{issue['msg']} ({issue['type']})"
        )

class StrictTicket(BaseModel):
    ticket_id: int = Field(strict=True)


print("\n3. Строгий режим")

try:
    StrictTicket(ticket_id="42")
except ValidationError as error:
    print(error)

print("\n4. model_validate()")

ticket_from_dict = SupportTicket.model_validate(
    {
        "ticket_id": 43,
        "title": "Повреждена упаковка",
        "priority": 2,
    }
)

print(ticket_from_dict)


print("\n5. model_validate_json()")

ticket_from_json = SupportTicket.model_validate_json(
    """
    {
      "ticket_id": 44,
      "title": "Не работает кофемашина",
      "priority": 4,
      "comment": "Устройство не включается"
    }
    """
)

print(ticket_from_json)

print("\n6. Сериализация")

print(ticket.model_dump())
print(ticket.model_dump_json(indent=2))

print("\n7. JSON Schema")

schema = SupportTicket.model_json_schema()
print(schema)

class ProductInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    serial_number: str | None


class ProductRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    product: ProductInfo


print("\n8. Вложенная модель")

request = ProductRequest.model_validate(
    {
        "order_id": "8041",
        "product": {
            "name": "кофемашина",
            "serial_number": None,
        },
    }
)

print(request)
print(request.product.name)
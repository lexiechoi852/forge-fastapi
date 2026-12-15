from typing import Any, cast

from sqlalchemy.orm import QueryableAttribute


def relationship_attr(attribute: object) -> QueryableAttribute[Any]:
    # SQLModel types a relationship as its loaded value (list[...] or a model),
    # but on the class it is the SQLAlchemy attribute that loader options need.
    return cast(QueryableAttribute[Any], attribute)

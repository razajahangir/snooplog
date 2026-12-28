"""Shared Pydantic base: camelCase on the wire, snake_case in Python, matching src/types.ts."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.safe_input import check_safe_text

SafeText = Annotated[str, AfterValidator(check_safe_text)]


class Api(BaseModel):
    """Base for wire models: camelCase names, but Python code can use snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

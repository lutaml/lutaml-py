"""Pydantic interoperability: build a Pydantic model from LML metadata.

Pydantic is optional. When it is installed, this example creates a Pydantic
model class from the compiled LML attributes, validates a JSON document with
it, and converts the validated mapping back into the generated LML class.

Run with::

    python3 examples/pydantic_interop.py
"""
from typing import Any, Dict, List, Optional

import lutaml

LML = """lml "1.0"

class Person {
  attribute name, String { cardinality 1 }
  attribute age, Integer
  attribute tags, String { cardinality 0..n }
}
"""

BUILTIN_TYPES = {
    "string": str,
    "integer": int,
    "positive_integer": int,
    "non_negative_integer": int,
    "float": float,
    "decimal": float,
    "rational": float,
    "boolean": bool,
}


def pydantic_type(attribute: lutaml.LmlAttributeMetadata) -> Any:
    if attribute.base_kind == "builtin":
        base = BUILTIN_TYPES.get(attribute.base_name, str)
    else:
        base = Dict[str, Any]
    if attribute.collection:
        return List[base]
    if attribute.required:
        return base
    return Optional[base]


def main() -> None:
    try:
        from pydantic import create_model
    except ImportError:
        print("pydantic is not installed; install it to run this interop example")
        return

    model = lutaml.compile(LML)
    Person = model.Person
    fields = {
        name: (pydantic_type(attribute), None)
        for name, attribute in Person.attributes.items()
    }
    PydanticPerson = create_model("PydanticPerson", **fields)

    document = '{"name":"Ada","age":36,"tags":["math","computing"]}'
    validated = PydanticPerson.model_validate_json(document)
    lml_person = Person.from_json(document)
    assert lml_person.to_dict() == validated.model_dump()
    rebuilt = Person.from_map(validated.model_dump())
    assert rebuilt == lml_person
    print("Pydantic model:", validated)
    print("LML JSON:", rebuilt.to_json())
    print("Pydantic JSON Schema keys:", sorted(PydanticPerson.model_json_schema()["properties"]))


if __name__ == "__main__":
    main()

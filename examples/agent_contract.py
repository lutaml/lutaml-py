"""Generate JSON Schema contracts and show explicit refusal boundaries.

Run with::

    python3 examples/agent_contract.py
"""
import json

import lutaml

LML = """lml "1.0"

class Person {
  attribute name, String { cardinality 1 }
  attribute age, Integer
  attribute email, String { pattern /[^@]+@[^@]+/ }
}
"""


def main() -> None:
    schema = json.loads(lutaml.json_schema(LML, root="Person", pretty=True))
    print("JSON Schema dialect:", schema["$schema"])
    print(json.dumps(schema, indent=2))

    print("Schema digest:", lutaml.schema_digest(json.dumps(schema)))

    for name, helper in (
        ("MCP tool schema", lutaml.mcp_tool_schema),
        ("ODCS contract", lutaml.odcs_contract),
        ("OpenAPI 3.1 contract", lutaml.openapi_contract),
        ("AsyncAPI contract", lutaml.asyncapi_contract),
        ("Contract identity", lutaml.contract_identity),
        ("Detached signature", lutaml.sign_bundle),
        ("Validation receipt", lutaml.validation_receipt),
    ):
        try:
            helper(LML)
        except lutaml.UnsupportedFeatureError as error:
            print(f"{name} refused by name: {error.clause}")

    # Capability queries report refused model features by clause.
    try:
        lutaml.check_feature("model.evolution")
    except lutaml.UnsupportedFeatureError as error:
        print("model.evolution refused:", error.clause, "-", error.detail)


if __name__ == "__main__":
    main()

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

    identity = lutaml.json_schema_identity(LML, root="Person")
    print("Schema identity:", {k: v for k, v in identity.items() if k != "schema"})

    for name, helper in (
        ("MCP tool schema", lutaml.mcp_tool_schema),
        ("ODCS contract", lutaml.odcs_contract),
        ("Validation receipt", lutaml.verify_receipt),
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

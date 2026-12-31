"""XML/JSON/YAML/TOML workflow with an LML model declaration.

Run with::

    python3 examples/xml_json_yaml_workflow.py
"""
import json

import lutaml

LML = """lml "1.0"

models Catalog version "1.0.0" {
  namespace CatalogNs {
    uri "https://example.org/catalog"
    prefix "cat"
  }

  class Item {
    attribute sku, String { cardinality 1 }
    attribute price, Float
    attribute tags, String { cardinality 0..n }
  }

  class Catalog {
    attribute items, Item { cardinality 0..n }
  }
}

mapping xml Item {
  element "item"
  namespace CatalogNs
  map_attribute "sku" sku
  map_element "price" price
  map_element "tag" tags
}

mapping xml Catalog {
  element "catalog"
  namespace CatalogNs
  map_element "item" items
}

mapping key_value Item {
  map "sku" sku
  map "price" price
  map "tags" tags
}
"""


def main() -> None:
    model = lutaml.compile(LML)
    Catalog = model.Catalog
    Item = model.Item

    catalog = Catalog(
        items=[
            Item(sku="A-1", price=12.5, tags=["sale", "new"]),
            Item(sku="B-2", price=3.25, tags=["clearance"]),
        ]
    )

    json_text = catalog.to_json()
    print("JSON:", json_text)
    assert Catalog.from_json(json_text) == catalog

    yaml_text = catalog.to_yaml()
    print("YAML:\n" + yaml_text)
    assert Catalog.from_yaml(yaml_text) == catalog

    toml_text = catalog.to_toml()
    print("TOML:\n" + toml_text)

    xml_text = catalog.to_xml()
    print("XML:", xml_text)
    assert Catalog.from_xml(xml_text) == catalog

    schema = json.loads(lutaml.json_schema(model, root="Catalog", pretty=True))
    print("JSON Schema $ref:", schema["$ref"], "definitions:", sorted(schema["$defs"]))

    identity = lutaml.json_schema_identity(model, root="Catalog")
    print("Schema digest:", identity["schema_sha256"])


if __name__ == "__main__":
    main()

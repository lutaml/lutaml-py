import hashlib
import json
from pathlib import Path

import pytest
import yaml

import lutaml
import lutaml_rs

CONCEPT = """class Concept {
  related: RelatedConcept [0..*]
  name: String
}

class RelatedConcept {
  id: String
}
"""

STATUS = """class Concept {
  name: String
  status: Status
  tags: String [0..*]
}

enum Status {
  draft
  final
}
"""

INSTANCES = """lml "1.0"

class Studio {
  attribute location, String
  attribute potter, String
}

instances {
  Studio "paris" {
    location = "Paris"
    potter = "Marie"
  }
}
"""

LIVE_SOURCE = (
    'lml "1.0"\n\ninstances {\n  Studio "paris" {\n'
    '    location = "Paris"\n\n    potter = "Marie"\n  }\n}\n'
)


def test_json_schema_root_inference_and_yaml_equivalence():
    model = lutaml.compile(CONCEPT)
    schema = json.loads(lutaml.json_schema(model))
    assert schema["$schema"] == lutaml.JSON_SCHEMA_DIALECT
    assert schema["$ref"] == "#/$defs/Concept"
    assert list(schema["$defs"]) == ["Concept", "RelatedConcept"]
    assert schema["$defs"]["Concept"]["properties"]["related"]["items"] == {
        "$ref": "#/$defs/RelatedConcept"
    }
    assert schema["$defs"]["Concept"]["properties"]["name"] == {
        "type": ["string", "null"],
        "default": None,
    }
    assert "required" not in schema["$defs"]["Concept"]

    assert model.schema_value() == schema
    assert lutaml.schema_value(model) == schema
    assert json.loads(model.to_json_schema()) == schema

    yaml_text = lutaml.yaml_schema(model)
    assert yaml_text.startswith("%YAML 1.1")
    assert yaml.safe_load(yaml_text) == schema


def test_schema_options_match_ruby_rules():
    model = lutaml.compile(STATUS)
    schema = json.loads(
        lutaml.json_schema(
            model,
            root="Concept",
            id="urn:concept",
            title="Ignored title",
            description="Concept schema",
        )
    )
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["$id"] == "urn:concept"
    assert schema["description"] == "Concept schema"
    assert "title" not in schema
    assert schema["$defs"]["Status"]["properties"]["value"] == {
        "type": ["string", "null"],
        "default": "draft",
        "enum": ["draft", "final"],
    }
    assert schema["$defs"]["Concept"]["properties"]["tags"] == {
        "type": "array",
        "items": {"type": "string"},
    }

    pretty = lutaml.json_schema(model, root="Concept", pretty=True)
    assert json.loads(pretty) == json.loads(
        lutaml.json_schema(model, root="Concept")
    )
    assert "\n  " in pretty

    yaml_schema = yaml.safe_load(
        lutaml.yaml_schema(model, root="Concept", id="urn:concept")
    )
    assert yaml_schema["$id"] == "urn:concept"


def test_schema_root_errors_match_ruby_messages():
    multiple = lutaml.compile(CONCEPT + "\nclass Other {\n  id: String\n}\n")
    with pytest.raises(lutaml.LutamlError) as missing_root:
        multiple.to_json_schema()
    assert "Specify a schema root; candidates: Concept, Other" in str(
        missing_root.value
    )
    assert missing_root.value.kind == "invalid"
    assert missing_root.value.code is None

    with pytest.raises(lutaml.LutamlError) as unknown_root:
        multiple.to_json_schema(root="Missing")
    assert (
        'Unknown schema root "Missing"; candidates: Concept, RelatedConcept, Other'
        in str(unknown_root.value)
    )

    empty = lutaml.compile('lml "1.0"')
    with pytest.raises(lutaml.LutamlError) as no_classes:
        empty.to_json_schema()
    assert (
        "Specify a schema root; no top-level classes (loaded classes: (none))"
        in str(no_classes.value)
    )


def test_schema_identity_binds_schema_and_model_digests():
    identity = lutaml.json_schema_identity(lutaml.compile(CONCEPT))
    assert identity["profile"] == "json-schema-2020-12"
    assert identity["dialect"] == lutaml.JSON_SCHEMA_DIALECT
    assert identity["generator_version"] == lutaml.__version__
    assert identity["schema_sha256"] == lutaml.schema_digest(identity["schema"])
    assert identity["schema_sha256"] == lutaml.jcs_canonical_sha256(
        identity["schema"]
    )
    assert identity["model_sha256"] == lutaml.lml_canonical_sha256(
        lutaml.compile(CONCEPT).to_lml()
    )


def test_document_transfers_and_canonical_formatter_round_trip():
    model = lutaml.compile(INSTANCES)
    canonical = model.to_lml()
    assert lutaml.lml_canonical(canonical) == canonical
    assert model.to_format("lml") == canonical

    json_text = model.to_json()
    parsed = json.loads(json_text)
    assert parsed["lml_version"] == "1.0"
    assert parsed["instances"]["instances"][0]["name"] == "paris"
    assert lutaml.lml_from_json(json_text) == canonical
    assert lutaml.lml_from_json(model.to_format("json")) == canonical

    yaml_text = model.to_yaml()
    assert yaml.safe_load(yaml_text) == parsed
    assert lutaml.lml_from_yaml(yaml_text) == canonical

    xml_text = model.to_xml()
    assert xml_text.startswith("<document")
    assert 'lml_version="1.0"' in xml_text
    assert lutaml.lml_from_xml(xml_text) == canonical

    # Module-level helpers parse raw LML text directly.
    assert lutaml.lml_to_json(INSTANCES) == json_text
    assert lutaml.lml_to_yaml(INSTANCES) == yaml_text
    assert lutaml.lml_to_xml(INSTANCES) == xml_text
    assert lutaml.lml_canonical(INSTANCES) == canonical
    digest = lutaml.lml_canonical_sha256(INSTANCES)
    assert len(digest) == 64
    assert digest == lutaml.lml_canonical_sha256(canonical)


def test_hydrate_and_instances():
    model = lutaml.compile(INSTANCES)
    assert model.instance_names() == ["paris"]
    hydrated = model.instances()
    assert len(hydrated) == 1
    instance = hydrated[0]
    assert instance["name"] == "paris"
    assert instance["type"] == "Studio"
    assert instance["attributes"]["location"]["value"] == "Paris"
    assert instance["attributes"]["potter"]["value"] == "Marie"
    assert model.hydrate("paris") == instance
    assert model.hydrate("missing") is None


def test_include_manifest_and_verification(tmp_path):
    base = tmp_path / "base.lml"
    base.write_text("class Base {\n  attribute id, String\n}\n", encoding="utf-8")
    root = tmp_path / "root.lml"
    root.write_text(
        'include "base.lml"\n\nclass Root {\n  attribute base_ref, Base\n}\n',
        encoding="utf-8",
    )

    model = lutaml.load(root)
    manifest = model.include_manifest()
    assert [Path(entry["path"]).name for entry in manifest] == [
        "root.lml",
        "base.lml",
    ]
    for entry in manifest:
        assert entry["sha256"].startswith("sha256:")
    assert manifest[0]["sha256"] == (
        "sha256:" + hashlib.sha256(root.read_bytes()).hexdigest()
    )
    assert model.source_path == str(root)
    model.verify_include_manifest()

    base.write_text("class Tampered {\n  attribute id, String\n}\n", encoding="utf-8")
    with pytest.raises(lutaml.LmlValidationError) as error:
        model.verify_include_manifest()
    assert "include manifest checksum mismatch" in str(error.value)


def test_include_manifest_is_empty_for_inline_source():
    model = lutaml.compile(CONCEPT)
    assert model.include_manifest() == []
    assert model.source_path is None
    model.verify_include_manifest()


def test_security_bounds_and_structured_security_error():
    bounds = lutaml.lml_bounds()
    assert set(bounds) == {
        "max_input_bytes",
        "max_tree_depth",
        "max_collection_length",
        "max_recursion_depth",
        "max_nodes",
    }
    assert all(isinstance(value, int) and value > 0 for value in bounds.values())

    with pytest.raises(lutaml.LmlParseError) as exceeded:
        lutaml.compile(INSTANCES, bounds={"max_input_bytes": 10})
    assert isinstance(exceeded.value, lutaml.LutamlError)
    assert exceeded.value.kind == "security"
    assert exceeded.value.code == "security/LML-S01"

    model = lutaml.compile(CONCEPT)
    model.validate_bounds(bounds)
    with pytest.raises(lutaml.LmlParseError) as nodes:
        model.validate_bounds({"max_nodes": 1})
    assert nodes.value.kind == "security"
    assert nodes.value.code == "security/LML-S05"

    with pytest.raises(ValueError, match="unknown security bound"):
        lutaml.compile(CONCEPT, bounds={"no_such_bound": 1})
    with pytest.raises(ValueError, match="non-negative integer"):
        lutaml.compile(CONCEPT, bounds={"max_input_bytes": "ten"})


def test_grammar_bounds_declaration():
    source = (
        'lml "1.0"\n\n'
        'grammar Fast {\n  source "fast.parg"\n  max_nodes 64\n}\n\n'
        "class Concept {\n  name: String\n}\n"
    )
    model = lutaml.compile(source)
    bounds = model.grammar_bounds("Fast")
    assert bounds["max_nodes"] == 64
    assert bounds["max_input_bytes"] == lutaml.lml_bounds()["max_input_bytes"]
    assert model.grammar_bounds("Missing") is None
    assert model.grammars[0].name == "Fast"
    assert model.grammars[0].source == "fast.parg"
    assert model.grammars[0].bounds["max_nodes"] == 64
    assert model.metadata["security_bounds"] == lutaml.lml_bounds()


def test_codec_bounds_override_refuses_oversized_input():
    model = lutaml.compile(CONCEPT)
    codec = model.codec("Concept")
    assert codec.bounds == lutaml.lml_bounds()
    bounded = codec.with_bounds({"max_input_bytes": 5})
    assert bounded.bounds["max_input_bytes"] == 5
    assert codec.bounds["max_input_bytes"] == lutaml.lml_bounds()["max_input_bytes"]
    with pytest.raises(lutaml.LmlParseError) as error:
        bounded.from_json('{"name":"x"}')
    assert error.value.kind == "security"
    assert error.value.code == "security/LML-S01"


def test_parse_error_carries_code_and_span():
    bad = 'lml "1.0"\n@bogus\n'
    with pytest.raises(lutaml.LmlParseError) as error:
        lutaml.compile(bad)
    assert isinstance(error.value, lutaml.LutamlError)
    assert isinstance(error.value, ValueError)
    assert error.value.kind == "parse"
    assert error.value.code == "parse/LML-001"
    assert "[parse/LML-001]" in str(error.value)
    assert error.value.line == 2
    assert error.value.column == 1
    span = error.value.span
    assert span is not None
    assert bad[span["start_offset"]:span["end_offset"]] == "@"
    assert span["start_line"] == 2
    assert span["start_column"] == 1


def test_unterminated_comment_error_carries_code():
    comment = "class A {\n  /* open"
    with pytest.raises(lutaml.LmlParseError) as error:
        lutaml.compile(comment)
    assert error.value.code == "parse/LML-002"
    assert error.value.span["start_offset"] == comment.find("/*")
    assert error.value.line == 2
    assert error.value.column == 3


def byte_slice(source: str, span: dict) -> str:
    return source.encode("utf-8")[
        span["start_offset"]:span["end_offset"]
    ].decode("utf-8")


def test_live_model_spans_and_incremental_edit():
    live = lutaml.LiveModel.from_lml(LIVE_SOURCE)
    assert live.source() == LIVE_SOURCE
    assert live.put() == live.source()

    instances = live.instances()
    assert len(instances) == 1
    info = instances[0]
    assert info["path"] == "instances[0]"
    node = info["node"]
    assert live.node_for_path("instances[0]") == node
    assert live.root != node
    assert live.root in live.node_ids()
    assert node in live.node_ids()

    node_span = live.node_span(node)
    assert byte_slice(LIVE_SOURCE, node_span).startswith('Studio "paris"')
    value_span = live.value_span(node, "location")
    assert byte_slice(LIVE_SOURCE, value_span) == '"Paris"'
    statement_span = live.statement_span(node, "location")
    assert byte_slice(LIVE_SOURCE, statement_span) == 'location = "Paris"'
    name_span = live.attribute_name_span(node, "location")
    assert byte_slice(LIVE_SOURCE, name_span) == "location"

    live.set_attribute(node, "location", "Saint-Étienne")
    expected = (
        'lml "1.0"\n\ninstances {\n  Studio "paris" {\n'
        '    location = "Saint-Étienne"\n\n    potter = "Marie"\n  }\n}\n'
    )
    assert live.source() == expected
    assert live.source() == live.put()
    updated_span = live.value_span(node, "location")
    assert byte_slice(expected, updated_span) == '"Saint-Étienne"'
    slot = live.get_attribute(node, "location")
    assert slot["value"]["value"]["value"] == "Saint-Étienne"

    result = live.apply(
        {
            "op": "set",
            "address": {
                "kind": "attribute",
                "node": node,
                "selector": {"by": "id", "attribute_id": "potter"},
            },
            "value": {"kind": "value", "value": "Claire"},
        }
    )
    assert result["kind"] == "ok"
    assert 'potter = "Claire"' in live.source()

    live.set_attribute(live.node_for_path("instances[0]"), "potter", "Ada")
    assert 'potter = "Ada"' in live.source()
    snapshot = live.graph_snapshot()
    assert snapshot["schema"]["models"]
    assert live.instance_info(node)["path"] == "instances[0]"
    # Live paths are graph-lens paths relative to the document root; document
    # node names such as `instances` are not attributes of the root model.
    with pytest.raises(lutaml.GraphError) as error:
        live.set_path("instances[0].potter", "Ada")
    assert error.value.code == "unknown_attribute"


def test_live_model_validation_diagnostics_have_spans():
    source = (
        'lml "1.0"\n\nclass Item {\n  attribute stock, Integer\n'
        '  attribute kind, String { values { "a", "b" } }\n}\n\n'
        'instances {\n  Item "x" {\n    stock = 3\n    kind = "c"\n  }\n}\n'
    )
    live = lutaml.LiveModel.from_lml(source)
    diagnostics = live.validate()
    assert diagnostics
    offending = [
        diagnostic
        for diagnostic in diagnostics
        if diagnostic["code"].startswith("validation/")
    ]
    assert offending
    assert any(
        diagnostic.get("path") or diagnostic.get("span") is not None
        for diagnostic in offending
    )
    for diagnostic in diagnostics:
        assert diagnostic["severity"] in ("error", "warning")
        assert diagnostic["message"]


def test_live_model_refuses_unsupported_shapes_by_name():
    live = lutaml.LiveModel.from_lml(LIVE_SOURCE)
    before_source = live.source()
    before_snapshot = live.graph_snapshot_json()
    with pytest.raises(lutaml.LiveModelError) as create_error:
        live.apply({"op": "create", "model_id": "Studio@default"})
    assert create_error.value.code == "live/unsupported_shape"
    assert create_error.value.unsupported_shape is True
    assert create_error.value.severity == "error"
    assert live.source() == before_source
    assert live.graph_snapshot_json() == before_snapshot

    node = live.instances()[0]["node"]
    with pytest.raises(lutaml.LiveModelError) as node_error:
        live.apply(
            {
                "op": "remove",
                "address": {"kind": "node", "node": node},
            }
        )
    assert node_error.value.code == "live/unsupported_shape"
    assert node_error.value.unsupported_shape is True
    assert live.source() == before_source

    with pytest.raises(lutaml.LiveModelError) as link_error:
        live.apply(
            {"op": "link", "from": node, "to": node}
        )
    assert link_error.value.code == "live/unsupported_shape"


def test_live_model_parse_error_carries_diagnostic():
    with pytest.raises(lutaml.LiveModelError) as error:
        lutaml.LiveModel.from_lml('lml "1.0"\n@bogus\n')
    assert error.value.code == "parse/LML-001"
    assert error.value.span is not None
    assert error.value.span["start_offset"] == 'lml "1.0"\n@bogus\n'.find("@")
    assert error.value.unsupported_shape is False


def test_lml_surface_is_reexported_by_lutaml_rs():
    for name in (
        "json_schema",
        "yaml_schema",
        "schema_value",
        "LiveModel",
        "LiveModelError",
        "lml_canonical",
        "lml_canonical_sha256",
        "lml_to_json",
        "lml_from_json",
        "lml_bounds",
        "capability_matrix",
        "ExactDecimal",
        "verify_bundle",
        "PortableDeclaration",
    ):
        assert hasattr(lutaml, name), name
        assert hasattr(lutaml_rs, name), name
        assert name in lutaml.__all__

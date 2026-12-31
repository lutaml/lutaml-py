import json
from pathlib import Path

import pytest
import yaml

import lutaml
import lutaml_rs

FIXTURES = Path(__file__).resolve().parent / "fixtures"
HOOKS_BUNDLE_PATH = FIXTURES / "portable" / "serialization_hooks_bundle.json"
HOOKS_TEXT = HOOKS_BUNDLE_PATH.read_text(encoding="utf-8")
HOOKS_BUNDLE = json.loads(HOOKS_TEXT)
MEASURE_ID = "LmlSerializationHookFixtures::Measure@default"
PLAIN_ID = "LmlSerializationHookFixtures::Plain@default"

PLAIN_TEXT = json.dumps(HOOKS_BUNDLE["models"][PLAIN_ID])


def test_portable_declaration_loads_bundle_identity():
    declaration = lutaml.PortableDeclaration.load(HOOKS_TEXT)
    assert declaration.roots == [MEASURE_ID, PLAIN_ID]
    assert set(declaration.model_ids) == {MEASURE_ID, PLAIN_ID}
    assert declaration.checksum.startswith("sha256:")
    assert declaration.canonical_json == lutaml.write_portable(HOOKS_TEXT)
    assert declaration.source() == HOOKS_BUNDLE
    assert json.loads(declaration.bundle_json())["roots"] == declaration.roots
    assert repr(declaration).startswith("PortableDeclaration(")

    from_json = lutaml.PortableDeclaration.load_json(HOOKS_TEXT)
    assert from_json.checksum == declaration.checksum
    from_yaml = lutaml.PortableDeclaration.load(
        yaml.safe_dump(HOOKS_BUNDLE, sort_keys=False), format="yaml"
    )
    assert from_yaml.checksum == declaration.checksum
    assert from_yaml.canonical_json == declaration.canonical_json


def test_portable_declaration_wraps_single_v2_model_document():
    declaration = lutaml.PortableDeclaration.load_json(PLAIN_TEXT)
    assert declaration.roots == [PLAIN_ID]
    assert declaration.model_ids == [PLAIN_ID]
    assert declaration.checksum.startswith("sha256:")
    assert declaration.source()["models"][PLAIN_ID]["model"] == (
        "LmlSerializationHookFixtures::Plain"
    )


def test_verify_materialization_re_derives_the_bundle():
    declaration = lutaml.PortableDeclaration.load_json(HOOKS_TEXT)
    verified = declaration.verify_materialization()
    assert verified["checksum"] == declaration.checksum
    assert lutaml.bundle_checksum(verified["canonical_json"]) == declaration.checksum
    assert json.loads(verified["canonical_json"])["roots"] == declaration.roots


def test_plan_graph_for_json_yaml_toml_and_hash():
    declaration = lutaml.PortableDeclaration.load_json(HOOKS_TEXT)
    for format_name in ("json", "yaml", "toml", "hash"):
        graph = declaration.plan_graph(format_name)
        assert graph["plan_version"] >= 1
        assert MEASURE_ID in graph["plans"]
        assert PLAIN_ID in graph["plans"]
        assert json.loads(declaration.plan_graph_json(format_name)) == graph

    with pytest.raises(lutaml.UnsupportedFeatureError) as refusal:
        declaration.plan_graph("rdf")
    assert refusal.value.clause == "format.rdf"


def test_serialization_hook_slots_and_refusal():
    declaration = lutaml.PortableDeclaration.load_json(HOOKS_TEXT)
    hooks = declaration.serialization_hooks(MEASURE_ID)
    assert hooks == [
        {"name": "category_from_kv", "direction": "read"},
        {"name": "category_to_kv", "direction": "write"},
        {"name": "note_from_kv", "direction": "read"},
        {"name": "note_to_kv", "direction": "write"},
    ]
    assert declaration.serialization_hooks(PLAIN_ID) == []

    all_hooks = declaration.all_hooks()
    assert {
        (entry["model_id"], entry["name"], entry["direction"])
        for entry in all_hooks
    } == {
        (MEASURE_ID, "category_from_kv", "read"),
        (MEASURE_ID, "category_to_kv", "write"),
        (MEASURE_ID, "note_from_kv", "read"),
        (MEASURE_ID, "note_to_kv", "write"),
    }

    with pytest.raises(lutaml.LutamlError) as unimplemented:
        declaration.custom_serialization(MEASURE_ID, "category_to_kv")
    assert unimplemented.value.reason == "CustomSerialization"
    assert "category_to_kv" in str(unimplemented.value)
    assert "implement_serialization" in str(unimplemented.value)

    with pytest.raises(lutaml.LutamlError) as unknown:
        declaration.custom_serialization(MEASURE_ID, "no_such_hook")
    assert unknown.value.reason == "CustomSerialization"
    assert "not a serialization hook" in str(unknown.value)

    with pytest.raises(lutaml.LutamlError, match="unknown model"):
        declaration.serialization_hooks("Missing@default")


def test_load_with_bindings_table_validation():
    declaration = lutaml.PortableDeclaration.load_with_bindings(
        HOOKS_TEXT, default_bindings={}, polymorphic_bindings={}
    )
    assert declaration.checksum == lutaml.PortableDeclaration.load_json(
        HOOKS_TEXT
    ).checksum

    with pytest.raises(lutaml.LutamlError) as bad_binding:
        lutaml.PortableDeclaration.load_with_bindings(
            HOOKS_TEXT, default_bindings={"Bad": {"x": 1}}
        )
    assert bad_binding.value.reason == "InvalidDocument"
    assert "Name@register" in str(bad_binding.value)
    assert bad_binding.value.location == "/bindings"


def test_portable_declaration_reexported():
    assert lutaml_rs.PortableDeclaration is lutaml.PortableDeclaration
    assert "PortableDeclaration" in lutaml.__all__

import hashlib
import json
from pathlib import Path

import pytest
import yaml

import lutaml
import lutaml_rs

FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "ruby_portable_interop.json"
)
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
BUNDLE = FIXTURE["bundle"]
BUNDLE_TEXT = json.dumps(BUNDLE)

CONCEPT = """class Concept {
  related: RelatedConcept [0..*]
  name: String
}

class RelatedConcept {
  id: String
}
"""


def test_agent_contract_boundaries_are_explicit():
    boundaries = lutaml.agent_contract_boundaries()
    assert boundaries == {
        "mcp-tool-schema": lutaml.MCP_TOOL_SCHEMA_CLAUSE,
        "odcs-v3.2": lutaml.ODCS_CONTRACT_CLAUSE,
        "openapi-3.1": lutaml.OPENAPI_CONTRACT_CLAUSE,
        "asyncapi": lutaml.ASYNCAPI_CONTRACT_CLAUSE,
        "contract-identity": lutaml.CONTRACT_IDENTITY_CLAUSE,
        "detached-signature": lutaml.DETACHED_SIGNATURE_CLAUSE,
        "validation-receipt": lutaml.VALIDATION_RECEIPT_CLAUSE,
    }
    assert boundaries["mcp-tool-schema"] == "agent/mcp_tool_schema_unsupported"
    assert boundaries["odcs-v3.2"] == "agent/odcs_contract_unsupported"
    assert boundaries["openapi-3.1"] == "agent/openapi_unsupported"
    assert boundaries["asyncapi"] == "agent/asyncapi_unsupported"
    assert boundaries["contract-identity"] == "agent/contract_identity_unsupported"
    assert boundaries["detached-signature"] == "agent/detached_signature_unsupported"
    assert boundaries["validation-receipt"] == "agent/validation_receipt_unsupported"

    capabilities = lutaml.agent_contract_capabilities()
    by_id = {entry["id"]: entry for entry in capabilities}
    assert by_id["json-schema-2020-12"]["status"] == "supported"
    assert by_id["json-schema-2020-12"]["clause"] is None
    assert by_id["yaml-schema"]["status"] == "supported"
    for refused_id in (
        "mcp-tool-schema",
        "odcs-v3.2",
        "openapi-3.1",
        "asyncapi",
        "contract-identity",
        "detached-signature",
        "validation-receipt",
    ):
        assert by_id[refused_id]["status"] == "refused"
        assert by_id[refused_id]["clause"] == boundaries[refused_id]
        assert by_id[refused_id]["detail"]


def test_contract_helpers_refuse_by_name():
    with pytest.raises(lutaml.UnsupportedFeatureError) as mcp:
        lutaml.mcp_tool_schema(CONCEPT)
    assert mcp.value.feature == "mcp-tool-schema"
    assert mcp.value.clause == lutaml.MCP_TOOL_SCHEMA_CLAUSE
    assert "refused clause agent/mcp_tool_schema_unsupported" in str(mcp.value)

    with pytest.raises(lutaml.UnsupportedFeatureError) as odcs:
        lutaml.odcs_contract(CONCEPT)
    assert odcs.value.feature == "odcs-v3.2"
    assert odcs.value.clause == lutaml.ODCS_CONTRACT_CLAUSE

    with pytest.raises(lutaml.UnsupportedFeatureError) as openapi:
        lutaml.openapi_contract(CONCEPT)
    assert openapi.value.feature == "openapi-3.1"
    assert openapi.value.clause == lutaml.OPENAPI_CONTRACT_CLAUSE

    with pytest.raises(lutaml.UnsupportedFeatureError) as asyncapi:
        lutaml.asyncapi_contract(CONCEPT)
    assert asyncapi.value.feature == "asyncapi"
    assert asyncapi.value.clause == lutaml.ASYNCAPI_CONTRACT_CLAUSE

    for helper in (lutaml.contract_identity, lutaml.verify_contract_identity):
        with pytest.raises(lutaml.UnsupportedFeatureError) as identity:
            helper(CONCEPT)
        assert identity.value.feature == "contract-identity"
        assert identity.value.clause == lutaml.CONTRACT_IDENTITY_CLAUSE

    for helper in (lutaml.sign_bundle, lutaml.verify_signature):
        with pytest.raises(lutaml.UnsupportedFeatureError) as signature:
            helper(b"bundle")
        assert signature.value.feature == "detached-signature"
        assert signature.value.clause == lutaml.DETACHED_SIGNATURE_CLAUSE

    for helper in (lutaml.validation_receipt, lutaml.verify_receipt):
        with pytest.raises(lutaml.UnsupportedFeatureError) as receipt:
            helper({"model": "x"})
        assert receipt.value.feature == "validation-receipt"
        assert receipt.value.clause == lutaml.VALIDATION_RECEIPT_CLAUSE


def test_json_schema_export_helpers_accept_source_text_and_models():
    from_text = lutaml.json_schema(CONCEPT)
    model = lutaml.compile(CONCEPT)
    assert from_text == lutaml.json_schema(model)
    schema = json.loads(from_text)
    assert schema["$schema"] == lutaml.JSON_SCHEMA_DIALECT
    assert schema["$ref"] == "#/$defs/Concept"
    assert lutaml.schema_value(CONCEPT) == schema

    yaml_text = lutaml.yaml_schema(CONCEPT)
    assert yaml_text.startswith("%YAML 1.1")
    assert yaml.safe_load(yaml_text) == schema

    with pytest.raises(TypeError):
        lutaml.json_schema(42)


def test_schema_digest_is_a_content_digest_not_an_identity():
    schema = lutaml.json_schema(CONCEPT)
    digest = lutaml.schema_digest(schema)
    assert digest == hashlib.sha256(
        lutaml.jcs_canonical_json(schema).encode("utf-8")
    ).hexdigest()
    assert digest == lutaml.jcs_canonical_sha256(schema)
    assert not hasattr(lutaml, "json_schema_identity")

    reasons = lutaml.agent_contract_refusal_reasons()
    assert reasons == list(lutaml.AGENT_CONTRACT_REFUSAL_REASONS)
    assert reasons == [
        "union_type",
        "external_ref",
        "map_type",
        "untyped_object",
        "nested_array",
        "composition",
        "unsupported_dialect",
        "mixed_enum",
        "nested_choice_schema",
        "recursive_schema",
        "lambda_default",
    ]


def test_jcs_and_ruby_canonical_json_helpers():
    text = '{"b": 1, "a": [2, 1], "c": "é"}'
    jcs = lutaml.jcs_canonical_json(text)
    assert jcs == '{"a":[2,1],"b":1,"c":"é"}'
    assert lutaml.jcs_canonical_sha256(text) == hashlib.sha256(
        jcs.encode("utf-8")
    ).hexdigest()
    assert lutaml.jcs_canonical_json({"b": 1, "a": [2, 1], "c": "é"}) == jcs

    ruby = lutaml.ruby_canonical_json({"b": 1, "a": "é", "nested": {"z": 0, "y": 1}})
    assert ruby == '{"a":"é","b":1,"nested":{"y":1,"z":0}}'
    assert lutaml.ruby_canonical_json(ruby) == ruby

    with pytest.raises(lutaml.LutamlError):
        lutaml.jcs_canonical_json("{")
    with pytest.raises(lutaml.LutamlError):
        lutaml.jcs_canonical_sha256("not json")


def test_bundle_checksum_matches_portable_identity_and_ignores_provenance():
    bundle = lutaml.PortableBundle.load(BUNDLE_TEXT)
    checksum = lutaml.bundle_checksum(BUNDLE)
    assert checksum == bundle.checksum
    assert checksum.startswith("sha256:")
    assert lutaml.bundle_checksum(BUNDLE_TEXT) == checksum

    with_provenance = dict(BUNDLE, provenance={"generator": "test"})
    assert lutaml.bundle_checksum(with_provenance) == checksum


def test_verify_bundle_checks_identity_canonical_bytes_and_checksum():
    canonical = lutaml.write_portable(BUNDLE_TEXT)
    identity = lutaml.verify_bundle(canonical)
    bundle = lutaml.PortableBundle.load(BUNDLE_TEXT)
    assert identity["id"] == bundle.id
    assert identity["version"] == bundle.version
    assert identity["roots"] == bundle.roots
    assert identity["checksum"] == bundle.checksum
    assert identity["is_canonical_json"] is True

    raw_identity = lutaml.verify_bundle(BUNDLE_TEXT)
    assert raw_identity["checksum"] == bundle.checksum
    assert raw_identity["is_canonical_json"] == (BUNDLE_TEXT == canonical)

    verified = lutaml.verify_bundle(
        canonical, expected_checksum=bundle.checksum
    )
    assert verified["checksum"] == bundle.checksum

    with pytest.raises(lutaml.LutamlError) as mismatch:
        lutaml.verify_bundle(canonical, expected_checksum="sha256:" + "0" * 64)
    assert mismatch.value.reason == "ChecksumMismatch"
    assert "expected sha256:" in str(mismatch.value)

    yaml_text = yaml.safe_dump(BUNDLE, sort_keys=False)
    from_yaml = lutaml.verify_bundle(yaml_text, format="yaml")
    assert from_yaml["checksum"] == bundle.checksum
    assert from_yaml["is_canonical_json"] is False

    with pytest.raises(lutaml.LutamlError) as invalid:
        lutaml.verify_bundle("{")
    assert invalid.value.reason == "InvalidDocument"
    assert error_clause(invalid.value) is None


def error_clause(error: lutaml.LutamlError):
    return getattr(error, "clause", None)


def test_contract_surface_is_reexported():
    for name in (
        "json_schema",
        "yaml_schema",
        "schema_value",
        "schema_digest",
        "mcp_tool_schema",
        "odcs_contract",
        "openapi_contract",
        "asyncapi_contract",
        "contract_identity",
        "verify_contract_identity",
        "sign_bundle",
        "verify_signature",
        "validation_receipt",
        "verify_receipt",
        "agent_contract_capabilities",
        "agent_contract_boundaries",
        "agent_contract_refusal_reasons",
        "AGENT_CONTRACT_BOUNDARIES",
        "AGENT_CONTRACT_REFUSAL_REASONS",
        "ASYNCAPI_CONTRACT_CLAUSE",
        "CONTRACT_IDENTITY_CLAUSE",
        "DETACHED_SIGNATURE_CLAUSE",
        "OPENAPI_CONTRACT_CLAUSE",
        "JSON_SCHEMA_DIALECT",
        "verify_bundle",
        "bundle_checksum",
        "jcs_canonical_json",
        "jcs_canonical_sha256",
        "ruby_canonical_json",
    ):
        assert hasattr(lutaml_rs, name), name
        assert name in lutaml.__all__

import pytest

import lutaml
import lutaml_rs


def test_capability_matrix_shape_and_statuses():
    matrix = lutaml.capability_matrix()
    assert set(matrix) == {"model", "format", "execution"}
    assert matrix["model"] and matrix["format"] and matrix["execution"]
    for entries in matrix.values():
        for entry in entries:
            assert set(entry) >= {
                "id",
                "area",
                "title",
                "status",
                "clause",
                "evidence",
                "scope",
                "aliases",
            }
            assert entry["status"] in ("supported", "partial", "refused")
            assert entry["evidence"]
            if entry["status"] == "refused":
                assert entry["clause"]["id"]
                assert entry["clause"]["message"]
            else:
                assert entry["clause"] is None

    statuses = {entry["id"]: entry["status"] for entries in matrix.values() for entry in entries}
    assert statuses["model.enums"] == "supported"
    assert statuses["model.evolution"] == "refused"
    assert statuses["model.runtime-register"] == "refused"
    assert statuses["format.json"] == "supported"


def test_capability_lookup_and_clause_catalogue():
    entry = lutaml.capability_lookup("model.evolution")
    assert entry["id"] == "model.evolution"
    assert entry["status"] == "refused"
    assert entry["clause"]["id"] == "model.evolution"
    assert lutaml.capability_lookup("enums")["id"] == "model.enums"
    assert lutaml.capability_lookup("model.no-such-feature") is None

    clauses = lutaml.capability_clauses()
    ids = {clause["id"] for clause in clauses}
    assert {"model.evolution", "model.runtime-register", "format.rdf", "format.unsupported"} <= ids
    assert all(clause["id"] and clause["message"] for clause in clauses)
    assert len(ids) == len(clauses)

    assert lutaml.refusal_clause("model.evolution")["id"] == "model.evolution"
    assert lutaml.refusal_clause("model.enums") is None
    assert lutaml.refusal_for("model.evolution")["id"] == "model.evolution"
    assert lutaml.refusal_for("model.enums") is None
    assert (
        lutaml.parse_refusal_clause("refused clause model.evolution: some detail")
        == "model.evolution"
    )
    assert lutaml.parse_refusal_clause("not a refusal") is None


def test_check_feature_returns_supported_and_refuses_by_name():
    supported = lutaml.check_feature("model.enums")
    assert supported["status"] == "supported"

    with pytest.raises(lutaml.UnsupportedFeatureError) as refusal:
        lutaml.check_feature("model.evolution")
    error = refusal.value
    assert isinstance(error, lutaml.LutamlError)
    assert isinstance(error, ValueError)
    assert error.feature == "model.evolution"
    assert error.clause == "model.evolution"
    assert error.detail
    assert str(error).startswith("refused clause model.evolution: ")

    with pytest.raises(lutaml.UnsupportedFeatureError) as unknown:
        lutaml.check_feature("model.no-such-feature")
    assert unknown.value.clause == "format.unsupported"


def test_format_lookup_and_refusals():
    assert lutaml.supported_formats() == ["xml", "json", "yaml", "toml", "hash"]
    assert lutaml.is_plan_format("json")
    assert not lutaml.is_plan_format("rdf")
    assert lutaml.plan_format("json") == "json"
    assert lutaml.plan_format("yaml") == "yaml"
    assert lutaml.require_format("toml")["id"]
    assert lutaml.require_format("hash")["status"] in ("supported", "partial")

    with pytest.raises(lutaml.UnsupportedFeatureError) as rdf:
        lutaml.require_format("rdf")
    assert rdf.value.clause == "format.rdf"
    with pytest.raises(lutaml.UnsupportedFeatureError) as unknown:
        lutaml.plan_format("no-such-format")
    assert unknown.value.clause == "format.unsupported"


def test_refuse_raises_structured_error():
    with pytest.raises(lutaml.UnsupportedFeatureError) as error:
        lutaml.refuse("my-feature", "agent/my_clause", "not available")
    assert error.value.feature == "my-feature"
    assert error.value.clause == "agent/my_clause"
    assert error.value.detail == "not available"
    assert str(error.value) == "refused clause agent/my_clause: not available"


def test_capability_refuse_builds_structured_record():
    record = lutaml.capability_refuse("model.evolution", "cannot version")
    assert record == {
        "feature": "model.evolution",
        "clause": "model.evolution",
        "detail": "cannot version",
        "line": "refused clause model.evolution: cannot version",
    }
    assert lutaml.capability_refuse("model.enums", "ignored") is None


def test_edit_refusal_clauses_and_surfaces():
    clauses = lutaml.edit_refusal_clauses()
    assert "edit.delta_schema_changed" in clauses
    assert "edit.delta_unsupported" in clauses
    assert "edit.residue_move_unsupported" in clauses
    assert "edit.path_filter_unsupported" in clauses
    assert "edit.path_patch_wire_unsupported" in clauses
    assert "edit.host_delta_put_unsupported" in clauses
    assert len(clauses) == len(set(clauses))

    surfaces = lutaml.edit_unsupported_surfaces()
    assert surfaces == [
        {"surface": "path_filter", "clause": "edit.path_filter_unsupported"},
        {"surface": "path_patch_wire", "clause": "edit.path_patch_wire_unsupported"},
        {"surface": "host_delta_put", "clause": "edit.host_delta_put_unsupported"},
    ]
    assert (
        lutaml.edit_unsupported_clause("path_filter")
        == "edit.path_filter_unsupported"
    )
    assert lutaml.edit_unsupported_clause("missing") is None


def test_lml_tooling_capabilities_and_refusals():
    capabilities = lutaml.lml_tooling_capabilities()
    by_id = {entry["id"]: entry for entry in capabilities}
    assert by_id["lml.schema.json"]["available"] is True
    assert by_id["lml.schema.yaml"]["available"] is True
    assert by_id["lml.include_resolution"]["available"] is True
    assert by_id["lml.include_manifest_sha256"]["available"] is True
    assert by_id["lml.live_models"]["available"] is True
    assert by_id["lml.source_spans"]["available"] is True
    assert by_id["lml.parser_diagnostics"]["available"] == (
        "grammar" in lutaml.capabilities()
    )
    assert lutaml.lml_tooling_capability("lml.live_models") == by_id["lml.live_models"]
    assert lutaml.lml_tooling_capability("lml.missing") is None

    refusals = lutaml.lml_tooling_refusals()
    refusal_ids = {entry["id"] for entry in refusals}
    assert "schema/unsupported_xsd" in refusal_ids
    assert "schema/unsupported_relaxng" in refusal_ids
    assert "live/unsupported_shape" in refusal_ids
    assert "schema/unsupported_enum_from_table" in refusal_ids
    for entry in refusals:
        assert entry["scope"] in ("schema", "live", "cli", "binding")
        assert entry["detail"]
    assert (
        lutaml.lml_tooling_refusal("schema/unsupported_xsd")["scope"] == "schema"
    )
    assert lutaml.lml_tooling_refusal("schema/no_such") is None


def test_capabilities_tokens_include_new_surfaces():
    capabilities = lutaml.capabilities()
    for token in (
        "lml-runtime",
        "lml-tooling",
        "lml-schema",
        "lml-live",
        "lml-transfer",
        "capability-matrix",
        "exact-values",
        "portable-declaration",
        "graph-delta",
    ):
        assert token in capabilities, token


def test_lutaml_rs_reexports_capability_surface():
    assert lutaml_rs.capability_matrix() == lutaml.capability_matrix()
    assert lutaml_rs.capability_lookup is lutaml.capability_lookup
    assert lutaml_rs.UnsupportedFeatureError is lutaml.UnsupportedFeatureError
    assert lutaml_rs.check_feature is lutaml.check_feature

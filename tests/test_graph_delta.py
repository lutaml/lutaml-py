import json
from pathlib import Path

import pytest

import lutaml

FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "graph" / "binding_sequence.json"
)
SCHEMA = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["schema"]


def test_graph_delta_put_matches_full_snapshot():
    graph = lutaml.Graph(SCHEMA)
    root = graph.create("Person@default")
    root.set_attribute("name", "Alice")
    previous = graph.snapshot_json()
    previous_dict = graph.snapshot()
    assert previous_dict == json.loads(previous)
    assert graph.delta_put_json(previous) == previous
    assert graph.delta_put(previous_dict) == previous_dict
    assert graph.delta_put(previous) == previous_dict

    root.set_attribute("age", 30)
    updated = graph.snapshot_json()
    assert graph.delta_put_json(previous) == updated
    assert graph.delta_put(previous_dict) == json.loads(updated)
    assert graph.delta_put(updated) == json.loads(updated)

    # The delta snapshot reuses unchanged node records but remains equal to
    # the full snapshot in values and bytes.
    delta = json.loads(graph.delta_put_json(previous))
    assert delta == json.loads(updated)
    assert delta["nodes"][0]["id"] == root.handle


def test_graph_delta_put_refusals_carry_named_clauses():
    graph = lutaml.Graph(SCHEMA)
    graph.create("Person@default")
    previous = json.loads(graph.snapshot_json())
    other_schema = json.loads(json.dumps(SCHEMA))
    other_schema["models"]["Other@default"] = {
        "model_id": "Other@default",
        "class_name": "Other",
        "local_name": "other",
        "attributes": [],
    }
    previous["schema"] = other_schema
    with pytest.raises(lutaml.LutamlError) as changed:
        graph.delta_put_json(json.dumps(previous))
    assert changed.value.clause == "edit.delta_schema_changed"
    assert "schema" in changed.value.detail

    with pytest.raises(lutaml.LutamlError) as invalid:
        graph.delta_put_json("{not json")
    assert invalid.value.clause == "edit.delta_unsupported"


def test_graph_delta_reexported():
    import lutaml_rs

    graph = lutaml.Graph(SCHEMA)
    assert hasattr(graph, "delta_put")
    assert hasattr(graph, "delta_put_json")
    assert lutaml_rs.Graph is lutaml.Graph

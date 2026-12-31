"""Live LML editing with incremental source updates and span tracking.

Run with::

    python3 examples/live_editing.py
"""
import lutaml

SOURCE = """lml "1.0"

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


def main() -> None:
    live = lutaml.LiveModel.from_lml(SOURCE)
    info = live.instances()[0]
    node = info["node"]
    print("Instances:", live.instances())
    print("Diagnostics:", live.validate())

    span = live.value_span(node, "location")
    print("Location span:", span)
    assert live.source()[span["start_offset"]:span["end_offset"]] == '"Paris"'

    live.set_attribute(node, "location", "Saint-Étienne")
    print("Updated source:\n" + live.source())
    assert live.source() == live.put()

    live.set_attribute(live.node_for_path("instances[0]"), "potter", "Ada")
    print("Final source:\n" + live.source())

    try:
        live.apply({"op": "create", "model_id": "Studio@default"})
    except lutaml.LiveModelError as error:
        print("Refused:", error.code, "-", error.message)
        assert error.code == "live/unsupported_shape"
        assert error.unsupported_shape


if __name__ == "__main__":
    main()

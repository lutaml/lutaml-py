import json
import struct
from fractions import Fraction
from pathlib import Path

import pytest

import lutaml
import lutaml_rs

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "values"
EXACT = json.loads((FIXTURES / "exact_vectors.json").read_text(encoding="utf-8"))
FLOAT_WIRE = json.loads(
    (FIXTURES / "float_wire_vectors.json").read_text(encoding="utf-8")
)


def bits_to_float(bits: str) -> float:
    return struct.unpack(">d", bytes.fromhex(bits))[0]


def test_exact_decimal_vectors_keep_authored_lexical_and_render_canonical():
    for vector in EXACT["decimals"]:
        value = lutaml.ExactDecimal.parse(vector["input"])
        assert value.value == vector["input"]
        assert str(value) == vector["input"]
        assert value.canonical() == vector["canonical"]
        assert lutaml.is_exact_decimal(vector["input"])
        assert lutaml.ExactDecimal(vector["input"]) == value

    assert lutaml.ExactDecimal("1.50").canonical() == "1.5"
    assert lutaml.ExactDecimal("1.50") != lutaml.ExactDecimal("1.5")
    assert lutaml.ExactDecimal("-0.0").canonical() == "0"
    assert repr(lutaml.ExactDecimal("1.50")) == "ExactDecimal('1.50')"


def test_exact_decimal_refuses_non_plain_lexical_forms():
    for text in ("", ".", "1e2", "0.15e1", "1_000", " 1", "1 ", "NaN", "Infinity"):
        assert not lutaml.is_exact_decimal(text), text
        with pytest.raises(lutaml.LmlCastError):
            lutaml.ExactDecimal.parse(text)


def test_exact_decimal_rational_parts_and_from_rational():
    value = lutaml.ExactDecimal("1.50")
    assert value.numerator == 3
    assert value.denominator == 2
    assert Fraction(value.numerator, value.denominator) == Fraction(3, 2)

    for vector in EXACT["rationals"]:
        numerator = int(vector["numerator"])
        denominator = int(vector["denominator"])
        if vector["refusal"] is None:
            decimal = lutaml.ExactDecimal.from_rational(numerator, denominator)
            assert decimal.canonical() == vector["canonical"]
            reduced = Fraction(numerator, denominator)
            assert decimal.numerator == reduced.numerator
            assert decimal.denominator == reduced.denominator
        else:
            with pytest.raises(lutaml.LmlCastError):
                lutaml.ExactDecimal.from_rational(numerator, denominator)

    with pytest.raises(lutaml.LmlCastError, match="must not be zero"):
        lutaml.ExactDecimal.from_rational(1, 0)
    with pytest.raises(TypeError):
        lutaml.ExactDecimal.from_rational("not-an-int", 2)


def test_exact_integer_and_integer_range():
    for text in ("0", "7", "-7", "+7", "123456789012345678901234567890"):
        value = lutaml.ExactInteger.parse(text)
        assert value.value == text
        assert str(value) == text
        assert value.integer == int(text)
        assert lutaml.is_exact_integer(text)

    for text in ("", ".5", "7.", "1e3", "1_0", " 7", "NaN"):
        assert not lutaml.is_exact_integer(text), text
        with pytest.raises(lutaml.LmlCastError):
            lutaml.ExactInteger.parse(text)

    assert lutaml.integer_in_range("7", positive=True)
    assert not lutaml.integer_in_range("0", positive=True)
    assert not lutaml.integer_in_range("-7", positive=True)
    assert lutaml.integer_in_range("0", positive=False)
    assert not lutaml.integer_in_range("-7", positive=False)
    assert not lutaml.integer_in_range("1.0", positive=False)


def test_portable_float_wire_vectors():
    for vector in FLOAT_WIRE["encode"]:
        value = bits_to_float(vector["bits"])
        assert lutaml.float_wire(value) == vector["wire"]
        portable = lutaml.PortableFloat(value)
        assert portable.wire == vector["wire"]
        assert portable.value == value
        assert str(portable) == vector["wire"]
        assert lutaml.parse_float_wire(vector["wire"]) == value
        assert lutaml.PortableFloat.parse(vector["wire"]) == portable

    for vector in FLOAT_WIRE["canonical"]:
        assert lutaml.canonical_float(vector["text"]) is vector["canonical"]

    assert lutaml.float_wire(0.0) == "0.0"
    assert lutaml.float_wire(-0.0) == "-0.0"
    assert lutaml.float_wire(1e16) == "1.0e16"
    with pytest.raises(lutaml.LmlCastError):
        lutaml.float_wire(float("nan"))
    with pytest.raises(lutaml.LmlCastError):
        lutaml.float_wire(float("inf"))
    with pytest.raises(lutaml.LmlCastError):
        lutaml.PortableFloat(float("nan"))
    with pytest.raises(lutaml.LmlCastError):
        lutaml.PortableFloat.parse("NaN")


def test_valid_hostname_rule():
    assert lutaml.valid_hostname("example.org")
    assert not lutaml.valid_hostname("")
    assert not lutaml.valid_hostname(" example.org")
    assert not lutaml.valid_hostname("example.org\n")


def test_values_surface_is_reexported():
    for name in (
        "ExactDecimal",
        "ExactInteger",
        "PortableFloat",
        "float_wire",
        "parse_float_wire",
        "canonical_float",
        "is_exact_decimal",
        "is_exact_integer",
        "integer_in_range",
        "valid_hostname",
    ):
        assert hasattr(lutaml_rs, name), name
        assert name in lutaml.__all__

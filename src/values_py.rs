//! Exact lexical values and portable float wire helpers.
//!
//! Mirrors `lutaml_rs::values`: no floating-point bridge, plain-decimal
//! lexical validation (`1`, `1.5`, `5.`, `.5`, `+1`; never `.`, exponents or
//! separators), exact rational arithmetic for terminating decimals, and
//! Ruby-compatible shortest round-trip float wire text.

use std::hash::{Hash, Hasher};
use std::str::FromStr;

use lutaml_rs::values::{self, ExactDecimal, ExactInteger, PortableFloat};
use num_bigint::BigInt;
use num_rational::BigRational;
use pyo3::exceptions::PyTypeError;
use pyo3::prelude::*;
use pyo3::types::PyString;

fn bigint_to_py(py: Python<'_>, value: &BigInt) -> PyResult<Py<PyAny>> {
    let text = value.to_string();
    let builtins = py.import_bound("builtins")?;
    let int_type = builtins.getattr("int")?;
    Ok(int_type.call1((text,))?.unbind())
}

fn py_to_bigint(obj: &Bound<'_, PyAny>) -> PyResult<BigInt> {
    let text: String = if let Ok(text) = obj.downcast::<PyString>() {
        text.extract()?
    } else {
        obj.str()?.extract()?
    };
    BigInt::from_str(&text)
        .map_err(|_| PyTypeError::new_err("expected an integer or a decimal digit string"))
}

fn hash_str(text: &str) -> isize {
    let mut hasher = std::collections::hash_map::DefaultHasher::new();
    text.hash(&mut hasher);
    hasher.finish() as isize
}

fn exact_decimal_error(message: impl Into<String>) -> PyErr {
    // Validation errors share the LML cast-style vocabulary: the lexical rule
    // is the same one generated codecs enforce.
    crate::LmlCastError::new_err(message.into())
}

/// An exact plain-decimal value that keeps its authored lexical form.
#[pyclass(name = "ExactDecimal", module = "lutaml._lutaml_native")]
#[derive(Clone)]
pub(crate) struct PyExactDecimal {
    inner: ExactDecimal,
}

impl PyExactDecimal {
    fn parse_inner(input: &str) -> PyResult<Self> {
        ExactDecimal::parse(input)
            .map(|inner| Self { inner })
            .map_err(|error| exact_decimal_error(error.to_string()))
    }
}

#[pymethods]
impl PyExactDecimal {
    /// Parse a plain decimal string (for example ``"1.50"``).
    #[new]
    fn new(input: String) -> PyResult<Self> {
        Self::parse_inner(&input)
    }

    /// Parse a plain decimal string.
    #[staticmethod]
    fn parse(input: String) -> PyResult<Self> {
        Self::parse_inner(&input)
    }

    /// Build the canonical decimal spelling of an exact reduced rational.
    /// Refuses non-terminating rationals such as ``1/3``.
    #[staticmethod]
    fn from_rational(
        numerator: &Bound<'_, PyAny>,
        denominator: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let numerator = py_to_bigint(numerator)?;
        let denominator = py_to_bigint(denominator)?;
        if denominator == BigInt::from(0) {
            return Err(exact_decimal_error("rational denominator must not be zero"));
        }
        let rational = BigRational::new(numerator, denominator);
        ExactDecimal::from_rational(rational)
            .map(|inner| Self { inner })
            .map_err(|error| exact_decimal_error(error.to_string()))
    }

    /// The authored lexical form, including trailing zeros and signed zero.
    #[getter]
    fn value(&self) -> String {
        self.inner.as_str().to_owned()
    }

    /// The canonical plain-decimal spelling (trailing zeros and signs removed).
    fn canonical(&self) -> PyResult<String> {
        values::render_decimal(self.inner.rational())
            .map_err(|error| exact_decimal_error(error.to_string()))
    }

    /// Numerator of the exact reduced rational value.
    #[getter]
    fn numerator(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        bigint_to_py(py, self.inner.rational().numer())
    }

    /// Denominator of the exact reduced rational value.
    #[getter]
    fn denominator(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        bigint_to_py(py, self.inner.rational().denom())
    }

    fn __str__(&self) -> String {
        self.inner.as_str().to_owned()
    }

    fn __repr__(&self) -> String {
        format!("ExactDecimal('{}')", self.inner.as_str())
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .downcast::<PyExactDecimal>()
            .map(|other| self.inner == other.borrow().inner)
            .unwrap_or(false)
    }

    fn __hash__(&self) -> isize {
        hash_str(self.inner.as_str())
    }
}

/// An exact arbitrary-size integer lexical value.
#[pyclass(name = "ExactInteger", module = "lutaml._lutaml_native")]
#[derive(Clone)]
pub(crate) struct PyExactInteger {
    inner: ExactInteger,
}

impl PyExactInteger {
    fn parse_inner(input: &str) -> PyResult<Self> {
        ExactInteger::parse(input)
            .map(|inner| Self { inner })
            .map_err(|error| exact_decimal_error(error.to_string()))
    }
}

#[pymethods]
impl PyExactInteger {
    /// Parse an exact integer string (for example ``"-7"`` or ``"+7"``).
    #[new]
    fn new(input: String) -> PyResult<Self> {
        Self::parse_inner(&input)
    }

    /// Parse an exact integer string.
    #[staticmethod]
    fn parse(input: String) -> PyResult<Self> {
        Self::parse_inner(&input)
    }

    /// The authored lexical form.
    #[getter]
    fn value(&self) -> String {
        self.inner.as_str().to_owned()
    }

    /// The value as a Python ``int`` (arbitrary precision).
    #[getter]
    fn integer(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        bigint_to_py(py, self.inner.as_bigint())
    }

    fn __str__(&self) -> String {
        self.inner.as_str().to_owned()
    }

    fn __repr__(&self) -> String {
        format!("ExactInteger('{}')", self.inner.as_str())
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .downcast::<PyExactInteger>()
            .map(|other| self.inner == other.borrow().inner)
            .unwrap_or(false)
    }

    fn __hash__(&self) -> isize {
        hash_str(self.inner.as_str())
    }
}

/// A finite IEEE-754 double with its portable Ruby-compatible wire spelling.
#[pyclass(name = "PortableFloat", module = "lutaml._lutaml_native")]
#[derive(Clone)]
pub(crate) struct PyPortableFloat {
    inner: PortableFloat,
}

impl PyPortableFloat {
    fn from_value(value: f64) -> PyResult<Self> {
        PortableFloat::new(value)
            .map(|inner| Self { inner })
            .map_err(|error| exact_decimal_error(error.to_string()))
    }
}

#[pymethods]
impl PyPortableFloat {
    /// Wrap a finite float; NaN and infinities are refused.
    #[new]
    fn new(value: f64) -> PyResult<Self> {
        Self::from_value(value)
    }

    /// Parse a float from its portable wire spelling.
    #[staticmethod]
    fn parse(input: String) -> PyResult<Self> {
        PortableFloat::parse(&input)
            .map(|inner| Self { inner })
            .map_err(|error| exact_decimal_error(error.to_string()))
    }

    /// The IEEE-754 double value.
    #[getter]
    fn value(&self) -> f64 {
        self.inner.get()
    }

    /// The shortest round-trip wire text (for example ``"1.0"`` or
    /// ``"1.0e16"``).
    #[getter]
    fn wire(&self) -> String {
        self.inner.to_wire()
    }

    fn __float__(&self) -> f64 {
        self.inner.get()
    }

    fn __str__(&self) -> String {
        self.inner.to_wire()
    }

    fn __repr__(&self) -> String {
        format!("PortableFloat('{}')", self.inner.to_wire())
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .downcast::<PyPortableFloat>()
            .map(|other| self.inner == other.borrow().inner)
            .unwrap_or(false)
    }

    fn __hash__(&self) -> isize {
        let value = self.inner.get();
        let bits = if value == 0.0 { 0u64 } else { value.to_bits() };
        bits as isize
    }
}

/// Whether `input` is a plain exact decimal string.
#[pyfunction]
fn is_exact_decimal(input: &str) -> bool {
    values::is_exact_decimal(input)
}

/// Whether `input` is an exact integer string.
#[pyfunction]
fn is_exact_integer(input: &str) -> bool {
    values::is_exact_integer(input)
}

/// Whether `input` is an exact integer in the positive / non-negative domain.
#[pyfunction]
fn integer_in_range(input: &str, positive: bool) -> bool {
    values::integer_in_range(input, positive)
}

/// Ruby's Metaschema hostname rule: nonempty text without outer whitespace or
/// an embedded newline.
#[pyfunction]
fn valid_hostname(text: &str) -> bool {
    values::valid_hostname(text)
}

/// The portable shortest round-trip wire text of a finite float.
#[pyfunction]
fn float_wire(value: f64) -> PyResult<String> {
    PortableFloat::new(value)
        .map(PortableFloat::to_wire)
        .map_err(|error| exact_decimal_error(error.to_string()))
}

/// Parse a float from its portable wire spelling.
#[pyfunction]
fn parse_float_wire(input: &str) -> PyResult<f64> {
    values::parse_float_wire(input).map_err(|error| exact_decimal_error(error.to_string()))
}

/// Whether `input` is the canonical wire spelling of a float.
#[pyfunction]
fn canonical_float(input: &str) -> bool {
    values::canonical_float(input)
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyExactDecimal>()?;
    module.add_class::<PyExactInteger>()?;
    module.add_class::<PyPortableFloat>()?;
    module.add_function(wrap_pyfunction!(is_exact_decimal, module)?)?;
    module.add_function(wrap_pyfunction!(is_exact_integer, module)?)?;
    module.add_function(wrap_pyfunction!(integer_in_range, module)?)?;
    module.add_function(wrap_pyfunction!(valid_hostname, module)?)?;
    module.add_function(wrap_pyfunction!(float_wire, module)?)?;
    module.add_function(wrap_pyfunction!(parse_float_wire, module)?)?;
    module.add_function(wrap_pyfunction!(canonical_float, module)?)?;
    Ok(())
}

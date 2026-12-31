//! Portable declaration runtime, serialization hooks, and canonical JSON
//! verification helpers.
//!
//! Mirrors `lutaml_rs::portable`: `PortableDeclaration` validation and
//! materialization, the serialization hook-slot seam (declared slots refuse
//! with `custom_serialization` until a hand-written implementation exists),
//! the plan graph per key-value format, and the two canonical JSON spellings
//! (`ruby_canonical_json` for bundle checksums, RFC 8785 JCS for
//! `canonical_sha256`).

use lutaml_rs::capability::plan_format;
use lutaml_rs::lml;
use lutaml_rs::plan::PlanError;
use lutaml_rs::portable::bindings::{HookDirection, SerializationHooks};
use lutaml_rs::portable::{
    DefaultBindings, MaterializeOptions, PolymorphicBindings, PortableDeclaration,
};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyString};
use serde_json::Value as JsonValue;

use crate::capability_py::unsupported_feature_error;
use crate::graph::{json_text_to_py, neutral_json_from_py};
use crate::{input_format, parse_bindings, source_bytes};

fn plan_error(py: Python<'_>, error: &PlanError) -> PyErr {
    let err = crate::LutamlError::new_err(error.to_string());
    let value = err.value_bound(py);
    if let Some(clause) = error.refusal_clause() {
        let _ = value.setattr("clause", clause.id);
        let _ = value.setattr("detail", clause.message);
    }
    err
}

fn json_value_from_py(py: Python<'_>, obj: &Bound<'_, PyAny>) -> PyResult<JsonValue> {
    if let Ok(text) = obj.downcast::<PyString>() {
        let text: String = text.extract()?;
        return serde_json::from_str(&text)
            .map_err(|error| crate::LutamlError::new_err(format!("invalid JSON: {error}")));
    }
    let json = neutral_json_from_py(py, obj)?;
    serde_json::from_str(&json)
        .map_err(|error| crate::LutamlError::new_err(format!("invalid JSON: {error}")))
}

fn direction_name(direction: HookDirection) -> &'static str {
    match direction {
        HookDirection::Read => "read",
        HookDirection::Write => "write",
    }
}

fn hooks_list(py: Python<'_>, hooks: &SerializationHooks) -> PyResult<Py<PyAny>> {
    let list = pyo3::types::PyList::empty_bound(py);
    for (name, direction) in hooks.slots() {
        let dict = PyDict::new_bound(py);
        dict.set_item("name", name.as_str())?;
        dict.set_item("direction", direction_name(*direction))?;
        list.append(dict)?;
    }
    Ok(list.into_any().unbind())
}

fn materialize_options(bindings: Option<&Bound<'_, PyAny>>) -> PyResult<MaterializeOptions> {
    Ok(MaterializeOptions {
        type_bindings: parse_bindings(bindings)?,
    })
}

/// A validated portable declaration: immutable canonical identity, typed
/// bundle, materialization verification, plan graphs, and hook slots.
#[pyclass(name = "PortableDeclaration", module = "lutaml._lutaml_native")]
#[derive(Clone)]
pub(crate) struct PyPortableDeclaration {
    inner: PortableDeclaration,
}

#[pymethods]
impl PyPortableDeclaration {
    /// Load and validate a portable declaration (a bundle or v2 model
    /// document). ``source`` is ``str`` or ``bytes``; ``format`` is ``"json"``
    /// (default) or ``"yaml"`` / ``"yml"``.
    #[staticmethod]
    #[pyo3(signature = (source, format = None))]
    fn load(py: Python<'_>, source: &Bound<'_, PyAny>, format: Option<&str>) -> PyResult<Self> {
        let bytes = source_bytes(source)?;
        let format = input_format(format)?;
        let inner = py
            .allow_threads(move || PortableDeclaration::load(&bytes, format))
            .map_err(|error| crate::contract_error(py, &error))?;
        Ok(Self { inner })
    }

    /// Load from JSON text or bytes.
    #[staticmethod]
    fn load_json(py: Python<'_>, source: &Bound<'_, PyAny>) -> PyResult<Self> {
        Self::load(py, source, Some("json"))
    }

    /// Load with trusted default and polymorphic binding tables applied to
    /// the declaration draft before validation. Tables are JSON text or
    /// Python mappings; ``None`` means an empty table.
    #[staticmethod]
    #[pyo3(signature = (source, format = None, default_bindings = None, polymorphic_bindings = None))]
    fn load_with_bindings(
        py: Python<'_>,
        source: &Bound<'_, PyAny>,
        format: Option<&str>,
        default_bindings: Option<&Bound<'_, PyAny>>,
        polymorphic_bindings: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let bytes = source_bytes(source)?;
        let format = input_format(format)?;
        let defaults = match default_bindings {
            Some(value) if !value.is_none() => {
                let value = json_value_from_py(py, value)?;
                DefaultBindings::from_value(&value)
                    .map_err(|error| crate::contract_error(py, &error))?
            }
            _ => DefaultBindings::new(),
        };
        let polymorphic = match polymorphic_bindings {
            Some(value) if !value.is_none() => {
                let value = json_value_from_py(py, value)?;
                PolymorphicBindings::from_value(&value)
                    .map_err(|error| crate::contract_error(py, &error))?
            }
            _ => PolymorphicBindings::new(),
        };
        let inner = py
            .allow_threads(move || {
                PortableDeclaration::load_with_bindings(&bytes, format, &defaults, &polymorphic)
            })
            .map_err(|error| crate::contract_error(py, &error))?;
        Ok(Self { inner })
    }

    /// Canonical checksum (``sha256:...``) pinned by the loader.
    #[getter]
    fn checksum(&self) -> &str {
        self.inner.checksum()
    }

    /// Canonical portable JSON text pinned by the loader.
    #[getter]
    fn canonical_json(&self) -> &str {
        self.inner.canonical_json()
    }

    /// Declared root model IDs.
    #[getter]
    fn roots(&self) -> Vec<String> {
        self.inner.bundle().roots.clone()
    }

    /// Every model ID in the declaration.
    #[getter]
    fn model_ids(&self) -> Vec<String> {
        self.inner.bundle().models.keys().cloned().collect()
    }

    /// The original parsed (post-binding) declaration tree.
    fn source(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let text = serde_json::to_string(self.inner.source())
            .map_err(|error| crate::LutamlError::new_err(error.to_string()))?;
        json_text_to_py(py, &text)
    }

    /// The typed bundle serialized as JSON.
    fn bundle_json(&self) -> PyResult<String> {
        serde_json::to_string(self.inner.bundle())
            .map_err(|error| crate::LutamlError::new_err(error.to_string()))
    }

    /// Re-derivation gate (`verify_materialization`): materialize the
    /// declaration, project it back to exporter form, and require the same
    /// bundle. Returns ``{"checksum", "canonical_json"}``.
    #[pyo3(signature = (bindings = None))]
    fn verify_materialization(
        &self,
        py: Python<'_>,
        bindings: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Py<PyAny>> {
        let options = materialize_options(bindings)?;
        let verified = self
            .inner
            .verify_materialization(&options)
            .map_err(|error| crate::contract_error(py, &error))?;
        let dict = PyDict::new_bound(py);
        dict.set_item("checksum", verified.checksum)?;
        dict.set_item("canonical_json", verified.canonical_json)?;
        Ok(dict.into_any().unbind())
    }

    /// Build the executable key-value plan graph for ``format`` (`json`,
    /// `yaml`, `toml`, or `hash`) as a Python mapping.
    fn plan_graph(&self, py: Python<'_>, format: &str) -> PyResult<Py<PyAny>> {
        let text = self.plan_graph_json(py, format)?;
        json_text_to_py(py, &text)
    }

    /// Build the executable key-value plan graph for ``format`` and return
    /// its canonical JSON text.
    fn plan_graph_json(&self, py: Python<'_>, format: &str) -> PyResult<String> {
        let plan_format = plan_format(format).map_err(|refusal| {
            unsupported_feature_error(py, &refusal.feature, refusal.clause_id(), &refusal.detail)
        })?;
        let graph = self
            .inner
            .plan_graph(plan_format)
            .map_err(|error| crate::contract_error(py, &error))?;
        graph.to_json().map_err(|error| plan_error(py, &error))
    }

    /// Declared serialization hook slots of one model as
    /// ``[{"name", "direction"}]``.
    #[pyo3(signature = (model_id, bindings = None))]
    fn serialization_hooks(
        &self,
        py: Python<'_>,
        model_id: &str,
        bindings: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Py<PyAny>> {
        let options = materialize_options(bindings)?;
        let materialized = self
            .inner
            .materialize_with(&options)
            .map_err(|error| crate::contract_error(py, &error))?;
        let model = materialized
            .model(model_id)
            .ok_or_else(|| crate::LutamlError::new_err(format!("unknown model {model_id}")))?;
        hooks_list(py, &model.hooks_registry())
    }

    /// Every declared hook slot in the declaration as
    /// ``[{"model_id", "name", "direction"}]``.
    #[pyo3(signature = (bindings = None))]
    fn all_hooks(
        &self,
        py: Python<'_>,
        bindings: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Py<PyAny>> {
        let options = materialize_options(bindings)?;
        let materialized = self
            .inner
            .materialize_with(&options)
            .map_err(|error| crate::contract_error(py, &error))?;
        let list = pyo3::types::PyList::empty_bound(py);
        for (model_id, hook) in materialized.all_hooks() {
            let dict = PyDict::new_bound(py);
            dict.set_item("model_id", model_id)?;
            dict.set_item("name", hook.name)?;
            dict.set_item("direction", direction_name(hook.direction))?;
            list.append(dict)?;
        }
        Ok(list.into_any().unbind())
    }

    /// Exercise the hook-slot seam: every declared-but-unimplemented hook
    /// raises the explicit `custom_serialization` error naming the slot.
    #[pyo3(signature = (model_id, name, bindings = None))]
    fn custom_serialization(
        &self,
        py: Python<'_>,
        model_id: &str,
        name: &str,
        bindings: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<()> {
        let options = materialize_options(bindings)?;
        let materialized = self
            .inner
            .materialize_with(&options)
            .map_err(|error| crate::contract_error(py, &error))?;
        let model = materialized
            .model(model_id)
            .ok_or_else(|| crate::LutamlError::new_err(format!("unknown model {model_id}")))?;
        model
            .hooks_registry()
            .custom_serialization(name)
            .map_err(|error| crate::contract_error(py, &error))
    }

    fn __repr__(&self) -> String {
        format!(
            "PortableDeclaration(roots={:?}, checksum={:?})",
            self.inner.bundle().roots,
            self.inner.checksum()
        )
    }
}

/// RFC 8785 canonical JSON of a JSON document string or Python value.
#[pyfunction]
fn jcs_canonical_json(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<String> {
    let value = json_value_from_py(py, value)?;
    lutaml_rs::portable::jcs_canonical_json(&value).ok_or_else(|| {
        crate::LutamlError::new_err("a non-finite float has no canonical JSON spelling")
    })
}

/// ``sha256(JCS(value))`` lowercase hex of a JSON document string or Python
/// value.
#[pyfunction]
fn jcs_canonical_sha256(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<String> {
    let value = json_value_from_py(py, value)?;
    lutaml_rs::portable::jcs_canonical_sha256(&value).ok_or_else(|| {
        crate::LutamlError::new_err("a non-finite float has no canonical JSON spelling")
    })
}

/// Ruby `Bundle#canonical_json` spelling: recursively sorted keys, compact
/// JSON, non-ASCII unescaped. Accepts a JSON string or a Python mapping.
#[pyfunction]
fn ruby_canonical_json(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<String> {
    let value = json_value_from_py(py, value)?;
    Ok(lutaml_rs::portable::ruby_canonical_json(&value))
}

/// The `sha256:<hex>` semantic bundle checksum (excluding ``provenance``).
#[pyfunction]
fn bundle_checksum(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<String> {
    let value = json_value_from_py(py, value)?;
    Ok(lutaml_rs::portable::bundle_checksum(&value))
}

/// Verify a portable bundle or v1 document and return its pinned identity.
///
/// Raises ``LutamlError`` when the document is invalid or ``expected_checksum``
/// does not match. ``is_canonical_json`` reports whether the supplied JSON
/// text (or bytes) already equals the pinned canonical JSON.
#[pyfunction]
#[pyo3(signature = (source, expected_checksum = None, format = None))]
fn verify_bundle(
    py: Python<'_>,
    source: &Bound<'_, PyAny>,
    expected_checksum: Option<&str>,
    format: Option<&str>,
) -> PyResult<Py<PyAny>> {
    let bytes = source_bytes(source)?;
    let format = input_format(format)?;
    let input_bytes = bytes.clone();
    let snapshot = py
        .allow_threads(move || lml::load(&bytes, format))
        .map_err(|error| crate::contract_error(py, &error))?;
    if let Some(expected) = expected_checksum {
        snapshot
            .verify_checksum(expected)
            .map_err(|error| crate::contract_error(py, &error))?;
    }
    let identity = PyDict::new_bound(py);
    identity.set_item("id", crate::snapshot_id(&snapshot))?;
    identity.set_item("version", crate::snapshot_version(&snapshot))?;
    identity.set_item("roots", crate::snapshot_roots(&snapshot))?;
    identity.set_item("checksum", snapshot.checksum())?;
    identity.set_item(
        "is_canonical_json",
        input_bytes.as_slice() == snapshot.canonical_json().as_bytes(),
    )?;
    Ok(identity.into_any().unbind())
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyPortableDeclaration>()?;
    module.add_function(wrap_pyfunction!(jcs_canonical_json, module)?)?;
    module.add_function(wrap_pyfunction!(jcs_canonical_sha256, module)?)?;
    module.add_function(wrap_pyfunction!(ruby_canonical_json, module)?)?;
    module.add_function(wrap_pyfunction!(bundle_checksum, module)?)?;
    module.add_function(wrap_pyfunction!(verify_bundle, module)?)?;
    Ok(())
}

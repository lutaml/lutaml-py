//! Live LML models on the incremental graph tier with source spans.
//!
//! Mirrors `lutaml_rs::lml::live::LiveModel`: parse `.lml` text into a
//! graph-backed live instance model, apply graph operations with incremental
//! source updates, and report span-accurate diagnostics. Unsupported shapes
//! refuse with the named `live/unsupported_shape` diagnostic and leave the
//! live model, graph, and source unchanged.

use std::sync::Mutex;

use lutaml_rs::graph::{Address, SourceSpan};
use lutaml_rs::lml::live::{LiveDiagnostic, LiveInstanceInfo, LiveModel};
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::graph::{
    json_text_to_py, node_id_from_py, operation_from_py, path_collection, py_to_input,
    selector_from_py, serde_to_py, slot_to_py,
};

fn lock_error() -> PyErr {
    PyRuntimeError::new_err("live model lock poisoned")
}

pub(crate) fn span_to_py(py: Python<'_>, span: Option<&SourceSpan>) -> PyResult<Py<PyAny>> {
    let Some(span) = span else {
        return Ok(py.None());
    };
    let dict = PyDict::new_bound(py);
    dict.set_item("start_offset", span.start_offset)?;
    dict.set_item("end_offset", span.end_offset)?;
    dict.set_item("start_line", span.start_line)?;
    dict.set_item("start_column", span.start_column)?;
    dict.set_item("end_line", span.end_line)?;
    dict.set_item("end_column", span.end_column)?;
    Ok(dict.into_any().unbind())
}

pub(crate) fn live_error(py: Python<'_>, diagnostic: &LiveDiagnostic) -> PyErr {
    let error = crate::LiveModelError::new_err(diagnostic.to_string());
    let value = error.value_bound(py);
    let _ = value.setattr("code", diagnostic.code.as_str());
    let _ = value.setattr("severity", diagnostic.severity.as_str());
    let _ = value.setattr("message", diagnostic.message.as_str());
    if let Ok(span) = span_to_py(py, diagnostic.span.as_ref()) {
        let _ = value.setattr("span", span);
    }
    let _ = value.setattr("path", diagnostic.path.clone());
    let _ = value.setattr("remedy", diagnostic.remedy.clone());
    let _ = value.setattr("unsupported_shape", diagnostic.is_unsupported_shape());
    error
}

/// A graph-backed live LML model with incremental source and span tracking.
#[pyclass(name = "LiveModel", module = "lutaml._lutaml_native")]
pub(crate) struct PyLiveModel {
    inner: Mutex<LiveModel>,
}

#[pymethods]
impl PyLiveModel {
    /// Parse LML text, compile its model, build the graph-backed live model,
    /// and attach source spans to every instance node.
    #[staticmethod]
    fn from_lml(py: Python<'_>, source: String) -> PyResult<Self> {
        let model = py
            .allow_threads(move || LiveModel::from_lml(source))
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(Self {
            inner: Mutex::new(model),
        })
    }

    /// The incrementally maintained source text.
    fn source(&self) -> PyResult<String> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        Ok(model.source().to_owned())
    }

    /// Full canonical re-emission of the live document model.
    fn put(&self) -> PyResult<String> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        Ok(model.put())
    }

    /// Alias for :meth:`put`.
    fn to_lml(&self) -> PyResult<String> {
        self.put()
    }

    /// Execute one graph operation (wire map or JSON text) and incrementally
    /// synchronize the document model and source text. A failed or
    /// unsupported operation leaves the model, graph, and source unchanged.
    fn apply(&self, py: Python<'_>, operation: &Bound<'_, PyAny>) -> PyResult<Py<PyAny>> {
        let operation = operation_from_py(py, operation)?;
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        let result = model
            .apply(operation)
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        serde_to_py(py, &result)
    }

    /// Validate the live document: schema declarations plus instance
    /// requirements, primitive types, value sets, patterns, and attribute
    /// names. Returns diagnostic maps carrying source spans.
    fn validate(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        serde_to_py(py, &model.validate())
    }

    /// Public summaries of every instance node in the live model.
    fn instances(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        serde_to_py(py, &model.instances())
    }

    /// The instance summary for one node handle, or ``None``.
    fn instance_info(&self, py: Python<'_>, node: &Bound<'_, PyAny>) -> PyResult<Py<PyAny>> {
        let node = node_id_from_py(node)?;
        let model = self.inner.lock().map_err(|_| lock_error())?;
        match model.instance_info(node) {
            Some(info) => serde_to_py(py, &info),
            None => Ok(py.None()),
        }
    }

    /// The root node handle (an int).
    #[getter]
    fn root(&self) -> PyResult<u64> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        Ok(model.root().raw())
    }

    /// Every node handle in the live graph, in node-id order.
    fn node_ids(&self) -> PyResult<Vec<u64>> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        Ok(model.graph().nodes().keys().map(|id| id.raw()).collect())
    }

    /// Resolve a document path (such as ``instances[0]``) to a node handle.
    fn node_for_path(&self, path: &str) -> PyResult<Option<u64>> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        Ok(model.node_for_path(path).map(|id| id.raw()))
    }

    /// The source span of a node, or ``None``.
    fn node_span(&self, py: Python<'_>, node: &Bound<'_, PyAny>) -> PyResult<Py<PyAny>> {
        let node = node_id_from_py(node)?;
        let model = self.inner.lock().map_err(|_| lock_error())?;
        span_to_py(py, model.node_span(node).as_ref())
    }

    /// The source span of an attribute value, or ``None``.
    fn value_span(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        attribute: &str,
    ) -> PyResult<Py<PyAny>> {
        let node = node_id_from_py(node)?;
        let model = self.inner.lock().map_err(|_| lock_error())?;
        span_to_py(py, model.value_span(node, attribute).as_ref())
    }

    /// The source span of an attribute statement, or ``None``.
    fn statement_span(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        attribute: &str,
    ) -> PyResult<Py<PyAny>> {
        let node = node_id_from_py(node)?;
        let model = self.inner.lock().map_err(|_| lock_error())?;
        span_to_py(py, model.statement_span(node, attribute).as_ref())
    }

    /// The source span of an attribute name token, or ``None``.
    fn attribute_name_span(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        attribute: &str,
    ) -> PyResult<Py<PyAny>> {
        let node = node_id_from_py(node)?;
        let model = self.inner.lock().map_err(|_| lock_error())?;
        span_to_py(py, model.attribute_name_span(node, attribute).as_ref())
    }

    /// Read one attribute slot from the live graph.
    fn get_attribute(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        selector: &Bound<'_, PyAny>,
    ) -> PyResult<Py<PyAny>> {
        let node = node_id_from_py(node)?;
        let selector = selector_from_py(py, selector)?;
        let model = self.inner.lock().map_err(|_| lock_error())?;
        let slot = model
            .graph()
            .get_attribute(node, &selector)
            .map_err(|error| crate::graph::graph_error(py, &error))?;
        slot_to_py(py, &slot)
    }

    /// Set one attribute value through the live bridge, synchronizing the
    /// source text. Collection attributes accept a list or a tagged input.
    fn set_attribute(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        selector: &Bound<'_, PyAny>,
        value: &Bound<'_, PyAny>,
    ) -> PyResult<()> {
        let node = node_id_from_py(node)?;
        let selector = selector_from_py(py, selector)?;
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        let collection = model
            .graph()
            .attribute_spec(node, &selector)
            .map_err(|error| crate::graph::graph_error(py, &error))?
            .collection;
        let value = py_to_input(py, value, collection)?;
        model
            .apply(lutaml_rs::graph::Operation::Set {
                address: Address::attribute(node, selector),
                value,
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(())
    }

    /// Remove one attribute through the live bridge.
    fn remove_attribute(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        selector: &Bound<'_, PyAny>,
    ) -> PyResult<()> {
        let node = node_id_from_py(node)?;
        let selector = selector_from_py(py, selector)?;
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        model
            .apply(lutaml_rs::graph::Operation::Remove {
                address: Address::attribute(node, selector),
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(())
    }

    /// Clear one attribute through the live bridge.
    fn clear_attribute(
        &self,
        py: Python<'_>,
        node: &Bound<'_, PyAny>,
        selector: &Bound<'_, PyAny>,
    ) -> PyResult<()> {
        let node = node_id_from_py(node)?;
        let selector = selector_from_py(py, selector)?;
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        model
            .apply(lutaml_rs::graph::Operation::Clear {
                address: Address::attribute(node, selector),
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(())
    }

    /// Read a dotted path from the live graph.
    fn get_path(&self, py: Python<'_>, path: &str) -> PyResult<Py<PyAny>> {
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        let result = model
            .apply(lutaml_rs::graph::Operation::Get {
                address: Address::path(path),
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        serde_to_py(py, &result)
    }

    /// Set a dotted path in the live graph, synchronizing the source text.
    fn set_path(&self, py: Python<'_>, path: &str, value: &Bound<'_, PyAny>) -> PyResult<()> {
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        let collection = path_collection(model.graph(), path)
            .map_err(|error| crate::graph::graph_error(py, &error))?;
        let value = py_to_input(py, value, collection)?;
        model
            .apply(lutaml_rs::graph::Operation::Set {
                address: Address::path(path),
                value,
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(())
    }

    /// Remove a dotted path from the live graph, synchronizing the source.
    fn remove_path(&self, py: Python<'_>, path: &str) -> PyResult<()> {
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        model
            .apply(lutaml_rs::graph::Operation::Remove {
                address: Address::path(path),
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(())
    }

    /// Clear a dotted path in the live graph, synchronizing the source.
    fn clear_path(&self, py: Python<'_>, path: &str) -> PyResult<()> {
        let mut model = self.inner.lock().map_err(|_| lock_error())?;
        model
            .apply(lutaml_rs::graph::Operation::Clear {
                address: Address::path(path),
            })
            .map_err(|diagnostic| live_error(py, &diagnostic))?;
        Ok(())
    }

    /// The live graph snapshot as a JSON string (equal to a full re-emission).
    fn graph_snapshot_json(&self) -> PyResult<String> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        model
            .graph()
            .to_json()
            .map_err(|error| crate::LutamlError::new_err(error.to_string()))
    }

    /// The live graph snapshot as a Python mapping.
    fn graph_snapshot(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let text = self.graph_snapshot_json()?;
        json_text_to_py(py, &text)
    }

    fn __repr__(&self) -> PyResult<String> {
        let model = self.inner.lock().map_err(|_| lock_error())?;
        Ok(format!(
            "LiveModel(instances={}, root={})",
            model.instances().len(),
            model.root().raw()
        ))
    }
}

/// Instance summaries are serialized by the crate; keep the explicit import
/// used so the module documents the wire shape.
#[allow(dead_code)]
fn _instance_type_anchor(_: &LiveInstanceInfo) {}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyLiveModel>()?;
    Ok(())
}

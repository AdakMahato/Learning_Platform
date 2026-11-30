"""Run with PYTHONPATH pointing at the isolated lab's site-packages so the SDK is IMPORTABLE (but not installed in the app env):
the ordinary app code paths must still not import it."""
import sys

sys.path.insert(0, ".")
from components.quantum_computing import qc_qiskit_bridge as br
import components.visualization_registry  # noqa: F401
from components.quantum_computing import qc_registry_adapter, qc_stage_ui, qc_labs_qc3, qc_labs_qc2  # noqa: F401
from streamlit.testing.v1 import AppTest

print("sdk_discoverable:", br.qiskit_available())
at = AppTest.from_string("import sys; sys.path.insert(0, '.')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC3-M8')", default_timeout=120).run()
print("exceptions:", len(at.exception))
leaked = sorted(m for m in sys.modules if m.split('.')[0] in ('qiskit', 'qiskit_aer', 'qiskit_ibm_runtime'))
print("qiskit modules imported:", leaked)
sys.exit(0 if (br.qiskit_available() and not leaked and not at.exception) else 1)

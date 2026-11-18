"""Canonical UI value types for dynamic forms.

Single source of truth is ``shared/value-types.json`` at the repository root;
the frontend imports the same file with ``resolveJsonModule``. ``ValueType``
stays a static ``Literal`` so mypy and IDEs see the members. At import time the
two are compared, so drift fails fast instead of silently shipping a field type
the frontend cannot render.
"""

import json
from pathlib import Path
from typing import Literal, get_args

_FALLBACK = (
    "text",
    "textarea",
    "password",
    "switch",
    "checkbox",
    "select",
    "listTable",
    "reference",
    "referenceNode",
    "referenceArray",
)

_SHARED_PATH = Path(__file__).resolve().parents[3] / "shared" / "value-types.json"

# shortcut: standalone backend deployments without the repository root fall
# back to the bundled tuple; the tuple is checked against the shared file on
# every import when it is present.
if _SHARED_PATH.is_file():
    VALUE_TYPES = tuple(json.loads(_SHARED_PATH.read_text(encoding="utf-8")))
else:
    VALUE_TYPES = _FALLBACK

ValueType = Literal[
    "text",
    "textarea",
    "password",
    "switch",
    "checkbox",
    "select",
    "listTable",
    "reference",
    "referenceNode",
    "referenceArray",
]

if get_args(ValueType) != VALUE_TYPES:
    raise RuntimeError(
        "shared/value-types.json is out of sync with app.common.value_types.ValueType"
    )

"""Backward-compatibility shim re-exporting privacy controls from observox.privacy."""

from observox.privacy import (
    PROHIBITED_BIOMETRIC_COLUMNS,
    ConsentRecord,
    assert_demo_mode_hardware_isolation,
    enforce_sensor_consent,
    get_privacy_posture_summary,
    validate_no_biometric_schema,
)

__all__ = [
    "PROHIBITED_BIOMETRIC_COLUMNS",
    "ConsentRecord",
    "assert_demo_mode_hardware_isolation",
    "enforce_sensor_consent",
    "get_privacy_posture_summary",
    "validate_no_biometric_schema",
]

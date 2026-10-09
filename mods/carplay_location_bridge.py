"""Host-side send preparation, NOT an installed device transport or iAP encoder.

No hardware I/O. A verified in-process adapter must still supply the actual ABI,
encoding, request mapping and disconnect lifecycle. Never fabricate missing data.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class LocationSample:
    source: str
    observed_monotonic: float
    latitude: float
    longitude: float
    accuracy_m: float
    speed_mps: float | None = None
    true_heading_deg: float | None = None
    heading_accuracy_deg: float | None = None


def prepare(sample, *, now_monotonic, connected, requested,
            source_verified=False, adapter_verified=False, max_age_s=2.0):
    """Fail-closed readiness check; output stays internal, not a wire payload."""
    reasons = []
    if not connected: reasons.append('carplay_disconnected')
    if not requested: reasons.append('location_not_requested')
    if not source_verified: reasons.append('vehicle_source_unverified')
    if not adapter_verified: reasons.append('transport_abi_and_encoding_unverified')
    numeric = (now_monotonic, sample.observed_monotonic, max_age_s,
               sample.latitude, sample.longitude, sample.accuracy_m)
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
               and math.isfinite(v) for v in numeric):
        reasons.append('nonfinite_or_invalid_sample')
    else:
        age = now_monotonic - sample.observed_monotonic
        if max_age_s <= 0 or age < 0 or age > max_age_s: reasons.append('stale_or_future_sample')
        if not -90 <= sample.latitude <= 90: reasons.append('latitude_out_of_range')
        if not -180 <= sample.longitude <= 180: reasons.append('longitude_out_of_range')
        if sample.accuracy_m <= 0: reasons.append('invalid_position_accuracy')
    if sample.source not in ('vehicle_gnss', 'external_gnss'):
        reasons.append('unsupported_or_circular_source')
    for key, value, lower, upper in (
        ('speed', sample.speed_mps, 0, 150),
        ('heading', sample.true_heading_deg, 0, 360),
        ('heading_accuracy', sample.heading_accuracy_deg, 0, 180),
    ):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                  or not math.isfinite(value) or not lower <= value < upper):
            reasons.append('invalid_' + key)
    if (sample.true_heading_deg is None) != (sample.heading_accuracy_deg is None):
        reasons.append('heading_requires_value_and_accuracy')
    return {'ready_for_verified_adapter': not reasons, 'reasons': reasons,
            'sample': sample if not reasons else None,
            'sent': False, 'iphone_consumption_verified': False}

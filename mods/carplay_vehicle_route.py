"""Offline vehicle-speed routing contract, NOT an installed CarPlay transport.

Only accepts already checksum-validated channel-5 frames. No UART/CAN writes,
capability advertisement, location fabrication, or phone-sensor input. A real
adapter must implement and verify the middleware ABI before device integration.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class SpeedSample:
    raw: int
    observed_monotonic: float
    generation: int


def classify_frame(channel, kind, payload):
    """Decode the original app paths, not arbitrary raw vehicle CAN."""
    if channel != 5:
        return None
    if kind == 0x8d and len(payload) == 1 and payload[0] in (0, 1):
        return ('daynight', bool(payload[0]))
    if kind != 0xd0:
        return None
    if len(payload) == 3 and payload[0] == 0x11:
        word=int.from_bytes(payload[1:],'big')
        if 0 < word < 1080:
            return ('steering_word_uncalibrated',word)
        return None
    if len(payload) == 3 and payload[:2] == b'\x43\x55':
        return ('speed_raw', payload[2])
    if len(payload) == 4 and payload[:2] == b'\x43\x5c':
        return ('rpm', int.from_bytes(payload[2:], 'big'))
    if len(payload) == 3 and payload[:2] == b'\x43\x71':
        return ('outside_temperature_c', (payload[2] - 128) * 0.5)
    if len(payload) == 3 and payload[:2] == b'\x43\x70':
        return ('safety3', bool(payload[2]))
    return None


class VehicleSpeedRoute:
    """Single latest sample; session changes discard requests and stale values."""
    def __init__(self):
        self.generation = 0
        self.connected = False
        self.requested_ids = frozenset()
        self.latest = None

    def session_changed(self, *, connected):
        self.generation += 1
        self.connected = bool(connected)
        self.requested_ids = frozenset()
        self.latest = None

    def request(self, ids):
        self.requested_ids = frozenset(ids) if self.connected else frozenset()

    def accept_validated_frame(self, channel, kind, payload, observed_monotonic):
        signal = classify_frame(channel, kind, payload)
        if (self.connected and signal and signal[0] == 'speed_raw'
                and isinstance(observed_monotonic, (int, float))
                and not isinstance(observed_monotonic, bool)
                and math.isfinite(observed_monotonic)
                and (self.latest is None or observed_monotonic > self.latest.observed_monotonic)):
            self.latest = SpeedSample(signal[1], observed_monotonic, self.generation)
        return signal

    def prepare(self, *, now_monotonic, physical_kmh_verified=False,
                direction=None, direction_verified=False,
                request_mapping_verified=False, wifi_adapter_verified=False):
        reasons = []
        if not self.connected:
            reasons.append('disconnected')
        if 4 not in self.requested_ids:
            reasons.append('vehicle_speed_not_requested')
        if not request_mapping_verified:
            reasons.append('request_semantics_unverified')
        if not physical_kmh_verified:
            reasons.append('physical_units_unverified')
        if not direction_verified or direction not in ('forward', 'reverse', 'neutral', 'park'):
            reasons.append('gear_direction_unverified')
        if not wifi_adapter_verified:
            reasons.append('active_wifi_encoder_and_transport_unverified')
        sample = self.latest
        if sample is None:
            reasons.append('no_sample')
        else:
            if sample.generation != self.generation:
                reasons.append('old_session')
            if (isinstance(now_monotonic, bool) or not isinstance(now_monotonic, (int, float))
                    or not math.isfinite(now_monotonic)
                    or not 0 <= now_monotonic - sample.observed_monotonic <= 2):
                reasons.append('stale_or_invalid_time')
        return {'ready_for_verified_adapter': not reasons, 'reasons': reasons,
                'normalized_sample': None if reasons else {
                    'speed_mps': sample.raw / 3.6, 'direction': direction,
                    'observed_monotonic': sample.observed_monotonic,
                    'session_generation': sample.generation},
                'wire_payload': None, 'sent': False, 'iphone_consumption_verified': False}

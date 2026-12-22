"""Decode observed Weber Connect Smart Probe temperature frames."""


def probe_temperature_celsius(payload: bytes | bytearray) -> float | None:
    """Return probe temperature from a known ten-byte notification frame.

    Only the probe-tip field is understood. Other bytes are intentionally ignored.
    """
    if len(payload) != 10:
        return None

    raw = int.from_bytes(payload[6:8], "little", signed=True)
    temperature = raw / 10
    if not -273.15 <= temperature <= 421:
        return None
    return temperature

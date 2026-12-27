"""Decode observed Weber Connect Smart Probe GATT values."""


def battery_percentage(payload: bytes | bytearray) -> int | None:
    """Read the estimated battery percentage from byte 4 of a measurement."""
    if len(payload) != 10 or payload[4] > 100:
        return None
    return payload[4]


def _temperature_celsius(payload: bytes | bytearray, offset: int) -> float | None:
    """Reject depleted-battery readings and validate each temperature separately."""
    # At 0% the probe sends placeholders and Weber Connect shows dashes.
    if len(payload) != 10 or battery_percentage(payload) == 0:
        return None

    raw = int.from_bytes(payload[offset : offset + 2], "little", signed=True)
    temperature = raw / 10
    if not -273.15 <= temperature <= 421:
        return None
    return temperature


def probe_temperature_celsius(payload: bytes | bytearray) -> float | None:
    """Return the metal tip temperature."""
    return _temperature_celsius(payload, 6)


def body_temperature_celsius(payload: bytes | bytearray) -> float | None:
    """Return the temperature inside the round electronics housing."""
    return _temperature_celsius(payload, 8)


def measurement_interval_seconds(payload: bytes | bytearray) -> int | None:
    """Return the fixed sampling interval, if one is configured."""
    if len(payload) != 2:
        return None
    return int.from_bytes(payload, "little") or None


def firmware_revision(payload: bytes | bytearray) -> str | None:
    """Decode a nonempty, printable firmware revision string."""
    try:
        version = payload.rstrip(b"\x00").decode("utf-8").strip()
    except UnicodeDecodeError:
        return None
    return version if version and version.isprintable() else None

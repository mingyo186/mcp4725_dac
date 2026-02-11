# Copyright 2025 The mcp4725_dac Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""MCP4725 I2C Driver - 12-bit single-channel DAC (Microchip)."""


class FakeMCP4725Driver:
    """Fake driver that simulates DAC output without I2C hardware."""

    def __init__(self, **kwargs):
        """Initialize fake driver."""
        self._vref = kwargs.get('vref', 3.3)
        self._raw = 0

    def set_voltage(self, voltage: float):
        """Set the output voltage (fake)."""
        raw = int(voltage / self._vref * 4095.0)
        self._raw = max(0, min(4095, raw))

    def set_raw(self, value: int):
        """Set raw 12-bit DAC value (fake)."""
        self._raw = max(0, min(4095, value))

    def read_voltage(self) -> float:
        """Return the current output voltage."""
        return self._raw * self._vref / 4095.0

    def write_eeprom(self, voltage: float):
        """Write voltage to EEPROM (fake)."""
        self.set_voltage(voltage)

    def close(self):
        """Close fake driver (no-op)."""


class MCP4725Driver:
    """Low-level I2C driver for Microchip MCP4725 12-bit DAC."""

    # ── Write commands ────────────────────────────────────────────
    CMD_FAST_WRITE = 0x00       # Fast mode: 2 bytes
    CMD_WRITE_DAC = 0x40        # Write DAC register: 3 bytes
    CMD_WRITE_DAC_EEPROM = 0x60  # Write DAC + EEPROM: 3 bytes

    def __init__(self, bus: int = 1, address: int = 0x60,
                 vref: float = 3.3):
        """Initialize MCP4725 driver over I2C."""
        from smbus2 import SMBus

        self.address = address
        self.bus = SMBus(bus)
        self._vref = vref
        self._raw = 0

    def set_voltage(self, voltage: float):
        """Set output voltage using fast write mode."""
        clamped = max(0.0, min(self._vref, voltage))
        raw = int(clamped / self._vref * 4095.0)
        self._set_raw_fast(raw)

    def set_raw(self, value: int):
        """Set raw 12-bit DAC value (0-4095) using fast write mode."""
        self._set_raw_fast(max(0, min(4095, value)))

    def read_voltage(self) -> float:
        """Read back current DAC output voltage."""
        buf = self.bus.read_i2c_block_data(self.address, 0x00, 3)
        # Bytes 1-2 contain the 12-bit DAC value
        raw = ((buf[1] << 4) | (buf[2] >> 4)) & 0x0FFF
        self._raw = raw
        return raw * self._vref / 4095.0

    def write_eeprom(self, voltage: float):
        """Write voltage to both DAC register and EEPROM."""
        clamped = max(0.0, min(self._vref, voltage))
        raw = int(clamped / self._vref * 4095.0)
        raw = max(0, min(4095, raw))
        # CMD_WRITE_DAC_EEPROM + 12-bit value
        byte1 = self.CMD_WRITE_DAC_EEPROM | ((raw >> 8) & 0x0F)
        byte2 = raw & 0xFF
        self.bus.write_i2c_block_data(self.address, byte1, [byte2])
        self._raw = raw

    def _set_raw_fast(self, raw: int):
        """Fast write mode: 2 bytes total."""
        # Fast mode: upper nibble = 0x0 (fast write), then 12-bit data
        byte0 = (raw >> 8) & 0x0F
        byte1 = raw & 0xFF
        self.bus.write_i2c_block_data(self.address, byte0, [byte1])
        self._raw = raw

    def close(self):
        """Close the I2C bus connection."""
        self.bus.close()

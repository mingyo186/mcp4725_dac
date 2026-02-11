#!/usr/bin/env python3
# Copyright 2025 The mcp4725_dac Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""ROS2 node for MCP4725 DAC — subscribes to voltage commands, publishes feedback."""

from mcp4725_dac.mcp4725_driver import FakeMCP4725Driver
from mcp4725_dac.mcp4725_driver import MCP4725Driver
from rcl_interfaces.msg import SetParametersResult
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32
from std_srvs.srv import Trigger


class MCP4725DacNode(Node):
    """ROS2 node for MCP4725 12-bit DAC."""

    def __init__(self):
        """Initialize MCP4725 DAC node."""
        super().__init__('mcp4725_dac_node')

        # ── Declare parameters ────────────────────────────────────
        self.declare_parameter('fake_mode', True)
        self.declare_parameter('i2c_bus', 1)
        self.declare_parameter('device_address', 0x60)
        self.declare_parameter('vref', 3.3)
        self.declare_parameter('publish_rate', 10.0)
        self.declare_parameter('initial_voltage', 0.0)

        # ── Read parameters ───────────────────────────────────────
        self.fake_mode = self.get_parameter('fake_mode').value
        self.bus_num = self.get_parameter('i2c_bus').value
        self.address = self.get_parameter('device_address').value
        self.vref = self.get_parameter('vref').value
        rate = self.get_parameter('publish_rate').value
        self.initial_voltage = self.get_parameter('initial_voltage').value

        # ── Voltage bias (set by calibration) ─────────────────────
        self.voltage_bias = 0.0

        # ── Initialise driver ─────────────────────────────────────
        self._init_driver()

        # Set initial voltage
        self.driver.set_voltage(self.initial_voltage)

        # ── Publisher (feedback) ──────────────────────────────────
        self.pub = self.create_publisher(Float32, 'dac/output', 10)
        self.timer = self.create_timer(1.0 / rate, self._timer_cb)

        # ── Subscriber (command) ──────────────────────────────────
        self.create_subscription(Float32, 'dac/command', self._command_cb, 10)

        self.get_logger().info(
            f'DAC feedback on "dac/output" @ {rate} Hz, '
            f'commands on "dac/command"')

        # ── Services ──────────────────────────────────────────────
        self.create_service(Trigger, 'dac/calibrate', self._calibrate_cb)
        self.create_service(Trigger, 'dac/reset', self._reset_cb)
        self.get_logger().info('Services: "dac/calibrate", "dac/reset"')

        # ── Parameter change callback ─────────────────────────────
        self.add_on_set_parameters_callback(self._on_param_change)

    # ── Driver init helper ───────────────────────────────────────
    def _init_driver(self):
        """Initialize the MCP4725 driver based on fake_mode setting."""
        if self.fake_mode:
            self.driver = FakeMCP4725Driver(vref=self.vref)
            self.get_logger().info(
                'FAKE MODE enabled — simulating DAC output')
        else:
            try:
                self.driver = MCP4725Driver(
                    bus=self.bus_num, address=self.address,
                    vref=self.vref)
                self.get_logger().info(
                    f'MCP4725 initialised  bus={self.bus_num}  '
                    f'addr=0x{self.address:02X}  Vref={self.vref}V')
            except Exception as e:
                self.get_logger().fatal(f'Failed to open MCP4725: {e}')
                raise

    # ── Timer callback (publish feedback) ────────────────────────
    def _timer_cb(self):
        """Publish current DAC output voltage."""
        try:
            voltage = self.driver.read_voltage()
        except Exception as e:
            self.get_logger().warn(
                f'I2C read error: {e}', throttle_duration_sec=2.0)
            return

        msg = Float32()
        msg.data = voltage - self.voltage_bias
        self.pub.publish(msg)

    # ── Command callback (set voltage) ───────────────────────────
    def _command_cb(self, msg):
        """Set DAC output voltage from command topic."""
        voltage = msg.data + self.voltage_bias
        try:
            self.driver.set_voltage(voltage)
        except Exception as e:
            self.get_logger().warn(
                f'I2C write error: {e}', throttle_duration_sec=2.0)

    # ── Service: /dac/calibrate ──────────────────────────────────
    def _calibrate_cb(self, request, response):
        """Handle calibrate service — measure offset at 0V output."""
        if self.fake_mode:
            response.success = True
            response.message = 'Calibration complete (fake)'
            self.get_logger().info('Calibration requested in fake mode — skipped')
            return response

        self.get_logger().info('Calibrating DAC — measuring offset...')
        self.driver.set_voltage(0.0)
        try:
            measured = self.driver.read_voltage()
            self.voltage_bias = measured
        except Exception:
            self.voltage_bias = 0.0

        response.success = True
        response.message = f'Calibration complete — bias={self.voltage_bias:.6f}V'
        self.get_logger().info(response.message)
        return response

    # ── Service: /dac/reset ──────────────────────────────────────
    def _reset_cb(self, request, response):
        """Handle reset service — clear bias and set output to 0V."""
        self.voltage_bias = 0.0
        self.driver.close()
        self._init_driver()
        self.driver.set_voltage(0.0)

        response.success = True
        response.message = 'Sensor reset complete'
        self.get_logger().info(response.message)
        return response

    # ── Runtime parameter change ─────────────────────────────────
    def _on_param_change(self, params):
        """Handle runtime parameter changes for publish_rate."""
        for param in params:
            if param.name == 'publish_rate':
                new_rate = param.value
                if new_rate <= 0.0:
                    return SetParametersResult(
                        successful=False,
                        reason='publish_rate must be > 0')
                self.timer.cancel()
                self.timer = self.create_timer(1.0 / new_rate, self._timer_cb)
                self.get_logger().info(f'publish_rate changed to {new_rate} Hz')
        return SetParametersResult(successful=True)


def main(args=None):
    """Entry point for the MCP4725 DAC node."""
    rclpy.init(args=args)
    node = MCP4725DacNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.driver.close()
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == '__main__':
    main()

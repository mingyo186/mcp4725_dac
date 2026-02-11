# Copyright 2025 The mcp4725_dac Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""Launch file for mcp4725_dac package."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Generate launch description for MCP4725 DAC node."""
    pkg_dir = get_package_share_directory('mcp4725_dac')
    default_params = os.path.join(pkg_dir, 'config', 'mcp4725_params.yaml')

    return LaunchDescription([
        # ── Launch arguments (override on CLI) ────────
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='Full path to the parameter YAML file',
        ),

        # ── MCP4725 DAC Node ─────────────────────────
        Node(
            package='mcp4725_dac',
            executable='mcp4725_node.py',
            name='mcp4725_dac_node',
            output='screen',
            parameters=[LaunchConfiguration('params_file')],
        ),
    ])

# Copyright (c) 2022 PAL Robotics S.L. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from dataclasses import dataclass
import os
from os import environ, pathsep

from ament_index_python.packages import get_package_prefix
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, SetEnvironmentVariable
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from launch_pal.actions import CheckPublicSim
from launch_pal.arg_utils import LaunchArgumentsBase
from launch_pal.include_utils import include_scoped_launch_py_description
from launch_pal.robot_arguments import CommonArgs


@dataclass(frozen=True)
class LaunchArguments(LaunchArgumentsBase):
    base_type: DeclareLaunchArgument = DeclareLaunchArgument(
        'base_type', default_value='omni_base',
        description='TIAGo mobile base type'
    )
    arm_type: DeclareLaunchArgument = DeclareLaunchArgument(
        'arm_type', default_value='tiago-arm',
        description='TIAGo arm configuration'
    )
    arm_motor_model: DeclareLaunchArgument = DeclareLaunchArgument(
        'arm_motor_model', default_value='parker',
        description='TIAGo arm motor model'
    )
    end_effector: DeclareLaunchArgument = DeclareLaunchArgument(
        'end_effector', default_value='no-end-effector',
        description='TIAGo end effector'
    )
    ft_sensor: DeclareLaunchArgument = DeclareLaunchArgument(
        'ft_sensor', default_value='no-ft-sensor',
        description='Force torque sensor model'
    )
    wrist_model: DeclareLaunchArgument = DeclareLaunchArgument(
        'wrist_model', default_value='wrist-2017',
        description='TIAGo wrist model'
    )
    camera_model: DeclareLaunchArgument = DeclareLaunchArgument(
        'camera_model', default_value='orbbec-astra',
        description='TIAGo camera model'
    )
    laser_model: DeclareLaunchArgument = DeclareLaunchArgument(
        'laser_model', default_value='sick-571',
        description='TIAGo laser model'
    )
    has_screen: DeclareLaunchArgument = DeclareLaunchArgument(
        'has_screen', default_value='False',
        description='Whether the TIAGo torso has the front screen enabled'
    )
    navigation: DeclareLaunchArgument = DeclareLaunchArgument(
        'navigation', default_value='False',
        description='Whether to launch Nav2 for the robot'
    )
    slam: DeclareLaunchArgument = DeclareLaunchArgument(
        'slam', default_value='False',
        description='Whether to launch SLAM instead of localization'
    )
    nav_params_file: DeclareLaunchArgument = DeclareLaunchArgument(
        'nav_params_file',
        default_value=PathJoinSubstitution([
            FindPackageShare('hunav_gazebo_wrapper'),
            'launch',
            'tiago_params',
            'tiago_nav_public_sim.yaml',
        ]),
        description='Path to the Nav2 parameter file for the TIAGo omni-base setup'
    )
    gazebo_version: DeclareLaunchArgument = CommonArgs.gazebo_version
    is_public_sim: DeclareLaunchArgument = CommonArgs.is_public_sim
    world_name: DeclareLaunchArgument = CommonArgs.world_name
    advanced_navigation: DeclareLaunchArgument = CommonArgs.advanced_navigation
    x: DeclareLaunchArgument = CommonArgs.x
    y: DeclareLaunchArgument = CommonArgs.y
    yaw: DeclareLaunchArgument = CommonArgs.yaw


def generate_launch_description():
    ld = LaunchDescription()
    launch_arguments = LaunchArguments()
    launch_arguments.add_to_launch_description(ld)
    declare_actions(ld, launch_arguments)
    return ld


def declare_actions(launch_description: LaunchDescription, launch_args: LaunchArguments):
    launch_description.add_action(CheckPublicSim())

    model_path = get_model_paths(['tiago_description', 'omni_base_description'])
    resource_path = model_path
    if 'GAZEBO_RESOURCE_PATH' in environ:
        resource_path += pathsep + environ['GAZEBO_RESOURCE_PATH']

    launch_description.add_action(SetEnvironmentVariable('GAZEBO_MODEL_PATH', model_path))
    launch_description.add_action(SetEnvironmentVariable('GAZEBO_RESOURCE_PATH', resource_path))

    nav_launch = PathJoinSubstitution([
        FindPackageShare('nav2_bringup'),
        'launch',
        'navigation_launch.py'
    ])
    nav2_bringup_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([nav_launch]),
        launch_arguments={
            'params_file': LaunchConfiguration('nav_params_file'),
            'use_sim_time': 'True',
        }.items(),
        condition=IfCondition(LaunchConfiguration('navigation'))
    )

    slam_launch = PathJoinSubstitution([
        FindPackageShare('nav2_bringup'),
        'launch',
        'slam_launch.py'
    ])
    slam_bringup_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([slam_launch]),
        launch_arguments={
            'params_file': LaunchConfiguration('nav_params_file'),
            'use_sim_time': 'True',
        }.items(),
        condition=IfCondition(LaunchConfiguration('slam')),
    )

    loc_launch = PathJoinSubstitution([
        FindPackageShare('nav2_bringup'),
        'launch',
        'localization_launch.py'
    ])
    loc_bringup_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([loc_launch]),
        launch_arguments={
            'params_file': LaunchConfiguration('nav_params_file'),
            'map': LaunchConfiguration('world_name'),
            'use_sim_time': 'True',
        }.items(),
        condition=IfCondition(LaunchConfiguration('navigation')),
    )

    default_controllers = include_scoped_launch_py_description(
        pkg_name='tiago_controller_configuration',
        paths=['launch', 'default_controllers.launch.py'],
        launch_arguments={
            'base_type': launch_args.base_type,
            'arm_type': launch_args.arm_type,
            'arm_motor_model': launch_args.arm_motor_model,
            'end_effector': launch_args.end_effector,
            'ft_sensor': launch_args.ft_sensor,
            'use_sim_time': 'True',
            'is_public_sim': launch_args.is_public_sim,
        }
    )

    twist_mux = include_scoped_launch_py_description(
        pkg_name='tiago_bringup',
        paths=['launch', 'twist_mux.launch.py'],
        launch_arguments={
            'base_type': launch_args.base_type,
            'use_sim_time': 'True',
        }
    )

    robot_state_publisher = include_scoped_launch_py_description(
        pkg_name='tiago_description',
        paths=['launch', 'robot_state_publisher.launch.py'],
        launch_arguments={
            'arm_type': launch_args.arm_type,
            'end_effector': launch_args.end_effector,
            'ft_sensor': launch_args.ft_sensor,
            'wrist_model': launch_args.wrist_model,
            'laser_model': launch_args.laser_model,
            'camera_model': launch_args.camera_model,
            'base_type': launch_args.base_type,
            'has_screen': launch_args.has_screen,
            'use_sim_time': 'True',
            'is_public_sim': launch_args.is_public_sim,
        }
    )

    robot_spawn = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-topic', 'robot_description',
            '-entity', 'tiago',
            '-timeout', '120',
            '-x', LaunchConfiguration('x'),
            '-y', LaunchConfiguration('y'),
            '-z', '0.15',
            '-Y', LaunchConfiguration('yaw'),
        ],
        output='screen',
    )

    launch_description.add_action(nav2_bringup_launch)
    launch_description.add_action(loc_bringup_launch)
    launch_description.add_action(slam_bringup_launch)
    launch_description.add_action(default_controllers)
    launch_description.add_action(twist_mux)
    launch_description.add_action(robot_state_publisher)
    launch_description.add_action(robot_spawn)


def get_model_paths(packages_names):
    model_paths = ''
    for package_name in packages_names:
        if model_paths:
            model_paths += pathsep

        package_path = get_package_prefix(package_name)
        model_paths += os.path.join(package_path, 'share')

    if 'GAZEBO_MODEL_PATH' in environ:
        model_paths += pathsep + environ['GAZEBO_MODEL_PATH']

    return model_paths

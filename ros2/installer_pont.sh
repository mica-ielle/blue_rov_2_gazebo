#!/bin/bash
# Installe le pont Unity <-> ROS 2 <-> Gazebo (a lancer une fois dans Ubuntu)
set -e
echo "=== 1/3 Pont ROS 2 <-> Gazebo (apt, mot de passe sudo) ==="
sudo apt-get update
sudo apt-get install -y ros-lyrical-ros-gz-bridge ros-lyrical-ros-gz-interfaces

echo "=== 2/3 Telechargement de ROS-TCP-Endpoint (Unity Technologies, GitHub) ==="
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
[ -d ROS-TCP-Endpoint ] || git clone -b main-ros2 --depth 1 https://github.com/Unity-Technologies/ROS-TCP-Endpoint.git

echo "=== 3/3 Compilation ==="
cd ~/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build --packages-select ros_tcp_endpoint
echo "=== Termine. Tu peux revenir dans Claude. ==="

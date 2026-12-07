#!/bin/bash
# Lance : l'arbitre des propulseurs, le pont Gazebo <-> ROS 2 et le serveur Unity (port 10000).
# Gazebo doit deja tourner. Unity et la fenetre de pilotage Gazebo peuvent piloter ensemble :
# le clavier a la priorite quand on s'en sert, sinon Unity.
ICI="$(cd "$(dirname "$0")" && pwd)"
export GZ_PARTITION=victor
source /opt/ros/lyrical/setup.bash
source ~/ros2_ws/install/setup.bash
MAMBA_ROOT_PREFIX=$HOME/gazebo_test $HOME/gazebo_test/dl/micromamba run -n gz \
  python -u "$ICI/../scripts/arbitre.py" &
ARBITRE=$!
ros2 run ros_gz_bridge parameter_bridge --ros-args -p config_file:="$ICI/bridge.yaml" &
PONT=$!
trap "kill $PONT $ARBITRE 2>/dev/null; pkill -f '[s]cripts/arbitre.py'" EXIT
echo "Unity : ROS IP = 127.0.0.1 ou l'adresse Wi-Fi de ce PC, port 10000, protocole ROS2"
# Si le serveur Unity s'arrete, il redemarre seul (Ctrl+C pour tout arreter)
trap "kill $PONT $ARBITRE 2>/dev/null; pkill -f '[s]cripts/arbitre.py'; exit" INT TERM
while true; do
  ros2 run ros_tcp_endpoint default_server_endpoint --ros-args -p ROS_IP:=0.0.0.0 -p ROS_TCP_PORT:=10000
  echo "Serveur Unity arrete, redemarrage dans 2 s..."; sleep 2
done

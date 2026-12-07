#!/bin/bash
# Fenetre 3D de Gazebo sous surveillance : elle grossit en memoire avec le temps (12 Go en 1 h 45).
# Au-dela de LIMITE_MO, elle est fermee puis rouverte (coupure de quelques secondes ;
# la simulation, le pont et le pilotage continuent). Si tu fermes la fenetre toi-meme, la surveillance s'arrete.
LIMITE_MO=${LIMITE_MO:-6000}
while true; do
  bash "$HOME/gazebo_test/v_gui.sh" &
  # Camera qui suit le robot, une fois la fenetre chargee
  ( sleep 15; MAMBA_ROOT_PREFIX=$HOME/gazebo_test GZ_PARTITION=victor \
      $HOME/gazebo_test/dl/micromamba run -n gz bash $HOME/gazebo_test/w/ROV_Victor/suivre.sh >/dev/null 2>&1
    # La fenetre s'ouvre parfois hors de l'ecran : on la ramene
    W=$(DISPLAY=:0 xwininfo -root -tree | awk '/"Gazebo Sim": \(/ {print $1; exit}')
    [ -n "$W" ] && DISPLAY=:0 python3 $HOME/gazebo_test/deplacer_fenetre.py "$W" >/dev/null 2>&1 ) &
  sleep 5
  while true; do
    PID=$(pgrep -f '^gz sim -g' | head -1)
    if [ -z "$PID" ]; then echo "$(date +%H:%M:%S) fenetre 3D fermee : fin de la surveillance"; exit 0; fi
    MO=$(( $(ps -o rss= -p "$PID" 2>/dev/null || echo 0) / 1024 ))
    if [ "$MO" -gt "$LIMITE_MO" ]; then
      echo "$(date +%H:%M:%S) fenetre 3D a $MO Mo (> $LIMITE_MO) : redemarrage"
      kill "$PID"; sleep 3; kill -9 "$PID" 2>/dev/null; wait
      break
    fi
    sleep 20
  done
done

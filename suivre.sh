#!/usr/bin/env bash
# La camera 3D suit le robot (a lancer quand la fenetre est ouverte).
gz service -s /gui/follow --reqtype gz.msgs.StringMsg --reptype gz.msgs.Boolean --timeout 3000 --req 'data: "bluerov2"'
gz service -s /gui/follow/offset --reqtype gz.msgs.Vector3d --reptype gz.msgs.Boolean --timeout 3000 --req 'x: -1.6, y: 0, z: 0.5'
# Suivi plus reactif (0.01 par defaut : la camera traine loin derriere).
for _ in 1 2; do
  gz topic -t /gui/track -m gz.msgs.CameraTrack -p 'track_mode: FOLLOW, follow_target: {name: "bluerov2"}, follow_offset: {x: -1.6, y: 0, z: 0.5}, follow_pgain: 0.15, track_pgain: 0.15'
  sleep 1
done

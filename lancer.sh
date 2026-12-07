#!/usr/bin/env bash
# Lance le monde. Options supplementaires transmises a gz sim, par exemple : ./lancer.sh -s
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export GZ_SIM_RESOURCE_PATH="$D/models:$D/worlds${GZ_SIM_RESOURCE_PATH:+:$GZ_SIM_RESOURCE_PATH}"
command -v gz >/dev/null || { echo "Gazebo (commande gz) est introuvable : voir LISEZMOI.md"; exit 1; }
exec gz sim -r "$D/worlds/parc_eolien.sdf" "$@"

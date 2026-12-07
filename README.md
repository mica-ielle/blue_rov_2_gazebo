# ROV_Victor : BlueROV2 dans un parc éolien en mer (Gazebo, Linux)

Prévu pour **Gazebo Harmonic** (`gz sim` 8), par exemple sous Ubuntu 22.04 ou 24.04.
Testé avec gz sim 8.10.0 sous WSL, en rendu logiciel puis avec une carte NVIDIA.
Ce n'est pas compatible avec l'ancien Gazebo Classic (commande `gazebo`, version 11).

## 1. Installer Gazebo Harmonic
Suivre https://gazebosim.org/docs/harmonic/install_ubuntu/ puis, si besoin, pour le pilotage :

    sudo apt install python3-gz-transport13 python3-gz-msgs10 python3-tk

Vérifier avec `gz sim --versions`.

## 2. Lancer
Dans le dossier ROV_Victor :

    chmod +x lancer.sh suivre.sh scripts/*.py
    ./lancer.sh

Le robot démarre à 13,5 m de profondeur, devant le monopieu de l'éolienne 2.

## 3. Piloter
Dans un deuxième terminal :

    python3 scripts/piloter_fenetre.py            # clavier AZERTY
    python3 scripts/piloter_fenetre.py --qwerty   # clavier QWERTY

Une petite fenêtre s'ouvre : cliquer dessus et la garder au premier plan. Plusieurs touches
peuvent être tenues ensemble. Ouvrir le pilotage juste après Gazebo : sans lui, le robot remonte.

Secours dans un terminal, moins précis (une seule touche à la fois) : `python3 scripts/piloter.py`.

| AZERTY | QWERTY | Action |
|---|---|---|
| Z / S | W / S | Avancer / reculer |
| Q / D | A / D | Gauche / droite |
| E / A | E / Q | Monter / descendre |
| flèches gauche / droite | idem | Tourner |
| flèches haut / bas | idem | Vitesse max de 10 à 100 % (pas de 10 %) |
| 1 à 4 | idem | Vitesse 25 / 50 / 75 / 100 % |
| Page haut / bas | idem | Câble disponible de 15 à 200 m (pas de 10 m) |
| P | idem | Pilotage assisté : le robot tient sa distance au pieu le plus proche (moins de 12 m), face à lui |
| B | idem | Retour automatique au pied de la rampe du navire, en remontant |
| R | idem | Remettre le robot au départ |
| J | idem | Commencer / arrêter l'enregistrement des mesures |
| V | idem | Vue : derrière le robot / depuis la passerelle du navire / vue large |
| H / G | idem | Maintien de profondeur / de cap |
| K | idem | Courant marin |
| Espace | idem | Arrêt, et reprendre la main (assisté ou retour) |
| X | idem | Quitter |

En pilotage assisté (P) : Z / S rapprochent ou éloignent la consigne (de 1 à 8 m de la surface du pieu),
Q / D font tourner le robot autour du pieu, E / A changent la profondeur.
Pendant le retour (B), une touche de déplacement ou Espace rend la main.

La vue 3D suit le robot dès l'ouverture de la fenêtre (sinon : `./suivre.sh`).

## Navire, câble et mesures (comme la version Unity)
- **Navire de soutien** à la surface, derrière le robot : passerelle, conteneur de pilotage, treuil,
  portique arrière et rampe de mise à l'eau avec chariot (`models/navire`).
- **Câble (ombilical)** dessiné en jaune du portique au robot. Il se déroule tout seul, le treuil
  récupère le mou, il suit le courant, se pose sur le fond et contourne les pieux. Au bout du câble,
  le robot est retenu (indiqué « BOUT DE CABLE » avec la tension).
- **Mesures** (J) : fichier `mesures/rov_gazebo_AAAAMMJJ_HHMMSS.csv`, 10 lignes par seconde :
  temps, mode (manuel / assiste / retour), position, profondeur, cap, vitesse, distance au pieu,
  consigne, écart, courant, câble déroulé, longueur disponible, tension.

## Si c'est lent
Vérifier que la carte graphique est utilisée : dans `~/.gz/rendering/ogre2.log`, la ligne
`GL_RENDERER` ne doit pas indiquer `llvmpipe`. Sous WSL avec une carte NVIDIA, avant `./lancer.sh` :

    export GALLIUM_DRIVER=d3d12 LD_LIBRARY_PATH=/usr/lib/wsl/lib MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA

## Topics utiles
- Caméra : `bluerov2/camera`
- Centrale inertielle : `bluerov2/imu`
- Position et vitesse : `/model/bluerov2/odometry`
- Propulseurs : `/model/bluerov2/joint/thruster1_joint/cmd_thrust` (1 à 6, newtons, +/-32)
- Courant : `/ocean_current`

Avec ROS 2, ces topics peuvent être reliés par `ros_gz_bridge` (non fourni).

## Différences avec la version Unity
- La surface de la mer est figée : ni vagues animées, ni reflets de lumière au fond.
- Pas de brouillard sous-marin : l'eau paraît plus claire.
- La traction du câble et le pilotage assisté passent par les propulseurs du robot (calcul dans
  `scripts/`), pas par une force physique de Gazebo : le câble n'existe que si la fenêtre de pilotage est ouverte.
- Le câble est simulé par le script (50 points) ; il ne pousse pas le robot et ne s'accroche pas aux rochers.
- Pas de vie marine ni de poste de surface animé (opérateur, écrans) comme dans Unity.
- Les petits rochers et câbles du fond n'arrêtent pas le robot.
- Les coefficients hydrodynamiques sont approximatifs.

Crédits et licence du modèle 3D du robot : voir CREDITS.txt.

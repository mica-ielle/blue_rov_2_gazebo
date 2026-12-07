# Piloter le BlueROV2 de Gazebo depuis Unity (ROS 2 Lyrical)

## Principe : un seul robot, deux postes de pilotage
- **Gazebo calcule la physique** ; Unity affiche le robot à la position Gazebo
  (script `SuiviGazebo.cs` sur le robot Unity, qui lit `/bluerov2/pose_gt`).
- **Unity et la fenêtre de pilotage Gazebo peuvent piloter** : `scripts/arbitre.py` est le seul à
  envoyer les poussées aux propulseurs. Il choisit :
  1. le clavier Gazebo pendant qu'une touche de déplacement est tenue (ou P / B actif), et 1 s après ;
  2. sinon Unity, s'il envoie des poussées non nulles ;
  3. sinon la fenêtre Gazebo, qui tient la profondeur et le cap ;
  4. sinon Unity (même à zéro).
  Le pilote en cours est affiché dans la fenêtre Gazebo et publié sur `/commande/pilote`.
  Quand Unity pilote, la fenêtre suit la profondeur et le cap du robot : reprise sans à-coup.

## Lancer (dans Ubuntu)
1. Gazebo : `bash ~/gazebo_test/v_serveur.sh` (sans fenêtre 3D) ; fenêtre 3D en plus : `bash ~/gazebo_test/v_gui.sh`.
2. Arbitre + ponts :

       bash /mnt/c/Users/danie/Desktop/PPE/ROV_Victor/ros2/lancer_pont_unity.sh

   Le serveur Unity redémarre seul s'il s'arrête. Il a été corrigé le 03/12/2026
   (`~/ros2_ws/.../ros_tcp_endpoint/server.py`, original en `.orig`) : il plantait quand Unity
   déclarait deux fois le même éditeur (`cmd_thruster1-6`). À refaire si ROS-TCP-Endpoint est réinstallé.
3. Fenêtre de pilotage Gazebo (facultative, mode partagé automatique) : `bash ~/gazebo_test/v_fen.sh`.

## Unity : afficher le robot à la position Gazebo
Mettre `SuiviGazebo.cs` sur le robot. Régler `origineGazebo` (position Unity du point 0,0,0 de
Gazebo) et `rotationMonde` pour que les éoliennes des deux scènes coïncident. Repère Gazebo :
pieux à (-60,-150), (-60,0), (-60,150), (110,-150), (110,0), (110,150), rayon 2,7 m.
Le Rigidbody du robot passe en cinématique : Unity n'a plus sa propre physique pour lui.

La fenêtre 3D de Gazebo grossit en mémoire avec le temps (12,8 Go après 1 h 45 le 02/12/2026).
Lancer plutôt `bash ~/gazebo_test/v_gui_surveille.sh` (copie dans `ros2/`) : au-delà de 6 Go
(`LIMITE_MO`), la fenêtre est fermée puis rouverte ; la simulation, le pont et le pilotage continuent.

## Unity
- Paquet : *Window > Package Manager > + > Add package from git URL* :
  `https://github.com/Unity-Technologies/ROS-TCP-Connector.git?path=/com.unity.robotics.ros-tcp-connector`
- *Robotics > ROS Settings* : Protocol **ROS2**, port **10000**, ROS IP :
  - Unity sur ce PC : **127.0.0.1** ;
  - Unity sur une autre machine : **l'adresse Wi-Fi de ce PC** (`ipconfig`, carte Wi-Fi ;
    10.242.90.92 le 02/12/2026). Les deux machines doivent être sur le même réseau.

## Réglages Windows faits le 02/12/2026 (administrateur)
- Redirection : port 10000 de Windows -> adresse de WSL, port 10000. **Après un redémarrage du PC ou
  de WSL, relancer `ouvrir_port_unity.ps1`** (clic droit > Exécuter avec PowerShell) : l'adresse de
  WSL change. Ne pas rediriger vers 127.0.0.1 : la redirection reboucle sur elle-même quand le
  relais de WSL tombe (panne du 02/12/2026).
- Pare-feu : règle entrante « ROS TCP Endpoint Unity 10000 » (TCP 10000).
- Pour tout retirer : `netsh interface portproxy delete v4tov4 listenaddress=0.0.0.0 listenport=10000`
  et `Remove-NetFirewallRule -DisplayName 'ROS TCP Endpoint Unity 10000'`.
- Le mode réseau « miroir » de WSL a été essayé puis retiré : ROS 2 y fonctionnait mal.

**Sans commande d'Unity, le robot remonte doucement** (pas de maintien de profondeur : c'est la
fenêtre de pilotage Gazebo qui le faisait). Unity doit envoyer la poussée verticale (propulseurs 5 et 6).

## Topics
| Topic | Type | Sens | Remarque |
|---|---|---|---|
| `/bluerov2/cmd_thruster1` … `6` | `std_msgs/Float64` | Unity → Gazebo | poussée en N, ±32 ; 1-4 horizontaux à 45°, 5-6 verticaux |
| `/bluerov2/odom` | `nav_msgs/Odometry` | Gazebo → Unity | position, orientation, vitesses |
| `/bluerov2/imu` | `sensor_msgs/Imu` | Gazebo → Unity | environ 50 Hz |
| `/bluerov2/image` | `sensor_msgs/Image` | Gazebo → Unity | 640 px de large |
| `/bluerov2/camera_info` | `sensor_msgs/CameraInfo` | Gazebo → Unity | |
| `/ocean_current` | `geometry_msgs/Vector3` | Unity → Gazebo | courant en m/s |
| `/clock` | `rosgraph_msgs/Clock` | Gazebo → Unity | temps simulé |
| `/bluerov2/pose_gt` | `geometry_msgs/PoseArray` | Gazebo → Unity | position exacte du robot (repère `world`) |
| `/tf` | `tf2_msgs/TFMessage` | Gazebo → Unity | `world` → `base_link` |

Non fournis par cette simulation : `joint_states`, `tf_static`, `robot_description`,
`sonar`, `sonar/points`, `cmd_tilt` (pas de sonar ni de caméra orientable dans le modèle).

Repères : Gazebo est en ENU (z vers le haut), Unity en y vers le haut ;
`Unity.Robotics.ROSTCPConnector.ROSGeometry` (`.From<FLU>()`, `.To<FLU>()`) fait la conversion.

## Exemple C#
```csharp
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Std;
using RosMessageTypes.Nav;

public class PiloteGazebo : MonoBehaviour
{
    ROSConnection ros;
    const float MAX = 32f;

    void Start()
    {
        ros = ROSConnection.GetOrCreateInstance();
        for (int i = 1; i <= 6; i++)
            ros.RegisterPublisher<Float64Msg>($"/bluerov2/cmd_thruster{i}");
        ros.Subscribe<OdometryMsg>("/bluerov2/odom", m =>
            Debug.Log($"ROV x={m.pose.pose.position.x:F2} y={m.pose.pose.position.y:F2} z={m.pose.pose.position.z:F2}"));
    }

    void Update()
    {
        float monter = (Input.GetKey(KeyCode.E) ? 1 : 0) - (Input.GetKey(KeyCode.A) ? 1 : 0);
        Envoyer(5, monter * 0.5f * MAX);
        Envoyer(6, monter * 0.5f * MAX);
    }

    void Envoyer(int i, float n) => ros.Publish($"/bluerov2/cmd_thruster{i}", new Float64Msg(n));
}
```
Le mélange des 4 propulseurs horizontaux (avancer, glisser, tourner) est le même que dans
`scripts/commande.py` (fonction `calculer`).

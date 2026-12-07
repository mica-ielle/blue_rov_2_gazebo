// A mettre sur le robot (BlueROV2) dans la scene Unity.
// Gazebo calcule la physique : ce script place le robot Unity exactement a la position Gazebo.
// Le pilotage (clavier Unity, manette...) envoie seulement les poussees sur /bluerov2/cmd_thruster1..6.
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using Unity.Robotics.ROSTCPConnector.ROSGeometry;
using RosMessageTypes.Geometry;

public class SuiviGazebo : MonoBehaviour
{
    [Tooltip("Position dans la scene Unity du point (0,0,0) du monde Gazebo")]
    public Vector3 origineGazebo = Vector3.zero;
    [Tooltip("Rotation (autour de l'axe vertical) entre le monde Gazebo et la scene Unity, en degres")]
    public float rotationMonde = 0f;
    [Tooltip("Lissage de l'affichage (0 = aucun)")]
    [Range(0f, 0.95f)] public float lissage = 0.5f;

    Vector3 cible;
    Quaternion cibleRot;
    bool recu;

    void Start()
    {
        // Le robot ne doit plus avoir sa propre physique dans Unity
        var rb = GetComponent<Rigidbody>();
        if (rb != null) { rb.isKinematic = true; rb.useGravity = false; }

        ROSConnection.GetOrCreateInstance().Subscribe<PoseArrayMsg>("/bluerov2/pose_gt", Recevoir);
    }

    void Recevoir(PoseArrayMsg m)
    {
        if (m.poses.Length == 0) return;
        var p = m.poses[0];
        // Gazebo (x avant/est, y gauche/nord, z haut) -> Unity (x droite, y haut, z avant)
        Quaternion monde = Quaternion.Euler(0f, rotationMonde, 0f);
        cible = origineGazebo + monde * p.position.From<FLU>();
        cibleRot = monde * p.orientation.From<FLU>();
        recu = true;
    }

    void Update()
    {
        if (!recu) return;
        float k = 1f - lissage;
        transform.position = Vector3.Lerp(transform.position, cible, k);
        transform.rotation = Quaternion.Slerp(transform.rotation, cibleRot, k);
    }
}

"""Reperes du parc eolien et du navire, et hauteur du fond (sans dependance a Gazebo)."""
import math
import os

RAYON_PIEU = 2.7
PIEUX = [(-60.0, -150.0), (-60.0, 0.0), (-60.0, 150.0), (110.0, -150.0), (110.0, 0.0), (110.0, 150.0)]

# Navire (models/navire) : centre a (-60, -32), arriere tourne vers le robot.
POULIE = (-60.0, -19.5, 7.6)            # le cable part du portique arriere
ARRIVEE = (-60.0, -11.0, -2.0)          # point de recuperation, au pied de la rampe
CAP_ARRIVEE = -math.pi / 2              # face au navire
DEPART = (-60.0, -6.5, -13.4987, math.pi / 2)


def pieu_proche(x, y):
    """Centre du pieu le plus proche et distance a sa surface."""
    cx, cy = min(PIEUX, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)
    return cx, cy, math.hypot(cx - x, cy - y) - RAYON_PIEU


class Fond:
    """Hauteur du fond lue dans le maillage fond.obj (grille reguliere)."""

    def __init__(self, chemin=None):
        chemin = chemin or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'parc_eolien',
                                        'meshes', 'fond.obj')
        self.h = {}
        self.pas, self.min = 1.0, -300.0
        try:
            sommets = []
            with open(chemin) as f:
                for ligne in f:
                    if ligne.startswith('v '):
                        _, x, y, z = ligne.split()[:4]
                        sommets.append((float(x), float(y), float(z)))
            xs = sorted({round(s[0], 3) for s in sommets})
            self.min, self.pas = xs[0], (xs[-1] - xs[0]) / (len(xs) - 1)
            for x, y, z in sommets:
                self.h[(round((x - self.min) / self.pas), round((y - self.min) / self.pas))] = z
        except (OSError, ValueError, IndexError):
            self.h = {}

    def hauteur(self, x, y):
        if not self.h:
            return -40.0
        u, v = (x - self.min) / self.pas, (y - self.min) / self.pas
        i, j = math.floor(u), math.floor(v)
        fu, fv = u - i, v - j
        g = lambda a, b: self.h.get((a, b), -40.0)
        return (g(i, j) * (1 - fu) * (1 - fv) + g(i + 1, j) * fu * (1 - fv) +
                g(i, j + 1) * (1 - fu) * fv + g(i + 1, j + 1) * fu * fv)

"""Asservissement du BlueROV2 (sans dependance a Gazebo, donc testable seul)."""
import math

POUSSEE_MAX = 32.0          # N par propulseur
TRAINEE_LACET = (0.6, 1.5)  # lineaire, quadratique
VITESSE_LACET = math.radians(70.0)

# position (x, y), direction de poussee (dx, dy) ; x avant, y gauche
C = math.sqrt(0.5)
HORIZONTAUX = [(0.14, -0.092, C, C), (0.14, 0.092, C, -C), (-0.14, -0.092, C, -C), (-0.14, 0.092, C, C)]
BRAS = sum(abs(x * dy - y * dx) for x, y, dx, dy in HORIZONTAUX) * POUSSEE_MAX


def angle(a):
    return math.atan2(math.sin(a), math.cos(a))


def borne(v, lo=-1.0, hi=1.0):
    return max(lo, min(hi, v))


class Asservissement:
    def __init__(self):
        self.gain = 0.5
        self.maintien_profondeur = True
        self.maintien_cap = True
        self.cible_z = None
        self.cible_cap = None
        self.integrale = 0.0
        self.freinage = False

    def verrouiller(self, z, cap):
        self.cible_z, self.cible_cap, self.integrale, self.freinage = z, cap, 0.0, False

    def calculer(self, avant, gauche, haut, lacet, z, vz, cap, wz, dt, externe=(0.0, 0.0, 0.0)):
        """Commandes dans [-1, 1], lacet positif vers la gauche. Renvoie 6 poussees en newtons.
        externe : force supplementaire en newtons, repere du robot (avant, gauche, haut) : assistance, cable."""
        if self.cible_z is None:
            self.verrouiller(z, cap)
        g = self.gain
        fz = haut * g * 2 * POUSSEE_MAX
        if abs(haut) > 0.01:
            self.cible_z, self.integrale = z, 0.0
        elif self.maintien_profondeur:
            err = self.cible_z - z
            self.integrale = borne(self.integrale + err * dt, -2.0, 2.0)
            fz = 80 * err + 8 * self.integrale - 60 * vz

        couple = 0.0
        if abs(lacet) > 0.01:
            self.freinage = True
        if self.freinage:
            w = lacet * g * VITESSE_LACET
            couple = 1.5 * (w - wz) + (TRAINEE_LACET[0] + TRAINEE_LACET[1] * abs(w)) * w
            self.cible_cap = cap
            if abs(lacet) <= 0.01 and abs(wz) < 0.04:
                self.freinage = False
        elif self.maintien_cap:
            couple = 3.0 * angle(self.cible_cap - cap) - 1.4 * wz

        fx, fy = externe[0] / (4 * C * POUSSEE_MAX), externe[1] / (4 * C * POUSSEE_MAX)
        fz += externe[2]
        u = []
        for x, y, dx, dy in HORIZONTAUX:
            bras = x * dy - y * dx
            u.append((avant * g + fx) * math.copysign(1, dx) + (gauche * g + fy) * math.copysign(1, dy) +
                     couple / BRAS * math.copysign(1, bras))
        maxi = max(1.0, max(abs(v) for v in u))
        u = [v / maxi for v in u]
        v = borne(fz / (2 * POUSSEE_MAX))
        return [borne(k) * POUSSEE_MAX for k in u + [v, v]]

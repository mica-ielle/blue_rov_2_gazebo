"""Pilotage assiste (P) et retour automatique au navire (B), comme dans la version Unity.
Chaque mode renvoie un cap voulu et une force horizontale (N, repere monde) ; le reste passe par Asservissement."""
import math

from terrain import ARRIVEE, CAP_ARRIVEE, pieu_proche

FORCE_MAX = 60.0


def _borne(v, m):
    return max(-m, min(m, v))


class Assistance:
    """Tient la distance au pieu le plus proche, face a lui. Z / S : approcher / reculer, Q / D : tourner autour."""
    PORTEE, LIMITES, VITESSE_APPROCHE = 12.0, (1.0, 8.0), 0.3

    def __init__(self):
        self.actif, self.cible, self.consigne, self.distance = False, None, 0.0, -1.0
        self.d_prec, self.vd = None, 0.0
        self.message = 'Tu commandes'

    def demarrer(self, x, y):
        cx, cy, d = pieu_proche(x, y)
        if d > self.PORTEE:
            self.message = f'Aucun pieu a moins de {self.PORTEE:.0f} m'
            return False
        self.actif, self.cible, self.d_prec, self.vd = True, (cx, cy), None, 0.0
        self.consigne = min(max(d, self.LIMITES[0]), self.LIMITES[1])
        self.message = 'Le robot tient la distance'
        return True

    def arreter(self, message='Tu commandes'):
        self.actif, self.message = False, message

    def commande(self, x, y, avant, dt):
        """Renvoie (cap voulu, force monde fx, fy)."""
        cx, cy = self.cible
        dx, dy = cx - x, cy - y
        centre = math.hypot(dx, dy)
        self.distance = centre - 2.7
        self.consigne = min(max(self.consigne - avant * self.VITESSE_APPROCHE * dt, self.LIMITES[0]), self.LIMITES[1])
        if self.d_prec is not None and dt > 0:
            self.vd += ((self.distance - self.d_prec) / dt - self.vd) * min(1.0, dt * 10)
        self.d_prec = self.distance
        # f > 0 pousse vers le pieu ; s'eloigner (vd > 0) appelle aussi une poussee vers le pieu : amortissement.
        f = _borne(40.0 * (self.distance - self.consigne) + 60.0 * self.vd, FORCE_MAX)
        ux, uy = dx / centre, dy / centre
        return math.atan2(dy, dx), f * ux, f * uy


class Retour:
    """Ramene le robot au pied de la rampe du navire, en remontant, et contourne les pieux."""

    def __init__(self):
        self.actif, self.arrive, self.message = False, False, ''
        self.z_voulu, self.dist = 0.0, 0.0

    def demarrer(self, z):
        self.actif, self.arrive, self.z_voulu = True, False, z
        self.message = 'Retour au navire'

    def arreter(self, message):
        self.actif, self.message = False, message

    def commande(self, x, y, z, cap, vx, vy, dt):
        """Renvoie (cap voulu, profondeur voulue, force monde fx, fy)."""
        tx, ty, tz = ARRIVEE
        dx, dy = tx - x, ty - y
        self.dist = math.hypot(dx, dy)
        # remonte a 0,5 m/s vers la profondeur d'arrivee
        self.z_voulu = min(tz, self.z_voulu + 0.5 * dt) if self.z_voulu < tz else max(tz, self.z_voulu - 0.5 * dt)
        if not self.arrive and self.dist < 1.0 and abs(z - tz) < 0.6:
            self.arrive = True                      # il reste sur place jusqu'a ce que tu reprennes la main
            self.message = 'Robot au pied de la rampe : pret a remonter'
        cap_voulu = math.atan2(dy, dx) if self.dist > 2.0 else CAP_ARRIVEE
        ux, uy = (dx / self.dist, dy / self.dist) if self.dist > 1e-6 else (0.0, 0.0)
        v_vers = vx * ux + vy * uy
        f = _borne(20.0 * self.dist - 45.0 * v_vers, FORCE_MAX)
        ecart = math.atan2(math.sin(cap_voulu - cap), math.cos(cap_voulu - cap))
        f *= max(0.0, math.cos(ecart)) if self.dist > 2.0 else 1.0     # tourne d'abord, avance ensuite
        fx, fy = f * ux, f * uy
        # Ecarte le robot d'un pieu trop proche.
        cx, cy, d = pieu_proche(x, y)
        if d < 4.0:
            rx, ry = x - cx, y - cy
            r = math.hypot(rx, ry)
            fx += rx / r * 15.0 * (4.0 - d)
            fy += ry / r * 15.0 * (4.0 - d)
        return cap_voulu, self.z_voulu, fx, fy

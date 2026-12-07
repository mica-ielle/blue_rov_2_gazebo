"""Ombilical du BlueROV2 (meme principe que CableROV.cs dans Unity) : integration de Verlet, treuil, tension."""
import math

from terrain import PIEUX, RAYON_PIEU

LONGUEUR_MIN, LONGUEUR_MAX = 15.0, 200.0


def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def _mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def _norme(a): return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


class Cable:
    def __init__(self, fond, noeuds=50, longueur_max=150.0):
        self.fond, self.n = fond, noeuds
        self.longueur_max = longueur_max          # reglage (Page haut / bas)
        self.limite = longueur_max                # longueur vraiment disponible (le treuil enroule doucement)
        self.vitesse_deroule, self.vitesse_enroule = 3.0, 0.6
        self.frein_eau, self.flottaison = 4.0, 0.05
        self.raideur, self.force_max = 60.0, 120.0
        self.pos, self.avant = [], []
        self.deroule = self.longueur = self.tension = 0.0
        self.direction = (0.0, 0.0, 0.0)

    @property
    def tendu(self):
        return self.tension > 1.0

    def regler(self, metres):
        self.longueur_max = max(LONGUEUR_MIN, min(LONGUEUR_MAX, round(metres / 5.0) * 5.0))

    def replacer(self, a, b):
        self.pos = [_add(a, _mul(_sub(b, a), i / (self.n - 1))) for i in range(self.n)]
        self.avant = list(self.pos)
        self.limite = max(self.limite, self.longueur_max)
        self.deroule = min(self.limite, _norme(_sub(b, a)) * 1.05 + 1.0)
        self.tension = 0.0

    def pas(self, a, b, dt, courant=(0.0, 0.0, 0.0)):
        """a : point du treuil, b : attache sur le robot. Renvoie la force de traction sur le robot (N, repere monde)."""
        if not self.pos:
            self.replacer(a, b)
        n, pos, avant = self.n, self.pos, self.avant
        # Raccourcir : le treuil enroule doucement au lieu de tirer d'un coup.
        if self.longueur_max >= self.limite:
            self.limite = self.longueur_max
        else:
            self.limite = max(self.longueur_max, min(self.limite, self.deroule + 0.5) - self.vitesse_enroule * dt)
        if _norme(_sub(b, pos[-1])) > 2.0:          # robot replace au depart
            self.replacer(a, b)

        garde = math.exp(-self.frein_eau * dt)
        for i in range(1, n - 1):
            v = _mul(_sub(pos[i], avant[i]), 1.0 / dt)
            if pos[i][2] > 0.0:                        # hors de l'eau, le cable pese
                v = (v[0] * 0.995, v[1] * 0.995, v[2] * 0.995 - 9.81 * dt)
            else:                                      # dans l'eau, le courant l'entraine et il flotte un peu
                v = _add(_add(courant, _mul(_sub(v, courant), garde)), (0.0, 0.0, self.flottaison * self.frein_eau * dt))
            avant[i] = pos[i]
            pos[i] = _add(pos[i], _mul(v, dt))

        segment = self.deroule / (n - 1)
        for k in range(16):
            pos[0], pos[-1] = a, b
            sens = range(n - 1) if k % 2 == 0 else range(n - 2, -1, -1)
            for i in sens:
                d = _sub(pos[i + 1], pos[i])
                l = _norme(d)
                if l <= segment or l < 1e-6:           # un cable ne pousse pas
                    continue
                c = _mul(d, (l - segment) / l)
                if i == 0:
                    pos[1] = _sub(pos[1], c)
                elif i + 1 == n - 1:
                    pos[i] = _add(pos[i], c)
                else:
                    pos[i] = _add(pos[i], _mul(c, 0.5))
                    pos[i + 1] = _sub(pos[i + 1], _mul(c, 0.5))

        # Obstacles : fond et monopieux.
        for i in range(1, n - 1):
            x, y, z = pos[i]
            sol = self.fond.hauteur(x, y) + 0.05
            if z < sol:
                z = sol
            for cx, cy in PIEUX:
                dx, dy = x - cx, y - cy
                r2 = dx * dx + dy * dy
                if r2 < (RAYON_PIEU + 0.05) ** 2 and r2 > 1e-6:
                    r = math.sqrt(r2)
                    x, y = cx + dx / r * (RAYON_PIEU + 0.05), cy + dy / r * (RAYON_PIEU + 0.05)
            pos[i] = (x, y, z)

        self.longueur = sum(_norme(_sub(pos[i + 1], pos[i])) for i in range(n - 1))
        droit = _norme(_sub(b, a))
        if self.longueur > self.deroule * 1.005:
            self.deroule += min(self.vitesse_deroule * dt, self.longueur - self.deroule)
        elif self.deroule > droit * 1.08 + 2.0:        # mou : le treuil recupere
            self.deroule -= max(self.vitesse_enroule, (self.deroule - droit * 1.08 - 2.0) * 0.4) * dt
        self.deroule = max(1.0, min(self.limite, self.deroule))

        # Bout du cable : il tire le robot dans la direction du dernier segment.
        exces = self.longueur - self.limite
        self.tension = min(self.force_max, self.raideur * exces) if exces > 0 else 0.0
        d = _sub(pos[n - 4], b)
        l = _norme(d)
        self.direction = _mul(d, 1.0 / l) if l > 1e-6 else (0.0, 0.0, 0.0)
        return _mul(self.direction, self.tension)

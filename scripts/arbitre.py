#!/usr/bin/env python3
"""Arbitre des propulseurs : Unity et la fenetre de pilotage Gazebo peuvent commander le meme robot.

Entrees (Gazebo) :
  /commande/unity/thruster1..6    poussees envoyees par Unity (via le pont ROS 2)
  /commande/clavier/thruster1..6  poussees de la fenetre de pilotage Gazebo
  /commande/clavier/actif         vrai quand une touche de deplacement est tenue (ou P / B actif)
Sortie : /model/bluerov2/joint/thrusterN_joint/cmd_thrust (seul editeur)
Information : /commande/pilote (texte : clavier, unity ou aucun)

Regle : le clavier a la priorite pendant qu'on s'en sert (et 1 s apres) ; sinon Unity s'il envoie
des poussees non nulles ; sinon la fenetre de pilotage (qui tient la profondeur) ; sinon Unity.
"""
import threading
import time

from piloter import charger, msg

PERIODE = 0.02          # 50 Hz
VIVANT = 2.0            # s sans message : source consideree absente (la fenetre Tk est irreguliere)
GARDE_CLAVIER = 1.0     # s de priorite au clavier apres la derniere touche
SEUIL = 0.3             # N : en dessous, Unity est considere au repos


class Source:
    def __init__(self):
        self.forces, self.t = [0.0] * 6, 0.0

    def vivante(self, maintenant):
        return maintenant - self.t < VIVANT

    def active(self):
        return any(abs(f) > SEUIL for f in self.forces)


def main():
    transport, Double, _, _ = charger()
    Boolean, Texte = msg('boolean', 'Boolean'), msg('stringmsg', 'StringMsg')
    noeud = transport.Node()
    verrou = threading.Lock()
    unity, clavier = Source(), Source()
    clavier_touche = [0.0]

    def abonner(source, prefixe):
        for i in range(6):
            def recu(m, i=i):
                with verrou:
                    source.forces[i], source.t = m.data, time.monotonic()
            noeud.subscribe(Double, f'{prefixe}/thruster{i + 1}', recu)

    abonner(unity, '/commande/unity')
    abonner(clavier, '/commande/clavier')

    def actif(m):
        if m.data:
            with verrou:
                clavier_touche[0] = time.monotonic()
    noeud.subscribe(Boolean, '/commande/clavier/actif', actif)

    sorties = [noeud.advertise(f'/model/bluerov2/joint/thruster{i}_joint/cmd_thrust', Double) for i in range(1, 7)]
    pub_pilote = noeud.advertise('/commande/pilote', Texte) if Texte else None
    print('Arbitre pret : Unity et clavier Gazebo partagent le robot.', flush=True)
    precedent, zero_envoye = None, False
    while True:
        maintenant = time.monotonic()
        with verrou:
            if clavier.vivante(maintenant) and maintenant - clavier_touche[0] < GARDE_CLAVIER:
                choix, forces = 'clavier', list(clavier.forces)
            elif unity.vivante(maintenant) and unity.active():
                choix, forces = 'unity', list(unity.forces)
            elif clavier.vivante(maintenant):
                choix, forces = 'clavier (maintien)', list(clavier.forces)
            elif unity.vivante(maintenant):
                choix, forces = 'unity', list(unity.forces)
            else:
                choix, forces = 'aucun', [0.0] * 6
        if choix != precedent:
            print(time.strftime('%H:%M:%S'), 'pilote :', choix, flush=True)
            precedent = choix
        if choix != 'aucun' or not zero_envoye:      # "aucun" : un seul zero, puis silence
            for pub, f in zip(sorties, forces):
                d = Double()
                d.data = max(-32.0, min(32.0, float(f)))
                pub.publish(d)
            zero_envoye = choix == 'aucun'
        if pub_pilote:
            t = Texte()
            t.data = choix
            pub_pilote.publish(t)
        time.sleep(PERIODE)


if __name__ == '__main__':
    main()

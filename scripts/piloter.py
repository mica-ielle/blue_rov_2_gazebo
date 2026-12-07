#!/usr/bin/env python3
"""Pilotage du BlueROV2 au clavier, dans un terminal. --qwerty pour un clavier QWERTY."""
import argparse
import curses
import importlib
import math
import os
import threading
import time

from commande import Asservissement


def charger():
    """Trouve les modules Python de Gazebo, quelle que soit la version (Harmonic = 13 / 10)."""
    transport = messages = None
    for t in ('', 13, 14, 15, 16):
        try:
            transport = importlib.import_module(f'gz.transport{t}')
            break
        except ImportError:
            pass
    for m in ('', 10, 11, 12, 13):
        try:
            messages = (importlib.import_module(f'gz.msgs{m}.double_pb2').Double,
                        importlib.import_module(f'gz.msgs{m}.odometry_pb2').Odometry,
                        importlib.import_module(f'gz.msgs{m}.vector3d_pb2').Vector3d)
            global MSGS
            MSGS = f'gz.msgs{m}'
            break
        except ImportError:
            pass
    if transport is None or messages is None:
        raise SystemExit('Modules Python de Gazebo introuvables. Harmonic : sudo apt install python3-gz-transport13 python3-gz-msgs10')
    return (transport,) + messages


MSGS = 'gz.msgs10'
MONDE = 'parc_eolien'


def msg(nom, classe):
    """Message Gazebo facultatif (None s'il manque) : marqueurs, camera, pose."""
    try:
        return getattr(importlib.import_module(f'{MSGS}.{nom}_pb2'), classe)
    except (ImportError, AttributeError):
        return None


class Pilote:
    def __init__(self):
        self.transport, self.Double, self.Odometry, self.Vector3d = charger()
        self.noeud = self.transport.Node()
        self.extras = {n: msg(f, c) for n, f, c in (('Pose', 'pose', 'Pose'), ('Boolean', 'boolean', 'Boolean'),
                                                     ('Marker', 'marker', 'Marker'), ('MarkerV', 'marker_v', 'Marker_V'),
                                                     ('Track', 'cameratrack', 'CameraTrack'),
                                                     ('GUICamera', 'gui_camera', 'GUICamera'))}
        self.pub_vue = self.noeud.advertise('/gui/track', self.extras['Track']) if self.extras['Track'] else None
        self.trace_en_cours = False
        self.pilote_actuel = 'clavier'
        # ROV_ARBITRE=1 : les poussees passent par scripts/arbitre.py (pilotage partage avec Unity)
        self.arbitre = os.environ.get('ROV_ARBITRE') == '1'
        if self.arbitre:
            self.pubs = [self.noeud.advertise(f'/commande/clavier/thruster{i}', self.Double) for i in range(1, 7)]
            B = self.extras['Boolean']
            self.pub_actif = self.noeud.advertise('/commande/clavier/actif', B) if B else None
            Texte = msg('stringmsg', 'StringMsg')
            if Texte:
                self.noeud.subscribe(Texte, '/commande/pilote', lambda m: setattr(self, 'pilote_actuel', m.data))
        else:
            self.pubs = [self.noeud.advertise(f'/model/bluerov2/joint/thruster{i}_joint/cmd_thrust', self.Double) for i in range(1, 7)]
            self.pub_actif = None
        self.pub_courant = self.noeud.advertise('/ocean_current', self.Vector3d)
        self.verrou = threading.Lock()
        self.etat = None
        self.noeud.subscribe(self.Odometry, '/model/bluerov2/odometry', self.recevoir)

    def recevoir(self, msg):
        p, q, t = msg.pose.position, msg.pose.orientation, msg.twist
        cap = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        v = math.sqrt(t.linear.x ** 2 + t.linear.y ** 2 + t.linear.z ** 2)
        with self.verrou:
            self.etat = (p.x, p.y, p.z, cap, t.linear.z, t.angular.z, v, time.monotonic())

    def envoyer(self, forces, actif=None):
        for pub, f in zip(self.pubs, forces):
            msg = self.Double()
            msg.data = float(f)
            pub.publish(msg)
        if self.pub_actif is not None and actif is not None:
            b = self.extras['Boolean']()
            b.data = bool(actif)
            self.pub_actif.publish(b)

    COURANT = (0.15, 0.08, 0.0)

    def courant(self, actif):
        msg = self.Vector3d()
        msg.x, msg.y, msg.z = self.COURANT if actif else (0.0, 0.0, 0.0)
        self.pub_courant.publish(msg)

    def _service(self, nom, req, rep, delai=1000):
        threading.Thread(target=lambda: self.noeud.request(nom, req, type(req), rep, delai), daemon=True).start()

    def replacer(self, x, y, z, cap):
        """Remet le robot a une position (service set_pose du monde)."""
        Pose, Boolean = self.extras['Pose'], self.extras['Boolean']
        if not (Pose and Boolean):
            return False
        p = Pose()
        p.name = 'bluerov2'
        p.position.x, p.position.y, p.position.z = x, y, z
        p.orientation.z, p.orientation.w = math.sin(cap / 2), math.cos(cap / 2)
        self._service(f'/world/{MONDE}/set_pose', p, Boolean)
        return True

    def tracer_cable(self, points, diametre=0.04):
        """Dessine le cable dans la vue 3D : un cylindre par troncon (marqueurs Gazebo)."""
        Marker, MarkerV, Boolean = self.extras['Marker'], self.extras['MarkerV'], self.extras['Boolean']
        if not (Marker and MarkerV and Boolean) or self.trace_en_cours:
            return
        lot = MarkerV()
        for i in range(len(points) - 1):
            a, b = points[i], points[i + 1]
            d = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            l = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            m = lot.marker.add()
            m.ns, m.id, m.action, m.type = 'cable', i + 1, Marker.ADD_MODIFY, Marker.CYLINDER
            m.pose.position.x, m.pose.position.y, m.pose.position.z = ((a[k] + b[k]) / 2 for k in range(3))
            if l > 1e-6:
                c = max(-1.0, min(1.0, d[2] / l))
                ax, ay = -d[1], d[0]                    # z vers la direction du troncon
                n = math.hypot(ax, ay)
                s = math.sin(math.acos(c) / 2)
                if n > 1e-9:
                    m.pose.orientation.x, m.pose.orientation.y = ax / n * s, ay / n * s
                m.pose.orientation.w = math.cos(math.acos(c) / 2)
            m.scale.x = m.scale.y = diametre
            m.scale.z = l + diametre / 2
            for couleur in (m.material.ambient, m.material.diffuse):
                couleur.r, couleur.g, couleur.b, couleur.a = 0.95, 0.75, 0.1, 1.0
        self.trace_en_cours = True

        def envoyer():
            try:
                self.noeud.request('/marker_array', lot, MarkerV, Boolean, 500)
            finally:
                self.trace_en_cours = False
        threading.Thread(target=envoyer, daemon=True).start()

    VUES = ('Robot', 'Navire', 'Large')

    def vue(self, n):
        """0 : derriere le robot, 1 : depuis la passerelle du navire, 2 : vue large qui suit le robot."""
        Track, GUICamera, Boolean = self.extras['Track'], self.extras['GUICamera'], self.extras['Boolean']
        if not Track:
            return
        t = Track()
        t.follow_target.name = t.track_target.name = 'bluerov2'
        t.follow_pgain = t.track_pgain = 0.15
        if n == 1 and GUICamera and Boolean:
            c = GUICamera()
            c.pose.position.x, c.pose.position.y, c.pose.position.z = -60.0, -38.0, 9.5
            c.pose.orientation.w = 1.0
            self._service('/gui/move_to/pose', c, Boolean)
            t.track_mode = Track.TRACK
        elif n == 2:
            t.track_mode = Track.FOLLOW_LOOK_AT
            t.follow_offset.x, t.follow_offset.y, t.follow_offset.z = -9.0, 0.0, 5.0
        else:
            t.track_mode = Track.FOLLOW
            t.follow_offset.x, t.follow_offset.y, t.follow_offset.z = -1.6, 0.0, 0.5
        self.pub_vue.publish(t)


def boucle(ecran, qwerty):
    curses.curs_set(0)
    ecran.nodelay(True)
    ecran.keypad(True)
    pilote, asserv = Pilote(), Asservissement()
    t = dict(avant='w', arriere='s', gauche='a', droite='d', monter='e', descendre='q') if qwerty else \
        dict(avant='z', arriere='s', gauche='q', droite='d', monter='e', descendre='a')
    touches = {ord(t['avant']): ('avant', 1), ord(t['arriere']): ('avant', -1), ord(t['gauche']): ('gauche', 1),
               ord(t['droite']): ('gauche', -1), ord(t['monter']): ('haut', 1), ord(t['descendre']): ('haut', -1),
               curses.KEY_LEFT: ('lacet', 1), curses.KEY_RIGHT: ('lacet', -1)}
    # Un terminal ne signale pas le relachement : une commande tient un court instant apres la derniere repetition.
    actifs = {}
    courant, precedent = False, time.monotonic()
    while True:
        maintenant = time.monotonic()
        while True:
            c = ecran.getch()
            if c == -1:
                break
            if ord('A') <= c <= ord('Z'):
                c += 32
            if c in touches:
                axe, sens = touches[c]
                ancien = actifs.get(axe)
                repetition = ancien is not None and ancien[0] == sens
                actifs[axe] = (sens, maintenant + (0.2 if repetition else 0.55))
            elif c == ord(' '):
                actifs.clear()
            elif c == ord('h'):
                asserv.maintien_profondeur = not asserv.maintien_profondeur
                asserv.cible_z = None
            elif c == ord('g'):
                asserv.maintien_cap = not asserv.maintien_cap
                asserv.cible_z = None
            elif c == ord('k'):
                courant = not courant
                pilote.courant(courant)
            elif ord('1') <= c <= ord('4'):
                asserv.gain = (c - ord('0')) * 0.25
            elif c == ord('x'):
                pilote.envoyer([0.0] * 6)
                return
        for axe in [a for a, (_, fin) in actifs.items() if fin < maintenant]:
            del actifs[axe]
        val = {a: s for a, (s, _) in actifs.items()}
        with pilote.verrou:
            etat = pilote.etat
        dt, precedent = maintenant - precedent, maintenant
        ecran.erase()
        lignes = ['BlueROV2 - Gazebo', '']
        if etat is None or maintenant - etat[7] > 2:
            lignes.append('En attente de Gazebo... (lancer ./lancer.sh, simulation en marche)')
        else:
            x, y, z, cap, vz, wz, v, _ = etat
            forces = asserv.calculer(val.get('avant', 0), val.get('gauche', 0), val.get('haut', 0), val.get('lacet', 0), z, vz, cap, wz, min(dt, 0.1))
            pilote.envoyer(forces)
            compas = (90 - math.degrees(cap)) % 360
            lignes += [f'Profondeur {-z:6.2f} m    Cap {compas:03.0f}    Vitesse {v:4.2f} m/s',
                       f'Puissance {asserv.gain * 100:.0f} % (1-4)    Courant {"oui" if courant else "non"} (K)',
                       f'Profondeur tenue : {"oui" if asserv.maintien_profondeur else "non"} (H)    Cap tenu : {"oui" if asserv.maintien_cap else "non"} (G)']
        lignes += ['', f'{t["avant"]}/{t["arriere"]} : avant / arriere    {t["gauche"]}/{t["droite"]} : gauche / droite'.upper(),
                   f'{t["monter"]}/{t["descendre"]} : monter / descendre    fleches gauche / droite : tourner'.upper(),
                   'ESPACE : arret    X : quitter']
        for i, l in enumerate(lignes):
            try:
                ecran.addstr(i, 0, l)
            except curses.error:
                pass
        ecran.refresh()
        time.sleep(0.02)


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--qwerty', action='store_true')
    args = a.parse_args()
    curses.wrapper(boucle, args.qwerty)

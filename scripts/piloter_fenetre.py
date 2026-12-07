#!/usr/bin/env python3
"""Pilotage du BlueROV2 dans une fenetre : vrai relachement et plusieurs touches a la fois.
Memes fonctions que la version Unity : vitesse, cable, pilotage assiste, retour au navire, mesures, vues."""
import argparse
import math
import os
import time
import tkinter as tk
import traceback

from assistance import Assistance, Retour
from cable import Cable
from commande import Asservissement
from piloter import Pilote
from terrain import DEPART, POULIE, Fond

# Chiffres, y compris la rangee AZERTY sans Maj
CHIFFRES = {'1': 1, '2': 2, '3': 3, '4': 4, 'ampersand': 1, 'eacute': 2, 'quotedbl': 3, 'apostrophe': 4,
            'kp_1': 1, 'kp_2': 2, 'kp_3': 3, 'kp_4': 4}
DOSSIER_MESURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mesures')
ATTACHE = (-0.22, 0.0, 0.1)      # sortie du cable a l'arriere du robot (repere du robot)
MOUVEMENT = ('avant', 'gauche', 'haut', 'lacet')


class Fenetre:
    def __init__(self, racine, pilote, qwerty=False):
        self.racine, self.pilote, self.asserv = racine, pilote, Asservissement()
        self.cable, self.assist, self.retour = Cable(Fond()), Assistance(), Retour()
        av, g, d, desc = ('w', 'a', 'd', 'q') if qwerty else ('z', 'q', 'd', 'a')
        self.axes = {av: ('avant', 1), 's': ('avant', -1), g: ('gauche', 1), d: ('gauche', -1),
                     'e': ('haut', 1), desc: ('haut', -1), 'left': ('lacet', 1), 'right': ('lacet', -1)}
        self.appuis, self.attente, self.noms = set(), {}, {}
        self.courant, self.ferme, self.precedent = False, False, time.monotonic()
        self.vue_n, self.vue_faite, self.dernier_trace = 0, False, 0.0
        self.mesures, self.t_mesures, self.dernier_mesure, self.info = None, 0.0, 0.0, ''
        self.pos_prec, self.vit = None, (0.0, 0.0)
        racine.title('Pilotage BlueROV2')
        racine.geometry('660x470')
        racine.configure(bg='#10222b')
        self.etat = tk.Label(racine, font=('TkFixedFont', 13), fg='#e6f2f5', bg='#10222b', justify='left', anchor='w')
        self.etat.pack(fill='x', padx=16, pady=(14, 6))
        aide = (f'{av} / s : avancer / reculer      {g} / {d} : gauche / droite\n'
                f'e / {desc} : monter / descendre    fleches gauche / droite : tourner\n'
                'fleches haut / bas : vitesse    page haut / bas : longueur de cable\n'
                'p : pilotage assiste    b : retour au navire    r : retour au depart\n'
                'j : mesures    v : vue    h : profondeur    g : cap    k : courant\n'
                'espace : arret / reprendre la main       x : quitter')
        tk.Label(racine, text=aide.upper(), font=('TkFixedFont', 10), fg='#9fc0ca', bg='#10222b', justify='left',
                 anchor='w').pack(fill='x', padx=16)
        self.focus = tk.Label(racine, font=('TkDefaultFont', 11, 'bold'), fg='#ffcf70', bg='#10222b', anchor='w')
        self.focus.pack(fill='x', padx=16, pady=8)
        racine.bind('<KeyPress>', self.appui)
        racine.bind('<KeyRelease>', self.relache)
        racine.bind('<FocusOut>', lambda e: self.tout_lacher())
        racine.protocol('WM_DELETE_WINDOW', self.quitter)
        racine.focus_force()
        self.boucle()

    # ---------- clavier ----------
    def appui(self, e):
        # Le nom d'une touche peut changer entre appui et relachement (pave numerique, Maj) : on suit son code.
        k = self.noms.setdefault(e.keycode, e.keysym.lower())
        # La repetition automatique envoie relachement + appui : l'appui annule le relachement en attente.
        if k in self.attente:
            self.racine.after_cancel(self.attente.pop(k))
        if k in self.appuis:
            return
        self.appuis.add(k)
        etat = self.pilote.etat
        if k == 'space':
            self.tout_lacher()
            if self.assist.actif:
                self.assist.arreter('Tu as repris la main')
            if self.retour.actif:
                self.retour.arreter('Tu as repris la main')
        elif k in CHIFFRES:
            self.asserv.gain = CHIFFRES[k] * 0.25
        elif k in ('up', 'down'):
            self.asserv.gain = min(1.0, max(0.1, round(self.asserv.gain + (0.1 if k == 'up' else -0.1), 2)))
        elif k in ('prior', 'next'):
            self.cable.regler(self.cable.longueur_max + (10 if k == 'prior' else -10))
        elif k == 'h':
            self.asserv.maintien_profondeur = not self.asserv.maintien_profondeur
            self.asserv.cible_z = None
        elif k == 'g':
            self.asserv.maintien_cap = not self.asserv.maintien_cap
            self.asserv.cible_z = None
        elif k == 'k':
            self.courant = not self.courant
            self.pilote.courant(self.courant)
        elif k == 'p' and etat is not None:
            if self.assist.actif:
                self.assist.arreter('Tu commandes')
                self.asserv.cible_z = None
            else:
                self.retour.arreter('')
                self.assist.demarrer(etat[0], etat[1])
        elif k == 'b' and etat is not None:
            self.assist.arreter('')
            self.retour.demarrer(etat[2])
        elif k == 'r':
            self.assist.arreter('Retour au depart : tu commandes')
            self.retour.arreter('')
            self.pilote.envoyer([0.0] * 6)
            self.pilote.replacer(*DEPART)
            # consignes prises sur la position de depart, pas sur l'ancienne (la pose change un peu plus tard)
            self.asserv.verrouiller(DEPART[2], DEPART[3])
            self.pos_prec, self.vit = None, (0.0, 0.0)
            self.cable.pos = []
        elif k == 'j':
            self.basculer_mesures()
        elif k == 'v':
            self.vue_n = (self.vue_n + 1) % len(self.pilote.VUES)
            self.pilote.vue(self.vue_n)
        elif k == 'x':
            self.quitter()

    def relache(self, e):
        k = self.noms.get(e.keycode, e.keysym.lower())
        if k in self.attente:
            self.racine.after_cancel(self.attente[k])
        self.attente[k] = self.racine.after(40, lambda: self.lacher(k, e.keycode))

    def lacher(self, k, code):
        self.noms.pop(code, None)
        self.attente.pop(k, None)
        self.appuis.discard(k)

    def tout_lacher(self):
        for a in self.attente.values():
            self.racine.after_cancel(a)
        self.attente.clear()
        self.noms.clear()
        self.appuis.clear()

    def commandes(self):
        v = dict(avant=0, gauche=0, haut=0, lacet=0)
        for k in self.appuis:
            if k in self.axes:
                axe, sens = self.axes[k]
                v[axe] += sens
        return v

    # ---------- mesures ----------
    def basculer_mesures(self):
        if self.mesures:
            nom = self.mesures.name
            self.mesures.close()
            self.mesures = None
            self.info = 'Mesures enregistrees : mesures/' + os.path.basename(nom)
            return
        os.makedirs(DOSSIER_MESURES, exist_ok=True)
        nom = os.path.join(DOSSIER_MESURES, time.strftime('rov_gazebo_%Y%m%d_%H%M%S.csv'))
        self.mesures = open(nom, 'w', encoding='utf-8')
        self.mesures.write('temps_s;mode;x;y;z;profondeur;cap;vitesse;distance_pieu;consigne;ecart;courant;'
                           'cable_deroule;cable_limite;tension\n')
        self.t_mesures, self.info = time.monotonic(), 'Enregistrement des mesures...'

    def mesurer(self, maintenant, x, y, z, cap, v):
        if not self.mesures or maintenant - self.dernier_mesure < 0.1:
            return
        self.dernier_mesure = maintenant
        mode = 'assiste' if self.assist.actif else 'retour' if self.retour.actif else 'manuel'
        a, c = self.assist, self.cable
        dist, cons = (a.distance, a.consigne) if a.actif else (float('nan'), float('nan'))
        self.mesures.write(f'{maintenant - self.t_mesures:.2f};{mode};{x:.3f};{y:.3f};{z:.3f};{-z:.3f};'
                           f'{(90 - math.degrees(cap)) % 360:.1f};{v:.3f};{dist:.3f};{cons:.3f};{dist - cons:.3f};'
                           f'{int(self.courant)};{c.deroule:.2f};{c.limite:.1f};{c.tension:.1f}\n')

    def quitter(self):
        self.ferme = True
        self.tout_lacher()
        if self.mesures:
            self.mesures.close()
        self.pilote.envoyer([0.0] * 6)
        self.racine.after(150, self.racine.destroy)  # laisse partir l'arret

    # ---------- boucle ----------
    def boucle(self):
        """Une erreur ponctuelle est affichee sans arreter le pilotage."""
        if self.ferme:
            return
        try:
            self.pas()
        except Exception:
            traceback.print_exc()
        self.racine.after(20, self.boucle)

    def pas(self):
        maintenant = time.monotonic()
        dt, self.precedent = maintenant - self.precedent, maintenant
        dt = min(max(dt, 0.005), 0.1)
        with self.pilote.verrou:
            etat = self.pilote.etat
        if etat is None or maintenant - etat[7] > 2:
            self.etat['text'] = 'En attente de Gazebo...\n\n\n\n'
            self.focus['text'] = ''
            return
        x, y, z, cap, vz, wz, v, _ = etat
        if not self.vue_faite:
            self.pilote.vue(self.vue_n)
            self.vue_faite = True
        if self.pos_prec is not None:
            a = min(1.0, dt * 8)
            self.vit = tuple(self.vit[i] + ((p - q) / dt - self.vit[i]) * a for i, (p, q) in enumerate(zip((x, y), self.pos_prec)))
        self.pos_prec = (x, y)
        c, a = self.commandes(), self.asserv
        main_clavier = any(c[m] for m in MOUVEMENT) or self.assist.actif or self.retour.actif
        co, si = math.cos(cap), math.sin(cap)
        if self.asserv.cible_z is None or (self.pilote.pilote_actuel == 'unity' and not main_clavier):
            self.asserv.verrouiller(z, cap)             # Unity pilote : on suit le robot pour reprendre sans a-coup
        fx = fy = 0.0                                   # force supplementaire, repere monde

        if self.retour.actif and any(c[m] for m in MOUVEMENT):
            self.retour.arreter('Tu as repris la main')
        if self.retour.actif:
            cap_v, z_v, fx, fy = self.retour.commande(x, y, z, cap, self.vit[0], self.vit[1], dt)
            a.maintien_profondeur = a.maintien_cap = True
            a.cible_z, a.cible_cap, a.freinage = z_v, cap_v, False
            c = dict(avant=0, gauche=0, haut=0, lacet=0)
        elif self.assist.actif:
            cap_v, fx, fy = self.assist.commande(x, y, c['avant'], dt)
            a.maintien_cap, a.cible_cap, a.freinage = True, cap_v, False
            c['avant'] = c['lacet'] = 0

        # Cable : traction a son bout, et le robot ne peut pas s'eloigner davantage.
        att = (x + co * ATTACHE[0] - si * ATTACHE[1], y + si * ATTACHE[0] + co * ATTACHE[1], z + ATTACHE[2])
        eau = self.pilote.COURANT if self.courant else (0.0, 0.0, 0.0)
        tx, ty, tz = self.cable.pas(POULIE, att, dt, eau)
        if self.cable.tendu:
            dh = math.hypot(*self.cable.direction[:2])
            if dh > 1e-6:
                ux, uy = self.cable.direction[0] / dh, self.cable.direction[1] / dh
                wx, wy = co * c['avant'] - si * c['gauche'], si * c['avant'] + co * c['gauche']
                p = wx * ux + wy * uy
                if p < 0:                               # retire la part de commande qui eloigne du navire
                    wx, wy = wx - p * ux, wy - p * uy
                    c['avant'], c['gauche'] = co * wx + si * wy, -si * wx + co * wy
            # amortit la fuite
            fuite = max(0.0, -(self.vit[0] * self.cable.direction[0] + self.vit[1] * self.cable.direction[1]))
            tx, ty = tx + self.cable.direction[0] * 40 * fuite, ty + self.cable.direction[1] * 40 * fuite
        fx, fy = fx + tx, fy + ty
        externe = (co * fx + si * fy, -si * fx + co * fy, tz)

        self.pilote.envoyer(a.calculer(c['avant'], c['gauche'], c['haut'], c['lacet'], z, vz, cap, wz, dt, externe),
                            actif=main_clavier)
        if maintenant - self.dernier_trace > 0.1:
            self.dernier_trace = maintenant
            self.pilote.tracer_cable(self.cable.pos[::2] + ([self.cable.pos[-1]] if len(self.cable.pos) % 2 == 0 else []))
        self.mesurer(maintenant, x, y, z, cap, v)

        oui = lambda b: 'oui' if b else 'non'
        cb = self.cable
        bout = '   BOUT DE CABLE' if cb.tendu else '   bientot au bout' if cb.deroule > cb.limite * 0.9 else ''
        if self.assist.actif:
            mode = (f'ASSISTE : {self.assist.message}\n'
                    f'Distance au pieu {self.assist.distance:5.2f} m   Consigne {self.assist.consigne:4.2f} m')
        elif self.retour.actif:
            mode = f'RETOUR : {self.retour.message}\nDistance a la rampe {self.retour.dist:5.1f} m'
        else:
            mode = f'MANUEL : {self.assist.message or self.retour.message or "Tu commandes"}\n'
        self.etat['text'] = (f'Profondeur {-z:6.2f} m   Cap {(90 - math.degrees(cap)) % 360:03.0f}   Vitesse {v:4.2f} m/s\n'
                             f'Vitesse max {a.gain * 100:3.0f} %   Courant {oui(self.courant)}   Vue {self.pilote.VUES[self.vue_n]}\n'
                             f'Profondeur tenue {oui(a.maintien_profondeur)}   Cap tenu {oui(a.maintien_cap)}\n'
                             f'Cable {cb.deroule:5.1f} / {cb.limite:3.0f} m (reglage {cb.longueur_max:3.0f})'
                             f'   Tension {cb.tension:3.0f} N{bout}\n{mode}')
        actif = self.racine.focus_displayof() is not None
        touches = ' + '.join(sorted(k for k in self.appuis if k in self.axes)).upper()
        texte = ('Touches : ' + touches if touches else 'Pret') if actif else 'CLIQUE ICI POUR PILOTER'
        if self.pilote.arbitre:
            texte = f'[Pilote : {self.pilote.pilote_actuel.upper()}]  ' + texte
        self.focus['text'] = texte + (f'    {self.info}' if self.info else '') + ('    [MESURES]' if self.mesures else '')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--qwerty', action='store_true')
    args = p.parse_args()
    try:
        racine = tk.Tk()
    except tk.TclError as e:
        raise SystemExit(f'Fenetre impossible ({e}). Utiliser piloter.py.')
    Fenetre(racine, Pilote(), args.qwerty)
    racine.mainloop()
    os._exit(0)  # les fils de Gazebo peuvent empecher une fin normale

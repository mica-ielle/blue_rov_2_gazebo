"""Ramene une fenetre Linux (WSLg) sur l'ecran : deplacer_fenetre.py ID_HEX [x y largeur hauteur]."""
import ctypes, sys
x = ctypes.CDLL('libX11.so.6')
x.XOpenDisplay.restype = ctypes.c_void_p
d = ctypes.c_void_p(x.XOpenDisplay(b':0'))
w = ctypes.c_ulong(int(sys.argv[1], 16))
px, py, lw, lh = (int(v) for v in (sys.argv[2:6] or (700, 60, 1200, 950)))
x.XMoveResizeWindow(d, w, px, py, lw, lh)
x.XRaiseWindow(d, w)
x.XFlush(d)

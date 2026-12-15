# Repères calés sur le code de l'animation : on aligne le PIC de chaque son sur l'événement visible.
import sys
L=sys.argv[1]; E=sys.argv[2]
PK={'whoosh-1':0.070,'whoosh-2':0.057,'whoosh-3':0.116,'pop-1':0.018,'pop-2':0.012,'pop-3':0.005,'clic-2':0.011,
    'ding-1':0.005,'ding-3':0.005,'caisse-1':0.266,'riser-2':0.775,'heavy_drop_floor':0.024,'timpani_hit':0.027}
P={k:f"{L}/{k.split('-')[0]}/{k}.wav" for k in PK if '-' in k}; P['heavy_drop_floor']=f"{E}/heavy_drop_floor.wav"; P['timpani_hit']=f"{E}/timpani_hit.wav"
ev=[]
def at(t,k,g,why): ev.append((t,k,g,why))
cuts=[2.6,6.2,9.4,15.0,20.6,23.9]
for i,c in enumerate(cuts): at(c,['whoosh-1','whoosh-2','whoosh-3'][i%3],-10,'coupe + éclair')
at(0.85,'pop-2',-8,'les deux montants apparaissent')
# coches de mois pendant le tracé des courbes (eio, de lt=0.4 à 0.4+dur)
N=243; months=[21,41,63,83,103,125,148,169,191,213,234]
def inv(p):
    lo,hi=0,1
    for _ in range(40):
        m=(lo+hi)/2; v=4*m**3 if m<0.5 else 1-(-2*m+2)**3/2
        lo,hi=(m,hi) if v<p else (lo,m)
    return lo
for s,dur in [(2.6,2.2),(9.4,3.6),(15.0,3.6)]:
    for i in months: at(s+0.4+inv(i/(N-1))*dur,'clic-2',-22,'la courbe passe un mois')
at(5.3,'ding-1',-12,'+0,4 % en 11 mois')
for r in range(5): at(6.2+0.5+0.24*r+0.05,'pop-3',-18,f'rangée {r+1} de points')
at(13.4,'heavy_drop_floor',-10,'Stellantis touche le fond (fin du tracé)')
at(19.0,'caisse-1',-8,'STMicro arrive à 1 639 €')
at(21.9,'riser-2',-14,'les barres finissent de monter')
at(22.2,'ding-3',-12,'Écart : 1 319 €')
at(24.2,'pop-1',-8,'la carte « Écris 2027 » arrive')
at(25.3,'timpani_hit',-14,'le logo arrive')
ev.sort()
if len(sys.argv)>3:
    for t,k,g,w in ev: print(f"{t:6.2f}  {k:18s} {w}")
else:
    print(" ".join(f"{max(0,t-PK[k]):.3f}:{P[k]}:{g}" for t,k,g,w in ev))

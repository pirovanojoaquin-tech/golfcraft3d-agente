# Fotos verticales de los insertos del reel especial: python3 insertos/tomas.py <muestras> <escala> [slug ...]
import sys,yaml,time; sys.path.insert(0,'.')
from pathlib import Path
from agente import en_uso as e
R=Path('.').resolve(); S=Path(__file__).resolve().parent
P=lambda x,y,z=0: {'tipo':'pelota','pos':[x,y,z]}
EXH=yaml.safe_load((R/'productos/exhibidor-modular-de-pelotas/info.yaml').read_text())['tomas'][1]['params']['props']
TEE='disenos/tees-de-aletas-x10/modelo-privado/'
ALF=dict(alto=6,por_cm2=55,ancho=0.8,inclina=0.6,oscuro='#1F5A22',claro='#4E8F3A',despejar_producto=True)
LEJOS=lambda y,z=-1: dict(tam=[4500,4500],alto=22,por_cm2=2.5,ancho=3,centro=[0,y],z=z,baldosa=300)
T={
'maceta-pelota-de-golf':dict(escena='real',color='blanco',angulo=20,giro=-20,margen=1.12,params=dict(hdri='lythwood_room',hdri_color=0.5,exposicion=-0.15,madera='wood_table_001',madera_mm=1100,madera_brillo=1.1,madera_color=0.6,
   mesa_mm=[2400,1600],mesa_centro=[0,-100],props=[dict(tipo='planta_real',pos=[0,0,82],radio=42,giro=40)],pelotas=[[95,-55]],fstop=4,ventana=0.4,encuadre_mm=[8,0,45,165,100,160])),
'tees-de-aletas-x10':dict(escena='real',color='blanco',angulo=7,giro=-20,margen=1.3,modelo=TEE+'tee-cuerpo.stl',acentos=[dict(ruta=TEE+'tee-franjas.stl',color='rojo')],params=dict(hdri='limpopo_golf_course',hdri_giro=0,
   pasto=[dict(tam=[1000,1000],alto=12,por_cm2=20,ancho=1.3,centro=[0,150]),LEJOS(2900)],levantar_mm=-6,exposicion=-0.15,props=[P(0,0,62.4)],rotar_producto=[180,0,0],fstop=5,encuadre_mm=[0,0,32,75,75,104])),
'marcadores-de-green-x5':dict(escena='real',color='blanco',angulo=32,giro=10,margen=1.1,params=dict(hdri='limpopo_golf_course',hdri_giro=0,
   pasto=[dict(tam=[750,1000],alto=4.5,por_cm2=110,ancho=0.6,centro=[0,150]),LEJOS(2900)],levantar_mm=3.2,props=[P(0,58,2)],fstop=8,encuadre_mm=[0,-2,0,100,90,30])),
'rampa-de-putt-con-retorno':dict(escena='real',color='amarillo',angulo=24,giro=-38,margen=1.15,params=dict(hdri='lythwood_room',hdri_giro=90,hdri_color=0.45,exposicion=-0.35,madera='wood_floor',madera_mm=1600,mesa_mm=[5000,5000],
   pasto=dict(tam=[500,1500],centro=[0,-350],z=0.3,**ALF),props=[P(45,-40,6.6),P(-20,-190,3)],fstop=5,ventana=0.4,encuadre_mm=[0,-35,0,210,200,130])),
'entrenador-de-alineacion-zwing':dict(escena='real',color='amarillo',angulo=30,giro=18,margen=1.1,params=dict(hdri='limpopo_golf_course',hdri_giro=0,
   pasto=[dict(tam=[1250,1250],centro=[0,100],z=-0.9,**ALF),LEJOS(3000,-2)],props=[dict(tipo='varilla',desde=[61.2,39.2,14],hacia=[61.2,-424.8,814]),P(-70,-120,3)],fstop=6,exposicion=-0.3,encuadre_mm=[0,-40,5,205,140,110])),
'exhibidor-modular-de-pelotas':dict(escena='real',color='negro',angulo=10,giro=-62,margen=1.05,params=dict(hdri='reading_room',hdri_giro=180,hdri_color=0.8,exposicion=-0.55,madera='wood_table_worn',madera_mm=1200,madera_brillo=1.2,madera_color=0.9,mesa_mm=[2400,1600],props=EXH,fstop=4,ventana=0.3,encuadre_mm=[0,0,48,80,215,180])),
}
if __name__=='__main__':
    m=int(sys.argv[1]); esc=float(sys.argv[2])
    for s in sys.argv[3:] or T:
        i=yaml.safe_load((R/'productos'/s/'info.yaml').read_text()); t=T[s]; d=S/f'{s}.jpg'; t0=time.time()
        try: e.render_toma(i,t,t['color'],d,muestras=m,tam=(int(1080*esc),int(1920*esc))); print('OK',s,round(time.time()-t0),'s',flush=True)
        except BaseException as x: print('MAL',s,str(x)[-2500:],flush=True)

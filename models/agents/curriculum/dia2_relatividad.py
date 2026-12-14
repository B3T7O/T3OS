"""DIA 2 - RELATIVIDAD: 10 modulos computables. Cada uno devuelve artefactos verificables."""
import math
C=299792458.0; EV=1.602176634e-19; ME=9.1093837015e-31

def luz():
    tl=384400e3/C; ts=1.496e11/C
    ok=abs(tl-1.282)<0.01 and abs(ts-499.0)<1.0
    return {"tema":"Velocidad de la luz","c_m_s":C,"t_tierra_luna_s":round(tl,3),"t_tierra_sol_s":round(ts,1),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def dilatacion():
    g=lambda b:1/math.sqrt(1-b*b)
    ok=abs(g(0.5)-1.1547)<1e-4 and abs(g(0.9)-2.2942)<1e-4
    return {"tema":"Dilatacion temporal","gamma_0.5c":round(g(0.5),4),"gamma_0.9c":round(g(0.9),4),"formula":"gamma=1/sqrt(1-v2/c2)","verificacion":ok,"confianza":1.0 if ok else 0.5}

def contraccion():
    g=lambda b:1/math.sqrt(1-b*b); L=100.0/g(0.8)
    ok=abs(L-60.0)<1e-9
    return {"tema":"Contraccion de longitud","L0_m":100.0,"L_a_0.8c_m":L,"formula":"L=L0/gamma","verificacion":ok,"confianza":1.0 if ok else 0.5}

def emc2():
    Ekg=C*C; Eg=C*C/1000; kt=Eg/4.184e12
    ok=abs(Ekg-8.987551787e16)/8.987551787e16<1e-9 and 20<kt<23
    return {"tema":"E=mc2","E_1kg_J":Ekg,"E_1g_J":Eg,"kt_TNT_por_gramo":round(kt,2),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def energia_momento():
    b=0.9; g=1/math.sqrt(1-b*b); mc2=ME*C*C/EV; E=g*mc2; pc=b*g*mc2
    ok=abs(E*E-(pc*pc+mc2*mc2))/(E*E)<1e-12
    return {"tema":"Energia-momento (E2=p2c2+m2c4)","E_eV":E,"pc_eV":pc,"mc2_eV":mc2,"identidad_ok":ok,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def adicion_velocidades():
    r=(0.9*C+0.9*C)/(1+(0.9*C)*(0.9*C)/(C*C))/C
    ok=abs(r-0.994475)<1e-6 and r<1.0
    return {"tema":"Adicion de velocidades","suma_0.9c_0.9c_frac_c":r,"nunca_supera_c":r<1.0,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def gemelos():
    b=0.8; g=1/math.sqrt(1-b*b); nave=5.0/g
    ok=abs(g-5/3)<1e-9 and abs(nave-3.0)<1e-9
    return {"tema":"Paradoja de los gemelos","beta":b,"gamma":g,"anios_tierra":5.0,"anios_nave":nave,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def doppler():
    b=0.6; f=math.sqrt((1+b)/(1-b))
    ok=abs(f-2.0)<1e-12
    return {"tema":"Doppler relativista","beta":b,"factor_frecuencia_acercamiento":f,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def ke_relativista():
    b=0.9; g=1/math.sqrt(1-b*b); mc2=ME*C*C/EV; KE=(g-1)*mc2; cl=0.5*b*b*mc2
    ok=abs(KE-661.3e3)/661.3e3<0.005 and KE>cl
    return {"tema":"Energia cinetica relativista","KE_0.9c_eV":KE,"KE_clasica_eV":cl,"ratio_rel_vs_clasica":KE/cl,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def gps():
    v=3874.0; dia=86400.0; GM=3.986004418e14; R=6.371e6; r=2.6571e7
    ts=-(v*v/(2*C*C))*dia; tg=(GM/(C*C))*(1/R-1/r)*dia; net=ts+tg
    ok=abs(ts+7.2e-6)<0.3e-6 and abs(tg-45.7e-6)<0.5e-6 and abs(net-38.5e-6)<0.6e-6
    return {"tema":"GPS (relatividad practica)","atraso_especial_s":ts,"adelanto_gravitacional_s":tg,"neto_dia_s":net,"nota":"GPS se corrige ~38.5 microsegundos/dia","verificacion":ok,"confianza":1.0 if ok else 0.5}

MODULOS=[luz,dilatacion,contraccion,emc2,energia_momento,adicion_velocidades,gemelos,doppler,ke_relativista,gps]

if __name__=="__main__":
    import json
    print(json.dumps([m() for m in MODULOS],indent=2,ensure_ascii=False))

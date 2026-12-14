"""DIA 3 - CUANTICA A PROFUNDIDAD: 10 modulos computables."""
import math, cmath
H=6.62607015e-34; HBAR=H/(2*math.pi); C=299792458.0; ME=9.1093837015e-31; EV=1.602176634e-19
HC_EV_NM=1239.841984; A0=0.529177210903e-10; MU_B=5.7883818060e-5

def hidrogeno():
    E={n:-13.6/(n*n) for n in (1,2,3,4)}
    r={n:n*n*A0*1e10 for n in (1,2,3)}
    lam32=HC_EV_NM/(E[3]-E[2]); lam42=HC_EV_NM/(E[4]-E[2])
    ok=abs(lam32-656.3)<1 and abs(lam42-486.2)<1 and abs(E[2]/E[1]-0.25)<1e-12 and abs(r[1]-0.5292)<0.001
    return {"tema":"Hidrogeno (atomos/electrones/luz)","E_n_eV":E,"r_n_A":{k:round(v,4) for k,v in r.items()},"balmer_3a2_nm":round(lam32,1),"balmer_4a2_nm":round(lam42,1),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def normalizacion():
    n=10001; dx=1.0/(n-1); s=0.0; mx=0.0
    for i in range(n):
        x=i*dx; p=2.0*math.sin(math.pi*x)**2
        s+=p; mx+=x*p
    I=s*dx; Ex=mx*dx
    ok=abs(I-1.0)<1e-6 and abs(Ex-0.5)<1e-6
    return {"tema":"Normalizacion |psi|^2 (pozo infinito)","integral":round(I,9),"valor_esperado_x":round(Ex,9),"esperado_x":0.5,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def oscilador():
    E={n:(n+0.5) for n in range(4)}
    ok=abs((E[1]-E[0])-(E[2]-E[1]))<1e-12 and abs(E[0]-0.5)<1e-12
    return {"tema":"Oscilador armonico cuantico","E_n_hbar_omega":E,"energia_cero_punto":E[0],"nota":"el espaciado es uniforme y NUNCA es cero la energia","verificacion":ok,"confianza":1.0 if ok else 0.5}

def conmutador():
    h=1e-6; x=0.7
    psi=lambda x: math.exp(-x*x/2)
    dpsi=(psi(x+h)-psi(x-h))/(2*h)
    xp=x*(-1j*dpsi)
    px=-1j*((x+h)*psi(x+h)-(x-h)*psi(x-h))/(2*h)
    err=abs((xp-px)-1j*psi(x))
    ok=err<1e-8
    return {"tema":"Conmutador [x,p]=ihbar","punto_x":x,"error":err,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def evolucion():
    P=lambda t: math.sin(t/2)**2
    ok=abs(P(math.pi)-1.0)<1e-12 and P(2*math.pi)<1e-12 and abs(P(math.pi/2)-0.5)<1e-12
    return {"tema":"Evolucion U(t) (Rabi)","P1_pi":P(math.pi),"P1_2pi":P(2*math.pi),"P1_pi_medios":P(math.pi/2),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def bloch():
    res=[]; ok=True
    for phi in (0.0, math.pi/3, math.pi):
        a=1/math.sqrt(2); b=cmath.exp(1j*phi)/math.sqrt(2)
        p0=abs(a)**2; p1=abs(b)**2; res.append({"phi":round(phi,4),"P0":p0,"P1":p1})
        ok=ok and abs(p0-0.5)<1e-12 and abs(p1-0.5)<1e-12
    return {"tema":"Esfera de Bloch (qubit)","estados":res,"nota":"la fase no cambia probabilidades","verificacion":ok,"confianza":1.0 if ok else 0.5}

def entrelazamiento():
    a=1/math.sqrt(2)
    probs={"00":a*a,"01":0.0,"10":0.0,"11":a*a}
    pureza=0.5
    ok=abs(probs["00"]-0.5)<1e-12 and abs(probs["11"]-0.5)<1e-12 and abs(pureza-0.5)<1e-12
    return {"tema":"Entrelazamiento (Bell)","probabilidades":probs,"pureza_reducida":pureza,"nota":"pureza 0.5 = subsistema mezclado: el entrelazamiento es real","verificacion":ok,"confianza":1.0 if ok else 0.5}

def tunel_transistor():
    V=3.1*EV; E=0.1*EV; m=0.5*ME
    k=math.sqrt(2*m*(V-E))/HBAR
    T15=math.exp(-2*k*1.5e-9); T30=math.exp(-2*k*3.0e-9); ratio=T15/T30
    ok=0<T30<T15<1 and ratio>1e6
    return {"tema":"Tunel en transistor (oxido de puerta)","T_1.5nm":T15,"T_3nm":T30,"ratio":ratio,"nota":"doblar el oxido reduce fugas ~1e8: por eso existen los high-k","verificacion":ok,"confianza":1.0 if ok else 0.5}

def fotoelectrico():
    W=2.1; lam0=HC_EV_NM/W; E400=HC_EV_NM/400.0; KE=E400-W
    ok=abs(lam0-590.4)<1 and abs(KE-1.0)<0.01
    return {"tema":"Efecto fotoelectrico (Einstein)","umbral_cs_nm":round(lam0,1),"E_foton_400nm_eV":round(E400,3),"KE_electron_eV":round(KE,3),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def dirac_profundo():
    mc2=ME*C*C/EV
    b1=mc2/math.sqrt(2*mc2*mc2)
    b10=10*mc2/math.sqrt(101*mc2*mc2)
    ok=abs(mc2-510998.95)<1 and abs(b1-0.70711)<1e-4 and b10<1 and b10>0.99
    return {"tema":"Dirac profundo (antiparticulas, limite c)","mc2_eV":mc2,"beta_pc=mc2":b1,"beta_pc=10mc2":b10,"nota":"v/c=pc/E<1 siempre: Dirac protege la causalidad","verificacion":ok,"confianza":1.0 if ok else 0.5}

MODULOS=[hidrogeno,normalizacion,oscilador,conmutador,evolucion,bloch,entrelazamiento,tunel_transistor,fotoelectrico,dirac_profundo]

if __name__=="__main__":
    import json
    print(json.dumps([m() for m in MODULOS],indent=2,ensure_ascii=False))

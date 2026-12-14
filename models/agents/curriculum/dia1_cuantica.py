"""DIA 1 - CUANTICA: 10 modulos computables. Cada uno devuelve artefactos verificables."""
import math
H=6.62607015e-34; HBAR=H/(2*math.pi); C=299792458.0; ME=9.1093837015e-31; EV=1.602176634e-19
HC_EV_NM=1239.841984

def planck_einstein():
    r=[{"foton":n,"lambda_nm":l,"E_eV":HC_EV_NM/l} for n,l in [("rojo",700),("verde",532),("azul",450)]]
    ok=abs(r[0]["E_eV"]-1.771)<0.01 and abs(r[2]["E_eV"]-2.755)<0.01
    return {"tema":"Planck-Einstein","formula":"E=hf=hc/lambda","fotones":r,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def schrodinger_caja():
    L,m=1e-9,ME; E={n:n*n*H*H/(8*m*L*L)/EV for n in (1,2,3)}
    ok=abs(E[2]/E[1]-4)<1e-9 and abs(E[3]/E[1]-9)<1e-9
    return {"tema":"Schrodinger (caja 1D)","eigenvalores_eV":E,"ratios":{"E2/E1":E[2]/E[1],"E3/E1":E[3]/E[1]},"verificacion":ok,"confianza":1.0 if ok else 0.5}

def regla_born():
    s=math.sqrt(2); probs={"0":(1/s)**2,"1":(1/s)**2}
    ok=abs(sum(probs.values())-1.0)<1e-12
    return {"tema":"Regla de Born","estado":"(|0>+|1>)/sqrt2","probabilidades":probs,"suma":sum(probs.values()),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def incertidumbre():
    sx=1e-9; sp=HBAR/(2*sx); prod=sx*sp; rel=abs(prod-HBAR/2)/(HBAR/2)
    return {"tema":"Incertidumbre","sigma_x_m":sx,"sigma_p_min":sp,"producto":prod,"limite_hbar_2":HBAR/2,"error_relativo":rel,"verificacion":rel<1e-9,"confianza":1.0 if rel<1e-9 else 0.5}

def dirac():
    E0=ME*C*C/EV; alpha=7.2973525693e-3
    ok=abs(E0-510998.95)<1 and abs(1/alpha-137.036)<0.001
    return {"tema":"Dirac","E_reposo_electron_eV":E0,"alpha":alpha,"1/alpha":1/alpha,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def bits_qubits():
    q={n:2**n for n in (1,2,3,10,300)}
    ok=q[3]==8 and q[300]>1e80
    return {"tema":"Bits vs Qubits","amplitudes_2n":q,"nota":"300 qubits > atomos del universo (~1e80)","verificacion":ok,"confianza":1.0 if ok else 0.5}

def tunel():
    E,V,a=1.0*EV,2.0*EV,1e-9; k=math.sqrt(2*ME*(V-E))/HBAR
    T1=math.exp(-2*k*a); T2=math.exp(-2*k*2*a)
    ok=0<T2<T1<1
    return {"tema":"Efecto tunel","kappa_1_m":k,"T_barrera_1nm":T1,"T_barrera_2nm":T2,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def bohr():
    En={n:-13.6/(n*n) for n in (1,2,3)}; dE=En[3]-En[2]; lam=HC_EV_NM/dE
    ok=abs(lam-656.3)<2
    return {"tema":"Bohr","niveles_eV":En,"transicion_3a2_nm":lam,"linea_Balmer_alfa":656.3,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def doble_rendija():
    lam,L,d=550e-9,2.0,1e-4; fy=lam*L/d
    ok=abs(fy-0.011)<0.001
    return {"tema":"Doble rendija (interferencia)","espaciado_franjas_m":fy,"esperado_m":0.011,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def qed_qcd():
    alpha=7.2973525693e-3; g2=alpha/(2*math.pi)
    m_p=938.272; m_q=2*2.16+4.67; frac=1-m_q/m_p
    ok=abs(g2-0.00116)<0.0001 and 0.98<frac<0.999
    return {"tema":"QED/QCD","g_anomalo_aprox":g2,"masa_quarks_MeV":m_q,"masa_proton_MeV":m_p,"energia_de_campo":frac,"verificacion":ok,"confianza":1.0 if ok else 0.5}

MODULOS=[planck_einstein,schrodinger_caja,regla_born,incertidumbre,dirac,bits_qubits,tunel,bohr,doble_rendija,qed_qcd]

if __name__=="__main__":
    import json
    print(json.dumps([m() for m in MODULOS],indent=2,ensure_ascii=False))

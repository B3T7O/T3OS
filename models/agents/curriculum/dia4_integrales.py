"""DIA 4 - INTEGRALES A PROFUNDIDAD v2: midpoint, multiples, gaussiana polar, divergencia, Laplace, residuos, integral cuantica."""
import math, cmath, random
PI=math.pi

def riemann_simple():
    n=200000; a,b=0.0,PI; h=(b-a)/n
    s=sum(math.sin(a+(i+0.5)*h) for i in range(n))*h
    ok=abs(s-2.0)<1e-6
    return {"tema":"Integral simple (punto medio): int_0^pi sin(x) = 2","valor":round(s,8),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def teorema_fundamental():
    n=200000; a,b=1.0,4.0; h=(b-a)/n
    s=sum(3*(a+(i+0.5)*h)**2 for i in range(n))*h
    ok=abs(s-63.0)<1e-6
    return {"tema":"Teorema fundamental: int 3x^2 [1,4] = 4^3-1^3 = 63","valor":round(s,8),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def doble_gaussiana():
    n=400; R=5.0; h=2*R/n; s=0.0
    for i in range(n):
        x=-R+(i+0.5)*h
        for j in range(n):
            y=-R+(j+0.5)*h
            s+=math.exp(-(x*x+y*y))
    I=s*h*h
    ok=abs(I-PI)<1e-3
    return {"tema":"Integral doble: int int e^-(x2+y2) = pi","valor":round(I,5),"esperado":round(PI,5),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def gaussiana_polar():
    nr,nth,R=800,720,8.0; dr=R/nr; dth=2*PI/nth; s=0.0
    for i in range(nr):
        r=(i+0.5)*dr
        for j in range(nth):
            s+=math.exp(-r*r)*r
    I=s*dr*dth
    ok=abs(I-PI)<1e-3
    return {"tema":"Gaussiana en polares (el jacobiano r hace el truco)","valor":round(I,5),"esperado":round(PI,5),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def triple_esfera():
    random.seed(42); N=500000; c=0
    for _ in range(N):
        x,y,z=random.random()*2-1,random.random()*2-1,random.random()*2-1
        if x*x+y*y+z*z<=1: c+=1
    V=8*c/N
    ok=abs(V-4*PI/3)<0.05
    return {"tema":"Triple integral: volumen esfera = 4pi/3 (Monte Carlo)","valor":round(V,4),"esperado":round(4*PI/3,4),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def cuadruple_gaussiana():
    random.seed(7); N=1000000; R=5.0; V=(2*R)**4; s=0.0
    for _ in range(N):
        x,y,z,w=(random.random()*2*R-R for _ in range(4))
        s+=math.exp(-(x*x+y*y+z*z+w*w))
    I=V*s/N
    ok=abs(I-PI*PI)<0.6
    return {"tema":"Integral cuadruple: int e^-(x2+y2+z2+w2) = pi^2","valor":round(I,3),"esperado":round(PI*PI,3),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def teorema_divergencia():
    # div F = 3 para F=(x,y,z). Integral sobre la bola unitaria = 3*(4pi/3) = 4pi.
    random.seed(3); N=1000000; s=0.0
    for _ in range(N):
        x,y,z=random.random()*2-1,random.random()*2-1,random.random()*2-1
        if x*x+y*y+z*z<=1: s+=3.0
    flujo=8.0*s/N
    ok=abs(flujo-4*PI)<0.06
    return {"tema":"Teorema de la divergencia: integral de div F en bola = 4pi","flujo":round(flujo,4),"esperado":round(4*PI,4),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def laplace():
    n=400000; T=25.0; h=T/n; s=0.0
    for i in range(n): s+=math.exp(-5.0*(i+0.5)*h)
    I=s*h
    ok=abs(I-0.2)<1e-8
    return {"tema":"Transformada de Laplace: L{e^-2t}(s=3) = 1/5","valor":round(I,9),"esperado":0.2,"verificacion":ok,"confianza":1.0 if ok else 0.5}

def residuos():
    n=400000; R=20000.0; h=2*R/n
    s=sum(1.0/(1+(-R+(i+0.5)*h)**2) for i in range(n))*h
    ok=abs(s-PI)<2e-4
    return {"tema":"Teorema de residuos: int dx/(1+x2) = pi (polos en +/-i)","valor":round(s,6),"esperado":round(PI,6),"verificacion":ok,"confianza":1.0 if ok else 0.5}

def integral_cuantica():
    n=400000; R=10.0; h=2*R/n; s=0j
    for i in range(n):
        x=-R+(i+0.5)*h
        s+=cmath.exp(-(1+1j)*x*x)
    I=s*h; esp=cmath.sqrt(cmath.pi/(1+1j))
    ok=abs(I-esp)<1e-4
    return {"tema":"Integral cuantica (Fresnel/Feynman)","valor":{"re":round(I.real,5),"im":round(I.imag,5)},"esperado":{"re":round(esp.real,5),"im":round(esp.imag,5)},"verificacion":ok,"confianza":1.0 if ok else 0.5}

MODULOS=[riemann_simple,teorema_fundamental,doble_gaussiana,gaussiana_polar,triple_esfera,cuadruple_gaussiana,teorema_divergencia,laplace,residuos,integral_cuantica]

if __name__=="__main__":
    import json
    print(json.dumps([m() for m in MODULOS],indent=2,ensure_ascii=False))

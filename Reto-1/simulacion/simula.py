"""Interprete minimo de Ladder + modelo de la escena, para probar la secuencia sin PLC."""
import re,random
from logica import *
DT=20 # ms por barrido
class PLC:
    def __init__(s):
        s.v={"S:FS":1}
        for n,_ in MEM: s.v[n]=0
        for l in (ENT,ENTR,SAL,SALN):
            for x in l: s.v[x[0]]=0
        for n,p,_ in TIM: s.v.update({n+".PRE":p,n+".ACC":p if n[:3]=="TOF" else 0,n+".DN":0,n+".EN":0,n+".TT":0})
        for n,p,_ in CNT: s.v.update({n+".PRE":p,n+".ACC":0,n+".DN":0,n+".CU":0})
        s.p={r:[s.parse(t) for _,t in l] for r,l in R.items()}
    def parse(s,t):
        t=t.rstrip(';'); pos=0
        def serie(fin):
            nonlocal pos; out=[]
            while pos<len(t):
                c=t[pos]
                if c==' ': pos+=1
                elif c in fin: return out
                elif c=='[':
                    pos+=1; ram=[]
                    while True:
                        ram.append(serie(',]')); k=t[pos]; pos+=1
                        if k==']': break
                    out.append(ram)
                else:
                    m=re.compile(r'([A-Z]+)\(([^)]*)\)').match(t,pos); assert m,(t,pos); pos=m.end(); out.append((m[1],m[2].split(',')))
            assert not fin,t; return out
        return serie('')
    def ej(s,ser,e):
        for x in ser:
            if isinstance(x,list): e=int(any([s.ej(r,e) for r in x])); continue
            o,a=x; v=s.v; g=a[0]
            if o=="XIC": e=e and v[g]
            elif o=="XIO": e=e and not v[g]
            elif o=="OTE": v[g]=int(bool(e))
            elif o=="OTL": v[g]=1 if e else v[g]
            elif o=="OTU": v[g]=0 if e else v[g]
            elif o=="ONS": q=e and not v[g]; v[g]=int(bool(e)); e=q
            elif o=="TON":
                if e: v[g+".ACC"]=min(v[g+".PRE"],v[g+".ACC"]+DT)
                else: v[g+".ACC"]=0
                v[g+".DN"]=int(bool(e) and v[g+".ACC"]>=v[g+".PRE"])
            elif o=="TOF":
                if e: v[g+".ACC"]=0; v[g+".DN"]=1
                else:
                    v[g+".ACC"]=min(v[g+".PRE"],v[g+".ACC"]+DT)
                    if v[g+".ACC"]>=v[g+".PRE"]: v[g+".DN"]=0
            elif o=="CTU":
                if e and not v[g+".CU"]: v[g+".ACC"]+=1
                v[g+".CU"]=int(bool(e)); v[g+".DN"]=int(v[g+".ACC"]>=v[g+".PRE"])
            elif o=="RES":
                if e: v[g+".ACC"]=0; v[g+".DN"]=0
            elif o=="MOV":
                if e: x_=v[g] if g in v else float(g); v[a[1]]=round(x_)
            elif o in("EQU","LES","GRT"):
                p,q=(v[z] if z in v else float(z) for z in a); e=e and (p==q if o=="EQU" else p<q if o=="LES" else p>q)
            elif o=="JSR": [s.ej(q,1) for q in s.p.get(g,[])]
            elif o=="SFR": pass
            else: raise Exception(o)
            e=int(bool(e))
        return e
    def scan(s): [s.ej(q,1) for q in s.p["Principal"]]; s.v["S:FS"]=0
class Planta:
    """Carreras y velocidad de la documentacion de Factory I/O: X 1.125 m, Z 0.625 m, 2 m/s. Retardo OPC aleatorio."""
    def __init__(s,ret=150):
        s.x=s.z=0.; s.en=[0.0]; s.sal=[]; s.agarre=None; s.fuera=0; s.caida=0; s.ret=ret; s.tb=0
        s.cola_i=[]; s.cola_o=[]; s.bot={"F_I_Start":0,"F_I_Reset":0,"F_I_Stop":1,"F_I_Emergencia":1,"F_I_Auto":1,"F_I_Perilla":5.0}; s.sin_cajas=False
    def paso(s,o,t):
        dt=DT/1000
        if o["F_Q_BandaEntrada"] and s.en: s.en=[min(1,p+dt*.6) if i==0 else p for i,p in enumerate(s.en)]
        if not s.en and not s.sin_cajas:
            s.tb+=DT
            if s.tb>1000: s.en=[0.]; s.tb=0
        tope=.45 # altura de la caja
        mx=mz=0
        tz=1. if o["F_Q_MoverZ"] else 0.; tx=1. if o["F_Q_MoverX"] else 0.
        caja_deb=(s.x<.05 and s.en and s.en[0]>=.98) or (s.x>.95 and s.sal and s.sal[-1]<.35)
        lim=tope if (caja_deb or s.agarre) else 1.
        z0=s.z; s.z=min(max(s.z+(1 if tz>s.z else -1 if tz<s.z else 0)*dt*2/.625,0),min(1,lim) if tz else 1); mz=abs(s.z-z0)>1e-6
        x0=s.x; d=tx-s.x; s.x+=max(-dt*2/1.125,min(dt*2/1.125,d)); mx=abs(s.x-x0)>1e-6
        toca=bool(caja_deb and s.z>=tope-.01) or bool(s.agarre)
        if o["F_Q_Ventosa"] and not s.agarre and caja_deb and s.z>=tope-.01 and s.x<.05: s.agarre=1; s.en.pop(0)
        if not o["F_Q_Ventosa"] and s.agarre:
            s.agarre=None
            if s.x>.95 and s.z>=tope-.01: s.sal.append(0.)
            else: s.caida+=1
        if o["F_Q_BandaSalida"]:
            s.sal=[q+dt*.45 for q in s.sal]
            n=len(s.sal); s.sal=[q for q in s.sal if q<2.4]; s.fuera+=n-len(s.sal)
        i=dict(s.bot); i.update(F_I_CajaEntrada=int(bool(s.en and s.en[0]>=.98)),F_I_CajaSalida=int(any(q<.35 for q in s.sal)),F_I_MoviendoX=int(mx),F_I_MoviendoZ=int(mz),F_I_Ventosa=int(toca))
        return i
def corre(nombre,eventos,T,ret=150,verif=None,semilla=1):
    random.seed(semilla); plc=PLC(); pl=Planta(ret); hist=[]; oq=[]; iq=[]; o={x[0]:0 for x in SAL}; prev=None; ev=sorted(eventos)
    for k in range(int(T*1000/DT)):
        t=k*DT
        while ev and ev[0][0]*1000<=t: _,n,v=ev.pop(0); (setattr(pl,n,v) if n=="sin_cajas" else pl.bot.__setitem__(n,v))
        while oq and oq[0][0]<=t: o=oq.pop(0)[1]
        i=pl.paso(o,t); iq.append((t+ret,i))
        while iq and iq[0][0]<=t: plc.v.update(iq.pop(0)[1])
        plc.scan(); act=[n for n in range(11) if plc.v[f"E{n}"]]; assert len(act)==1,(nombre,t,act)
        oq.append((t+ret,{x[0]:plc.v[x[0]] for x in SAL}))
        if act!=prev: hist.append((t/1000,act[0])); prev=act
    print(f"{nombre:58s} cuenta={plc.v['C_Cajas.ACC']} fuera={pl.fuera} caidas={pl.caida} etapa=E{prev[0]} marcha={plc.v['M_Marcha']} emerg={plc.v['M_Emergencia']} falla={plc.v['M_Falla']}")
    return plc,pl,hist
def puls(n,t,on=1): return [(t,n,on),(t+.6,n,1-on)]
if __name__=="__main__":
    ini=puls("F_I_Reset",1)
    for ret in (20,100,250):
        p,pl,h=corre(f"1 Lote de 5 en automatico, retardo {ret} ms",ini+puls("F_I_Start",3),90,ret); assert (p.v["C_Cajas.ACC"],pl.fuera,pl.caida,p.v["E10"])==(5,5,0,1)
    if 1:
        p,pl,h=corre("1b Lote, Reset y segundo lote",ini+puls("F_I_Start",3)+puls("F_I_Reset",60)+puls("F_I_Start",62),130); assert pl.fuera==10 and p.v["E10"]
        p,pl,h=corre("2 Paro en la segunda caja: termina y queda en reposo",ini+puls("F_I_Start",3)+puls("F_I_Stop",14,0),60); assert p.v["E0"] and pl.fuera==p.v["C_Cajas.ACC"]<5
        n=pl.fuera; p,pl,h=corre("2b Paro y Start otra vez: completa las 5",ini+puls("F_I_Start",3)+puls("F_I_Stop",14,0)+puls("F_I_Start",30),120); assert p.v["E10"] and pl.fuera==5
        p,pl,h=corre("3 Manual: una caja por Start",[(0,"F_I_Auto",0)]+ini+puls("F_I_Start",3)+puls("F_I_Start",30),60); assert pl.fuera==2 and p.v["E0"]
        for te in [x/4 for x in range(14,52)]:
            random.seed(1); p,pl,h=corre(f"4 Emergencia a los {te} s, Reset y Start",ini+puls("F_I_Start",3)+[(te,"F_I_Emergencia",0),(te+3,"F_I_Emergencia",1)]+puls("F_I_Reset",te+4)+puls("F_I_Start",te+6),te+100); assert p.v["E10"] and p.v["C_Cajas.ACC"]==5
        p,pl,h=corre("5 Emergencia sin Reset: Start no arranca",ini+puls("F_I_Start",3)+[(8,"F_I_Emergencia",0),(10,"F_I_Emergencia",1)]+puls("F_I_Start",11),40); assert not p.v["M_Marcha"] and p.v["M_Emergencia"]
        p,pl,h=corre("6 Sin cajas: salta la vigilancia de 15 s",ini+[(1,"sin_cajas",True)]+puls("F_I_Start",3),60); assert p.v["M_Falla"]
        for x_,n_ in ((0.,1),(.7,1),(1.,1),(2.6,3),(3.2,3),(7.,7),(10.,10)):
            p,pl,h=corre(f"8 Perilla en {x_}: lote de {n_}",[(0,"F_I_Perilla",x_)]+ini+puls("F_I_Start",3),40+16*n_); assert p.v["E10"] and pl.fuera==n_==p.v["F_Q_Lote"]==p.v["F_Q_Contador"]
        p,pl,h=corre("9 Subir la perilla a mitad de lote lo alarga",[(0,"F_I_Perilla",3.)]+ini+puls("F_I_Start",3)+[(20,"F_I_Perilla",6.)],130); assert p.v["E10"] and pl.fuera==6 and p.v["F_Q_Lote"]==6
        p,pl,h=corre("9b Bajarla por debajo de la cuenta termina con la caja en curso",[(0,"F_I_Perilla",8.)]+ini+puls("F_I_Start",3)+[(45,"F_I_Perilla",1.)],130); print("   entregadas",pl.fuera); assert p.v["E10"] and 2<=pl.fuera<8 and pl.caida==0
        p,pl,h=corre("9c Con el lote terminado responde y no arranca sola",[(0,"F_I_Perilla",1.)]+ini+puls("F_I_Start",3)+[(40,"F_I_Perilla",4.)],80); assert p.v["E10"] and pl.fuera==1 and p.v["F_Q_Lote"]==4
        p,pl,h=corre("9d Reset y Start hacen el lote nuevo",[(0,"F_I_Perilla",1.)]+ini+puls("F_I_Start",3)+[(40,"F_I_Perilla",4.)]+puls("F_I_Reset",50)+puls("F_I_Start",52),140); assert p.v["E10"] and pl.fuera==5
        p,pl,h=corre("7 Arranque del PLC sin oprimir nada",[],20); assert p.v["E0"] and not p.v["M_Marcha"]
        print("TODAS LAS PRUEBAS PASAN")

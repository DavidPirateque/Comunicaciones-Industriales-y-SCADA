from logica import *
def esc(s): return s
o=[]
def tag(n,t,d,data,deco,radix=' Radix="Decimal"'):
    o.append(f'<Tag Name="{n}" TagType="Base" DataType="{t}"{radix} Constant="false" ExternalAccess="Read/Write">\n<Description>\n<![CDATA[{d}]]>\n</Description>\n<Data Format="L5K">\n<![CDATA[{data}]]>\n</Data>\n<Data Format="Decorated">\n{deco}\n</Data>\n</Tag>')
def b(n,d): tag(n,"BOOL",d,"0",'<DataValue DataType="BOOL" Radix="Decimal" Value="0"/>')
def m(n,v,t="DINT"): return f'<DataValueMember Name="{n}" DataType="{t}"'+(' Radix="Decimal"' if t=="DINT" else '')+f' Value="{v}"/>'
T=[]
for n,f,d,c in ENT: T.append((n,lambda n=n,d=d,f=f: b(n,f"{d} [Factory I/O: {f}]")))
for n,f,d in SAL: T.append((n,lambda n=n,d=d,f=f: b(n,f"{d} [Factory I/O: {f}]")))
for n,f,d in SALN: T.append((n,lambda n=n,d=d,f=f: tag(n,"DINT",f"{d} [Factory I/O: {f}]","0",'<DataValue DataType="DINT" Radix="Decimal" Value="0"/>')))
for n,f,d,c in ENTR: T.append((n,lambda n=n,d=d,f=f: tag(n,"REAL",f"{d} [Factory I/O: {f}]","0.00000000e+000",'<DataValue DataType="REAL" Radix="Float" Value="0.0"/>',' Radix="Float"')))
for n,d in MEM: T.append((n,lambda n=n,d=d: b(n,d)))
for n,p,d in TIM: T.append((n,lambda n=n,p=p,d=d: tag(n,"TIMER",d,f"[0,{p},0]",f'<Structure DataType="TIMER">\n{m("PRE",p)}\n{m("ACC",0)}\n{m("EN",0,"BOOL")}\n{m("TT",0,"BOOL")}\n{m("DN",0,"BOOL")}\n</Structure>',"")))
for n,p,d in CNT: T.append((n,lambda n=n,p=p,d=d: tag(n,"COUNTER",d,f"[0,{p},0]",f'<Structure DataType="COUNTER">\n{m("PRE",p)}\n{m("ACC",0)}\n'+"\n".join(m(x,0,"BOOL") for x in ("CU","CD","DN","OV","UN"))+'\n</Structure>',"")))
for n,f in sorted(T,key=lambda x:x[0].lower()): f()
STEP='<Structure DataType="SFC_STEP">\n<DataValueMember Name="Status" DataType="DINT" Radix="Hex" Value="16#0020_0000"/>\n'+"\n".join(m(x,1 if x=="PauseTimer" else 0,"BOOL") for x in "X FS SA LS DN OV AlarmEn AlarmLow AlarmHigh Reset PauseTimer".split())+"\n"+"\n".join(m(x,0) for x in "PRE T TMax Count LimitLow LimitHigh".split())+'\n</Structure>'
ACT='<Structure DataType="SFC_ACTION">\n<DataValueMember Name="Status" DataType="DINT" Radix="Hex" Value="16#0020_0000"/>\n'+"\n".join(m(x,1 if x=="PauseTimer" else 0,"BOOL") for x in "A Q PauseTimer".split())+"\n"+"\n".join(m(x,0) for x in "PRE T Count".split())+'\n</Structure>'
def sfc(p,desc,acc,tr,fin):
    """Dibuja el GRAFCET como SFC. Cada transicion mira la etapa siguiente del Ladder, asi el dibujo va sincronizado."""
    S=[];TR=[];L=[];X=300; ys=lambda i:160 if i==0 else 420+(i-1)*200
    linea=lambda t:f'<STContent>\n<Line Number="0">\n<![CDATA[{t}]]>\n</Line>\n</STContent>'
    def step(i,x,y):
        S.append(f'<Step ID="{i*2}" X="{x}" Y="{y}" Operand="{p}_E{i}" HideDesc="true" DescX="{x+40}" DescY="{y-20}" DescWidth="0" InitialStep="{"true" if i==0 else "false"}" PresetUsesExpr="false" LimitHighUsesExpr="false" LimitLowUsesExpr="false" ShowActions="true">\n<Action ID="{i*2+1}" Operand="{p}_A{i}" Qualifier="NonStored" IsBoolean="false" PresetUsesExpr="false">\n<Body>\n{linea("// "+acc[i])}\n</Body>\n</Action>\n</Step>')
        tag(f"{p}_E{i}","SFC_STEP",f"Etapa {i}: {acc[i]}","[2097152,0,0,0,0,0,0]",STEP,""); tag(f"{p}_A{i}","SFC_ACTION",acc[i],"[2097152,0,0,0]",ACT,"")
    def tran(k,n,x,y,cond,d):
        TR.append(f'<Transition ID="{k}" X="{x}" Y="{y}" Operand="{p}_{n}" HideDesc="false" DescX="{x+80}" DescY="{y-20}" DescWidth="0">\n<Condition>\n{linea(cond)}\n</Condition>\n</Transition>'); b(f"{p}_{n}",d)
    for i in range(10): step(i,X,ys(i))
    for i in range(9): tran(30+i,f"T{i}",X,ys(i)+100,f"E{i+1}",tr[i])
    y=ys(9); x2,x3=X+620,X+1240
    step(10,x2,y+300)
    tran(40,"T9a",X,y+180,"E1",fin[0]); tran(41,"T9b",x2,y+180,"E10",fin[1]); tran(42,"T9c",x3,y+180,"E0",fin[2]); tran(43,"T10",x2,y+400,"E0",fin[3])
    B=[f'<Branch ID="50" Y="80" BranchType="Selection" BranchFlow="Converge">\n<Leg ID="51"/>\n<Leg ID="52"/>\n</Branch>',
       f'<Branch ID="53" Y="340" BranchType="Selection" BranchFlow="Converge">\n<Leg ID="54"/>\n<Leg ID="55"/>\n</Branch>',
       f'<Branch ID="56" Y="{y+100}" BranchType="Selection" BranchFlow="Diverge" Priority="Default">\n<Leg ID="57"/>\n<Leg ID="58"/>\n<Leg ID="59"/>\n</Branch>']
    lk=[(50,0),(0,30),(30,54),(53,2)]
    for i in range(1,9): lk+=[(2*i,30+i),(30+i,2*i+2)]
    lk+=[(18,56),(57,40),(58,41),(59,42),(40,55),(41,20),(20,43),(43,51),(42,52)]
    D=[f'<DirectedLink FromID="{a}" ToID="{c}" Show="true"/>' for a,c in lk]
    tb=f'<TextBox ID="60" X="{X+460}" Y="60" Width="0">\n<Text>\n<![CDATA[{desc}]]>\n</Text>\n</TextBox>'
    return '<SFCContent SheetSize="Tabloid - 11 x 17 in" SheetOrientation="Portrait" StepName="Step" TransitionName="Tran" ActionName="Action" StopName="Stop">\n'+"\n".join(S+TR+B+D+[tb])+'\n</SFCContent>'
RS={n:sfc(*v) for n,v in NIVELES.items()}
import re as _re
o.sort(key=lambda t:_re.search('Name="([^"]*)"',t)[1].lower())
tags="\n".join(o); rs=[f'<Routine Name="{n}" Type="SFC">\n<Description>\n<![CDATA[{NIVELES[n][1]}]]>\n</Description>\n{c}\n</Routine>' for n,c in RS.items()]
for r,l in R.items():
    rs.append(f'<Routine Name="{r}" Type="RLL">\n<RLLContent>')
    for i,(c,t) in enumerate(l):
        rs.append(f'<Rung Number="{i}" Type="N">'+(f'\n<Comment>\n<![CDATA[{c}]]>\n</Comment>' if c else '')+f'\n<Text>\n<![CDATA[{t}]]>\n</Text>\n</Rung>')
    rs.append('</RLLContent>\n</Routine>')
x=f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<RSLogix5000Content SchemaRevision="1.0" SoftwareRevision="32.00" TargetName="{PROG}" TargetType="Program" TargetClass="Standard" ContainsContext="true" Owner="David Pirateque" ExportDate="Wed Dec 23 14:00:00 2026" ExportOptions="References NoRawData L5KData DecoratedData Context Dependencies ForceProtectedEncoding AllProjDocTrans">
<Controller Use="Context" Name="RetoPLC">
<Programs Use="Context">
<Program Use="Target" Name="{PROG}" TestEdits="false" MainRoutineName="Principal" Disabled="false" Class="Standard" UseAsFolder="false">
<Description>
<![CDATA[Reto PLC - Control discreto. Escena Pick & Place (Basic) de Factory I/O.]]>
</Description>
<Tags>
{tags}
</Tags>
<Routines>
{chr(10).join(rs)}
</Routines>
</Program>
</Programs>
</Controller>
</RSLogix5000Content>
'''
open("PickPlace.L5X","w",encoding="utf-8",newline="\r\n").write(x)
import xml.etree.ElementTree as ET; ET.fromstring(x.encode()); print("ok",len(T),"tags",sum(map(len,R.values())),"renglones")

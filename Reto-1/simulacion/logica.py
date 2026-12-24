"""Lógica del Reto PLC (Pick & Place Basic). Única fuente: de aquí salen el L5X, la simulación y los diagramas."""
PROG = "PickPlace"
ENT = [  # tag PLC, tag Factory I/O, descripción, contacto
 ("F_I_CajaEntrada","Item at entry","Caja en la posición de toma","NA"),
 ("F_I_CajaSalida","Item at exit","Caja en la posición de entrega","NA"),
 ("F_I_MoviendoX","Moving X","Brazo en movimiento horizontal","NA"),
 ("F_I_MoviendoZ","Moving Z","Brazo en movimiento vertical","NA"),
 ("F_I_Ventosa","Item detected","La ventosa toca una caja","NA"),
 ("F_I_Start","Start","Pulsador de marcha","NA"),
 ("F_I_Reset","Reset","Pulsador de rearme","NA"),
 ("F_I_Stop","Stop","Pulsador de paro (1 = sin oprimir)","NC"),
 ("F_I_Emergencia","Emergency stop","Hongo de emergencia (1 = sin oprimir)","NC"),
 ("F_I_Auto","Auto","Selector en automático","NA"),
]
SAL = [
 ("F_Q_BandaEntrada","Entry conveyor","Banda de entrada"),
 ("F_Q_BandaSalida","Exit conveyor","Banda de salida"),
 ("F_Q_MoverX","Move X","Brazo hacia la salida (0 = regresa)"),
 ("F_Q_MoverZ","Move Z","Brazo abajo (0 = sube)"),
 ("F_Q_Ventosa","Grab","Vacío de la ventosa"),
 ("F_Q_LuzStart","Start light","Piloto verde: en marcha"),
 ("F_Q_LuzReset","Reset light","Piloto: espera Reset"),
 ("F_Q_LuzStop","Stop light","Piloto rojo: paro pedido o alarma"),
]
ENTR = [("F_I_Perilla","Batch knob","Perilla: tamaño del lote, 1 a 10","0--10 V")]
SALN = [("F_Q_Contador","Counter","Cajas entregadas en el lote"),("F_Q_Lote","Batch size","Tamaño del lote")]
MEM = [("M_Reinicio","Orden de volver a la etapa inicial"),("M_Emergencia","Emergencia memorizada"),("M_Falla","Etapa sin avanzar en 15 s"),
 ("M_Alarma","Emergencia o falla"),("M_Marcha","Permiso para avanzar de etapa"),("M_Paro","Paro pedido: termina la caja en curso"),
 ("M_FinCiclo","Brazo de regreso y caja evacuada"),("ONS_Start","Flanco del pulsador Start")]
ETAPAS = ["Reposo","Traer caja","Bajar a tomar","Agarrar","Subir con caja","Avanzar con caja","Bajar a entregar","Soltar","Subir vacío","Regresar y evacuar","Lote completo"]
MEM += [(f"E{i}",f"Etapa {i}: {n}") for i,n in enumerate(ETAPAS)]
MEM += [(f"T{i}",f"Transición {i} cumplida") for i in range(9)]
MEM += [("T9_Repite","Fin de ciclo: va por otra caja"),("T9_Reposo","Fin de ciclo: vuelve a reposo"),("T9_Lote","Fin de ciclo: última caja"),("T_Alguna","Se cumplió alguna transición")]
TIM = [("TON_Vigilancia",15000,"Tiempo máximo por etapa"),("TON_E3",500,"Asegurar el vacío"),("TON_E4",600,"Tiempo mínimo de subida"),("TON_E5",800,"Tiempo mínimo de avance"),
 ("TON_E6",600,"Tiempo mínimo de bajada"),("TON_E7",500,"Asegurar que suelta"),("TON_E8",600,"Tiempo mínimo de subida"),("TON_E9",800,"Tiempo mínimo de regreso"),
 ("TOF_Salida",12000,"Tiempo extra de la banda de salida"),("TON_Parpadeo1",500,"Parpadeo, medio ciclo"),("TON_Parpadeo2",500,"Parpadeo, medio ciclo")]
CNT = [("C_Cajas",5,"Cajas del lote")]

R = {}
R["Principal"] = [("Nivel 3, llamado en orden: primero se leen los mandos, después se evalúan las transiciones, luego cambian las etapas y al final se escriben las salidas.",
  f"JSR({n},0);") if i==0 else ("",f"JSR({n},0);") for i,n in enumerate(["N3_0_Mandos","N3_1_Transiciones","N3_2_Etapas","N3_3_Salidas"])]
R["Principal"] += [
 ("Los GRAFCET de niveles 1 y 2 solo muestran la secuencia: siguen a las etapas del Ladder y no mueven nada. Con el reinicio vuelven a la etapa 0.","XIC(M_Reinicio)SFR(N1_Funcional,N1_E0)SFR(N2_Tecnologico,N2_E0);"),
 ("","JSR(N1_Funcional,0);"),("","JSR(N2_Tecnologico,0);"),
]
R["N3_0_Mandos"] = [
 ("Reinicio: al encender el PLC, o con Reset si la máquina está detenida y el hongo está suelto.","[XIC(S:FS) ,XIC(F_I_Reset)XIC(F_I_Emergencia)XIO(M_Marcha) ]OTE(M_Reinicio);"),
 ("El reinicio borra las alarmas, el paro y la cuenta.","XIC(M_Reinicio)OTU(M_Emergencia)OTU(M_Falla)OTU(M_Paro)OTU(M_Marcha)RES(C_Cajas);"),
 ("Emergencia: el hongo es normalmente cerrado, por eso se mira cuando la entrada cae a 0. Queda memorizada.","XIO(F_I_Emergencia)OTL(M_Emergencia);"),
 ("Vigilancia: si en marcha pasan 15 s sin cambiar de etapa, algo se trabó.","XIC(M_Marcha)XIO(T_Alguna)TON(TON_Vigilancia,?,?);"),
 ("","XIC(TON_Vigilancia.DN)OTL(M_Falla);"),
 ("Alarma general.","[XIC(M_Emergencia) ,XIC(M_Falla) ]OTE(M_Alarma);"),
 ("Marcha: solo en reposo, sin alarma y con el paro suelto. El ONS obliga a oprimir de nuevo para cada arranque.","XIC(F_I_Start)ONS(ONS_Start)XIC(E0)XIO(M_Alarma)XIC(F_I_Stop)OTL(M_Marcha);"),
 ("La alarma quita el permiso de avanzar: la secuencia se congela.","XIC(M_Alarma)OTU(M_Marcha);"),
 ("Paro: queda pedido y se atiende al terminar la caja en curso.","XIO(F_I_Stop)XIC(M_Marcha)OTL(M_Paro);"),
 ("Tamaño del lote: siempre es el que marca la perilla. Se puede cambiar en cualquier momento.","MOV(F_I_Perilla,C_Cajas.PRE);"),
 ("El lote queda siempre entre 1 y 10 cajas.","LES(C_Cajas.PRE,1)MOV(1,C_Cajas.PRE);"),
 ("","GRT(C_Cajas.PRE,10)MOV(10,C_Cajas.PRE);"),
]
def esp(e): return (f"", f"XIC(E{e})TON(TON_E{e},?,?);")
R["N3_1_Transiciones"] = [("Tiempos por etapa. En los movimientos dan tiempo a que llegue la señal Moving antes de mirar que se apague.", "XIC(E3)TON(TON_E3,?,?);")]+[esp(e) for e in (4,5,6,7,8,9)]+[
 ("T0: hay permiso de marcha.","XIC(M_Marcha)XIC(E0)OTE(T0);"),
 ("T1: caja en la toma y entrega libre.","XIC(M_Marcha)XIC(E1)XIC(F_I_CajaEntrada)XIO(F_I_CajaSalida)OTE(T1);"),
 ("T2: la ventosa tocó la caja.","XIC(M_Marcha)XIC(E2)XIC(F_I_Ventosa)OTE(T2);"),
 ("T3: vacío asegurado.","XIC(M_Marcha)XIC(E3)XIC(TON_E3.DN)OTE(T3);"),
 ("T4: brazo arriba.","XIC(M_Marcha)XIC(E4)XIC(TON_E4.DN)XIO(F_I_MoviendoZ)OTE(T4);"),
 ("T5: brazo sobre la salida.","XIC(M_Marcha)XIC(E5)XIC(TON_E5.DN)XIO(F_I_MoviendoX)OTE(T5);"),
 ("T6: brazo abajo con la caja.","XIC(M_Marcha)XIC(E6)XIC(TON_E6.DN)XIO(F_I_MoviendoZ)OTE(T6);"),
 ("T7: caja suelta.","XIC(M_Marcha)XIC(E7)XIC(TON_E7.DN)OTE(T7);"),
 ("T8: brazo arriba vacío.","XIC(M_Marcha)XIC(E8)XIC(TON_E8.DN)XIO(F_I_MoviendoZ)OTE(T8);"),
 ("Fin de ciclo: brazo de regreso y caja fuera de la entrega.","XIC(M_Marcha)XIC(E9)XIC(TON_E9.DN)XIO(F_I_MoviendoX)XIO(F_I_CajaSalida)OTE(M_FinCiclo);"),
 ("Divergencia en O: las tres salidas se excluyen entre sí. Primera: era la última caja.","XIC(M_FinCiclo)XIC(C_Cajas.DN)OTE(T9_Lote);"),
 ("Segunda: hay paro pedido o el selector está en manual (una caja por Start).","XIC(M_FinCiclo)XIO(C_Cajas.DN)[XIC(M_Paro) ,XIO(F_I_Auto) ]OTE(T9_Reposo);"),
 ("Tercera: automático y sin paro, va por otra caja.","XIC(M_FinCiclo)XIO(C_Cajas.DN)XIO(M_Paro)XIC(F_I_Auto)OTE(T9_Repite);"),
 ("Sirve para reiniciar la vigilancia en cada cambio de etapa.","["+" ,".join(f"XIC({t})" for t in [f"T{i}" for i in range(9)]+["M_FinCiclo"])+" ]OTE(T_Alguna);"),
]
R["N3_2_Etapas"] = [
 ("Reinicio: apaga todas las etapas y enciende la inicial.","XIC(M_Reinicio)"+"".join(f"OTU(E{i})" for i in range(1,11))+"OTL(E0);")]+[
 ("Cada transición apaga su etapa y enciende la siguiente." if i==0 else "",f"XIC(T{i})OTU(E{i})OTL(E{i+1});") for i in range(9)]+[
 ("Va por otra caja.","XIC(T9_Repite)OTU(E9)OTL(E1);"),
 ("Vuelve a reposo y quita la marcha.","XIC(T9_Reposo)OTU(E9)OTL(E0)OTU(M_Marcha)OTU(M_Paro);"),
 ("Lote completo: espera Reset.","XIC(T9_Lote)OTU(E9)OTL(E10)OTU(M_Marcha)OTU(M_Paro);"),
 ("Cuenta la caja al soltarla.","XIC(T7)CTU(C_Cajas,?,?);"),
]
R["N3_3_Salidas"] = [
 ("Las bandas solo andan con permiso de marcha. La de entrada para cuando la caja llega a la toma.","XIC(E1)XIC(M_Marcha)XIO(F_I_CajaEntrada)OTE(F_Q_BandaEntrada);"),
 ("La de salida se pide en E9 para evacuar y en E1 por si quedó una caja. El TOF la deja andar 12 s más para que la caja llegue al final.","[XIC(E1) ,XIC(E9) ]XIC(M_Marcha)TOF(TOF_Salida,?,?);"),
 ("Nunca anda con alarma ni mientras el brazo entrega.","XIC(TOF_Salida.DN)XIO(M_Alarma)XIO(E6)XIO(E7)OTE(F_Q_BandaSalida);"),
 ("El brazo no depende de la marcha: en una emergencia conserva su posición y no suelta la caja.","[XIC(E2) ,XIC(E3) ,XIC(E6) ,XIC(E7) ]OTE(F_Q_MoverZ);"),
 ("","[XIC(E5) ,XIC(E6) ,XIC(E7) ,XIC(E8) ]OTE(F_Q_MoverX);"),
 ("","[XIC(E3) ,XIC(E4) ,XIC(E5) ,XIC(E6) ]OTE(F_Q_Ventosa);"),
 ("Parpadeo de 1 s.","XIO(TON_Parpadeo2.DN)TON(TON_Parpadeo1,?,?);"),
 ("","XIC(TON_Parpadeo1.DN)TON(TON_Parpadeo2,?,?);"),
 ("Pilotos.","XIC(M_Marcha)OTE(F_Q_LuzStart);"),
 ("","[XIC(M_Paro) ,XIC(M_Alarma)XIC(TON_Parpadeo1.DN) ]OTE(F_Q_LuzStop);"),
 ("","[XIC(E10) ,XIC(M_Alarma)XIC(F_I_Emergencia)XIC(TON_Parpadeo1.DN) ]OTE(F_Q_LuzReset);"),
 ("Tablero: cajas que van y tamaño del lote.","MOV(C_Cajas.ACC,F_Q_Contador);"),
 ("","MOV(C_Cajas.PRE,F_Q_Lote);"),
]

# ---- GRAFCET de niveles 1 y 2 (rutinas SFC). Orden: 11 acciones; receptividades T0..T8; fin: repite, lote, reposo, reset
NIVELES = {
 "N1_Funcional": ("N1","GRAFCET de nivel 1: descripción funcional",
  ["Esperar la orden de marcha","Traer una caja hasta el punto de toma","Bajar el brazo hasta la caja","Sujetar la caja","Subir la caja","Llevar la caja sobre la salida","Bajar la caja","Soltar la caja y contarla","Subir el brazo vacío","Regresar el brazo y evacuar la caja","Avisar lote completo"],
  ["Orden de marcha","Caja en la toma y salida libre","El brazo toca la caja","Caja sujeta","Brazo arriba","Brazo sobre la salida","Brazo abajo","Caja suelta","Brazo arriba"],
  ["Faltan cajas","Última caja","Paro o modo manual","Orden de rearme"]),
 "N2_Tecnologico": ("N2","GRAFCET de nivel 2: descripción tecnológica",
  ["Todo apagado","Banda de entrada; banda de salida","Eje Z abajo","Eje Z abajo; vacío de la ventosa","Vacío de la ventosa","Vacío; eje X adelante","Vacío; eje X adelante; eje Z abajo","Eje X adelante; eje Z abajo; contador +1","Eje X adelante","Banda de salida","Piloto Reset"],
  ["Pulsador Start y sin alarma","Fotocelda de toma y no fotocelda de entrega","Detector de la ventosa","0,5 s","0,6 s y eje Z quieto","0,8 s y eje X quieto","0,6 s y eje Z quieto","0,5 s","0,6 s y eje Z quieto"],
  ["Fin, cuenta < lote, Auto y sin paro","Fin y cuenta = lote","Fin, cuenta < lote y (paro o Manual)","Pulsador Reset"]),
}

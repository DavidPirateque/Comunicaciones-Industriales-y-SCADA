MODULE Gemelo_Real
    !================================================================
    ! Reto Final SCADA UNAL 2026-2 · GEMELO DIGITAL · IRC5 REAL de Abel (sin pinza)
    ! Publica los ENCODERS (ejes 1..6) en UNA sola variable (sEjes) para que el
    ! SCADA la lea con UNA petición OPC UA (IoT Gateway) -> no satura el controlador.
    ! Formato: "j1;j2;j3;j4;j5;j6;pinza;seq"   (grados, 2 decimales)
    !
    ! USO:
    !   1) Cargar este módulo en T_ROB1 (nombre del módulo: Gemelo_Real).
    !   2) Llamar  Iniciar_Gemelo;  UNA vez al inicio de su main (antes del ciclo).
    !   3) En la rutina de Abel, llamar  Registrar_Entrega;  justo DESPUÉS de soltar/entregar el cubo.
    !================================================================
    PERS string sEjes:="0;0;0;0;0;0;0;0";
    PERS num nEntregas:=0;
    VAR intnum iGemelo;
    VAR num nSeq:=0;
    VAR num pUlt:=-1;
    VAR jointtarget jtUlt;

    PROC Iniciar_Gemelo()
        IDelete iGemelo;
        CONNECT iGemelo WITH tGemelo;
        ! 0.2 s: el SCADA lee como máximo a 4 Hz; actualizar más rápido no aporta
        ITimer 0.2,iGemelo;
    ENDPROC

    PROC Registrar_Entrega()
        ! El SCADA detecta el incremento y emite una pieza en Factory IO
        nEntregas:=nEntregas+1;
    ENDPROC

    TRAP tGemelo
        VAR jointtarget jt;
        VAR num p:=0;
        jt:=CJointT();
        ! solo se reescribe la variable si algún eje se movió más de 0.1° o cambió la herramienta
        IF Abs(jt.robax.rax_1-jtUlt.robax.rax_1)>0.1 OR Abs(jt.robax.rax_2-jtUlt.robax.rax_2)>0.1
            OR Abs(jt.robax.rax_3-jtUlt.robax.rax_3)>0.1 OR Abs(jt.robax.rax_4-jtUlt.robax.rax_4)>0.1
            OR Abs(jt.robax.rax_5-jtUlt.robax.rax_5)>0.1 OR Abs(jt.robax.rax_6-jtUlt.robax.rax_6)>0.1 OR p<>pUlt THEN
            nSeq:=(nSeq+1) MOD 10000;
            sEjes:=NumToStr(jt.robax.rax_1,2)+";"+NumToStr(jt.robax.rax_2,2)+";"+NumToStr(jt.robax.rax_3,2)+";"
                  +NumToStr(jt.robax.rax_4,2)+";"+NumToStr(jt.robax.rax_5,2)+";"+NumToStr(jt.robax.rax_6,2)+";"
                  +NumToStr(p,0)+";"+NumToStr(nSeq,0);
            jtUlt:=jt;
            pUlt:=p;
        ENDIF
    ENDTRAP
ENDMODULE

MODULE Gemelo_Virtual
    !================================================================
    ! Reto Final SCADA UNAL 2026-2 · GEMELO DIGITAL · controlador VIRTUAL de Caín (RobotStudio)
    ! Node-RED escribe sRef = "j1;j2;j3;j4;j5;j6;pinza;seq" con los encoders del robot REAL
    ! y este programa mueve el robot virtual a esos ejes. La pinza (DO_05) activa el
    ! componente inteligente de RobotStudio que toma/suelta el bloque.
    !
    ! USO: cargar en T_ROB1, mover el PP a  main_gemelo  y dar Play.
    !      En RobotStudio pulse Simulación > Reproducir para que los bloques se muevan.
    !      El robot espera quieto hasta que Node-RED reciba el primer dato del robot real.
    !================================================================
    PERS string sRef:="";
    PERS num nRecibidos:=0;
    VAR num v{8};
    VAR string sUlt:="";
    VAR jointtarget jt;
    CONST speeddata vGemelo:=[2000,500,5000,1000];

    PROC main_gemelo()
        jt:=CJointT();
        TPWrite "Gemelo: esperando datos del robot real...";
        WaitUntil sRef<>"";
        TPWrite "Gemelo: sincronizado con el robot real";
        WHILE TRUE DO
            IF sRef<>sUlt THEN
                sUlt:=sRef;
                IF Parsear(sUlt) THEN
                    jt.robax.rax_1:=v{1};
                    jt.robax.rax_2:=v{2};
                    jt.robax.rax_3:=v{3};
                    jt.robax.rax_4:=v{4};
                    jt.robax.rax_5:=v{5};
                    jt.robax.rax_6:=v{6};
                    IF v{7}=1 THEN
                        SetDO DO_05,1;
                    ELSE
                        SetDO DO_05,0;
                    ENDIF
                    nRecibidos:=nRecibidos+1;
                    ! z10: trayectoria suave entre muestras (puede aparecer el aviso 50024 de esquina; es normal)
                    MoveAbsJ jt,vGemelo,z10,tool0;
                ENDIF
            ELSE
                WaitTime 0.05;
            ENDIF
        ENDWHILE
    ENDPROC

    ! Separa "a;b;c;..." en v{1..8}. Exige al menos los 6 ejes.
    FUNC bool Parsear(string s)
        VAR num ini:=1;
        VAR num pos;
        VAR num k:=1;
        VAR bool ok;
        VAR num largo;
        largo:=StrLen(s);
        v{7}:=0;
        v{8}:=0;
        WHILE k<=8 AND ini<=largo DO
            pos:=StrFind(s,ini,";");
            ok:=StrToVal(StrPart(s,ini,pos-ini),v{k});
            IF NOT ok RETURN FALSE;
            ini:=pos+1;
            k:=k+1;
        ENDWHILE
        RETURN k>6;
    ENDFUNC
ENDMODULE

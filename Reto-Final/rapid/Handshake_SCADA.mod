MODULE Handshake_SCADA
    !======================================================================
    ! Handshake con el proceso (Factory I/O + PLC) a través del SCADA
    ! Reto Final SCADA UNAL 2026-2 · Alternativa B · Robot CAÍN (maestro)
    !
    ! Señales virtuales a crear en el IRC5 (Configuración > I/O System > Signal,
    ! sin dispositivo asignado). El ABB IoT Gateway las publica solo por OPC UA;
    ! no hay que configurar tags en el gateway, solo agregar el controlador:
    !   DI_START  (Digital Input)  <- Node-RED escribe (PLC solicita ciclo)
    !   DO_READY  (Digital Output) -> robot listo para un ciclo
    !   DO_BUSY   (Digital Output) -> robot ejecutando la rutina
    !   DO_DONE   (Digital Output) -> rutina terminada (confirmación)
    !
    ! Secuencia: READY=1 -> (START=1) -> READY=0, BUSY=1 -> rutina -> BUSY=0,
    !            DONE=1 durante 1 s -> DONE=0, READY=1
    ! Node-RED baja START en cuanto ve BUSY; el PLC usa el flanco de DONE.
    ! No reemplaza el Module1 real: solo envuelve el ciclo existente.
    !======================================================================

    PROC Ciclo_Con_SCADA()
        ! Estado inicial seguro
        SetDO DO_BUSY, 0;
        SetDO DO_DONE, 0;
        SetDO DO_READY, 1;

        ! 1) Esperar la orden START del proceso
        WaitDI DI_START, 1;

        ! 2) Confirmar que el robot tomó la orden
        SetDO DO_READY, 0;
        SetDO DO_BUSY, 1;

        ! 3) Rutina existente: tomar el bloque, entregarlo a Abel (sockets
        !    R1_LISTO / R2_LISTO / HECHO) y devolverlo a la banda.
        Ciclo_Celda;          ! <- nombre de su rutina actual en Module1

        ! 4) Confirmar ejecución
        SetDO DO_BUSY, 0;
        SetDO DO_DONE, 1;
        WaitTime 1;
        SetDO DO_DONE, 0;
    ENDPROC

    ! Ejemplo de main:
    ! PROC main()
    !     IniciarComunicacion;
    !     WHILE TRUE DO
    !         Ciclo_Con_SCADA;
    !     ENDWHILE
    ! ENDPROC
ENDMODULE

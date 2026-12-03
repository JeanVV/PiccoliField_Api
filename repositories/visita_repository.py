class VisitaRepository:
    def __init__(self, connection):
        self.connection = connection

    def registrar_cierre(
        self,
        id_cliente,
        id_vendedor,
        resultado,
        observacion,
        latitud,
        longitud,
        fecha_hora_cierre,
        fecha_reprogramada,
    ):
        cursor = self.connection.cursor()
        try:
            cursor.execute(
                "SELECT idProspectos FROM PROSPECTOS WHERE idProspectos = %s FOR UPDATE",
                (id_cliente,),
            )
            if not cursor.fetchone():
                raise ValueError(f"No existe el prospecto con ID {id_cliente}")

            cursor.execute(
                """
                INSERT INTO CIERRES_VISITA (
                    id_cliente,
                    id_vendedor,
                    resultado,
                    observacion,
                    latitud,
                    longitud,
                    fecha_hora_cierre,
                    fecha_reprogramada
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    id_cliente,
                    id_vendedor,
                    resultado,
                    observacion,
                    latitud,
                    longitud,
                    fecha_hora_cierre,
                    fecha_reprogramada,
                ),
            )
            id_cierre = cursor.lastrowid

            estados_prospecto = {
                "VENTA": "CONVERTIDO",
                "SIN_INTERES": "DESCARTADO",
                "REPROGRAMADA": "EN_NEGOCIACION",
            }
            nuevo_estado = estados_prospecto[resultado]
            cursor.execute(
                """
                UPDATE PROSPECTOS
                SET estado = %s,
                    fecha_cierre = CASE WHEN %s = 'EN_NEGOCIACION' THEN NULL ELSE NOW() END
                WHERE idProspectos = %s
                """,
                (nuevo_estado, nuevo_estado, id_cliente),
            )

            self.connection.commit()
            return {
                "idCierre": id_cierre,
                "idCliente": id_cliente,
                "resultado": resultado,
            }
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

    def obtener_tokens_supervisores(self):
        cursor = self.connection.cursor()
        try:
            cursor.execute("""
                SELECT DISTINCT ud.fcm_token
                FROM USUARIO_DISPOSITIVO ud
                INNER JOIN USUARIOS u ON u.idUsuario = ud.idUsuario
                WHERE u.rol IN ('SUPERVISOR', 'ADMINISTRADOR')
                  AND ud.activo = 1
                  AND ud.fcm_token IS NOT NULL
                  AND ud.fcm_token != ''
                """)
            rows = cursor.fetchall() or []
            tokens = []
            for r in rows:
                token = r["fcm_token"] if isinstance(r, dict) else r[0]
                if token and str(token).strip():
                    tokens.append(str(token).strip())
            return tokens
        finally:
            cursor.close()

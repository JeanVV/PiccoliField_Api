from datetime import datetime, timedelta, timezone
from math import isfinite

from database import get_connection
from repositories.visita_repository import VisitaRepository
from services.fcm_service import FCMService

_PERU_TZ = timezone(timedelta(hours=-5))
_RESULTADOS_VALIDOS = {"VENTA", "SIN_INTERES", "REPROGRAMADA"}
_ERROR_FECHA_REPROGRAMADA = (
    "La fecha de reprogramación debe ser posterior a la fecha actual"
)


def _parsear_fecha(valor, nombre_campo):
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"El campo '{nombre_campo}' es obligatorio")

    fecha = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
    if fecha.tzinfo is not None:
        fecha = fecha.astimezone(_PERU_TZ).replace(tzinfo=None)
    return fecha


class VisitaService:
    def registrar_cierre(self, payload):
        try:
            id_cliente = int(payload["idCliente"])
            id_vendedor = int(payload["idVendedor"])
            resultado = str(payload["resultado"]).strip().upper()
            observacion = payload.get("observacion", "")
            latitud = float(payload["latitud"])
            longitud = float(payload["longitud"])
            fecha_hora_cierre = _parsear_fecha(
                payload["fechaHoraCierre"], "fechaHoraCierre"
            )

            if id_cliente <= 0 or id_vendedor <= 0:
                raise ValueError("idCliente e idVendedor deben ser mayores que cero")
            if resultado not in _RESULTADOS_VALIDOS:
                raise ValueError(
                    "resultado debe ser VENTA, SIN_INTERES o REPROGRAMADA"
                )
            if (
                not isfinite(latitud)
                or not isfinite(longitud)
                or not -90 <= latitud <= 90
                or not -180 <= longitud <= 180
            ):
                raise ValueError("Las coordenadas geográficas no son válidas")
            if not isinstance(observacion, str):
                raise ValueError("observacion debe ser texto")

            fecha_reprogramada = None
            if resultado == "REPROGRAMADA":
                try:
                    fecha_reprogramada = _parsear_fecha(
                        payload.get("fechaReprogramada"), "fechaReprogramada"
                    )
                except (TypeError, ValueError):
                    return None, _ERROR_FECHA_REPROGRAMADA, 400

                ahora_peru = datetime.now(timezone.utc).astimezone(_PERU_TZ).replace(
                    tzinfo=None
                )
                if fecha_reprogramada <= ahora_peru:
                    return None, _ERROR_FECHA_REPROGRAMADA, 400

        except (KeyError, TypeError, ValueError, OverflowError) as error:
            return None, str(error), 400

        connection = get_connection()
        try:
            repository = VisitaRepository(connection)
            cierre = repository.registrar_cierre(
                id_cliente=id_cliente,
                id_vendedor=id_vendedor,
                resultado=resultado,
                observacion=observacion.strip(),
                latitud=latitud,
                longitud=longitud,
                fecha_hora_cierre=fecha_hora_cierre,
                fecha_reprogramada=fecha_reprogramada,
            )

            if resultado == "VENTA":
                mensaje = (
                    f"🎉 Nueva Venta Registrada para el cliente ID {id_cliente} "
                    f"por el vendedor ID {id_vendedor}"
                )
                try:
                    tokens = repository.obtener_tokens_supervisores()
                    envios = []
                    for token in tokens:
                        ok, detalle = FCMService.enviar_a_token(
                            fcm_token=token,
                            titulo="Nueva venta registrada",
                            mensaje=mensaje,
                        )
                        envios.append(
                            {
                                "token": f"{token[:12]}...",
                                "enviado": bool(ok),
                                "detalle": detalle,
                            }
                        )
                    cierre["notificacion"] = {
                        "tokens": len(tokens),
                        "enviados": sum(1 for envio in envios if envio["enviado"]),
                        "detalle": envios,
                    }
                except Exception as error:
                    cierre["notificacion"] = {
                        "error": f"No se pudo completar la notificación: {error}"
                    }

            return cierre, "Cierre de visita registrado correctamente", 201
        except ValueError as error:
            return None, str(error), 404
        except Exception as error:
            return None, f"Error al registrar el cierre de visita: {error}", 500
        finally:
            connection.close()

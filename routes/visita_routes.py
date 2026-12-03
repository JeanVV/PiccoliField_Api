from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from services.visita_service import VisitaService
from utils.response import error_response, success_response

visita_bp = Blueprint("visitas", __name__)
visita_service = VisitaService()


@visita_bp.route("/api/visitas/cierre", methods=["POST"])
@jwt_required()
def registrar_cierre_visita():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("El cuerpo de la solicitud debe ser un JSON válido", 400)

    data, message, http_code = visita_service.registrar_cierre(payload)
    if data is None:
        return error_response(message, http_code)
    return success_response(data, message, http_code)

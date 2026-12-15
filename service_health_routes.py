"""Service health API route."""

from flask import jsonify

from service_health_service import build_health_snapshot


def register_service_health_routes(bp, login_required, service_status):
    @bp.route('/api/service-health')
    @login_required
    def service_health():
        return jsonify(build_health_snapshot(service_status))

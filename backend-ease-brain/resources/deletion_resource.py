from datetime import datetime

from flask import request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_restful import Resource

from extensions import db
from models.deletion_request import DeletionRequest
from services.deletion_service import (
    DeletionPolicyError,
    create_hold,
    create_request,
    execute_request,
    release_hold,
    review_request,
)
from utils.auth_helpers import user_is_admin


def _error(exc):
    return {"error": str(exc)}, 400


class DeletionRequestResource(Resource):
    @jwt_required()
    def get(self, request_id=None):
        actor_id = int(get_jwt_identity())
        if request_id is not None:
            deletion_request = db.session.get(DeletionRequest, request_id)
            if not deletion_request:
                return {"error": "Deletion request not found"}, 404
            if not user_is_admin(actor_id) and deletion_request.requester_id != actor_id:
                return {"error": "Forbidden"}, 403
            return deletion_request.to_dict(), 200

        query = DeletionRequest.query
        if not user_is_admin(actor_id):
            query = query.filter_by(requester_id=actor_id)
        requests = query.order_by(DeletionRequest.requested_at.desc()).limit(100).all()
        return {"requests": [item.to_dict() for item in requests]}, 200

    @jwt_required()
    def post(self):
        actor_id = int(get_jwt_identity())
        data = request.get_json(silent=True) or {}
        try:
            deletion_request, created = create_request(
                requester_id=actor_id,
                subject_user_id=data.get("subject_user_id"),
                reason=data.get("reason", ""),
                policy_basis=data.get("policy_basis", ""),
            )
            return deletion_request.to_dict(), 201 if created else 200
        except DeletionPolicyError as exc:
            return _error(exc)


class DeletionReviewResource(Resource):
    @jwt_required()
    def post(self, request_id, action):
        actor_id = int(get_jwt_identity())
        data = request.get_json(silent=True) or {}
        try:
            if action in {"approve", "reject"}:
                result = review_request(
                    actor_id,
                    request_id,
                    "approved" if action == "approve" else "rejected",
                    data.get("reason", ""),
                )
            elif action == "execute":
                result = execute_request(
                    actor_id, request_id, data.get("confirmation", "")
                )
            else:
                return {"error": "Unknown deletion action"}, 404
            return result.to_dict(), 200
        except DeletionPolicyError as exc:
            return _error(exc)


class DeletionHoldResource(Resource):
    @jwt_required()
    def post(self):
        actor_id = int(get_jwt_identity())
        data = request.get_json(silent=True) or {}
        expires_at = None
        if data.get("expires_at"):
            try:
                expires_at = datetime.fromisoformat(data["expires_at"])
            except ValueError:
                return {"error": "expires_at must be an ISO datetime"}, 400
        try:
            hold = create_hold(
                actor_id,
                int(data.get("subject_user_id")),
                data.get("hold_type", ""),
                data.get("reason", ""),
                expires_at,
            )
            return hold.to_dict(), 201
        except (DeletionPolicyError, TypeError, ValueError) as exc:
            return _error(exc)


class DeletionHoldReleaseResource(Resource):
    @jwt_required()
    def post(self, hold_id):
        actor_id = int(get_jwt_identity())
        try:
            return release_hold(actor_id, hold_id).to_dict(), 200
        except DeletionPolicyError as exc:
            return _error(exc)

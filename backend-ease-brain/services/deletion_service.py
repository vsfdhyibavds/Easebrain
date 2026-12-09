import json
import os
from datetime import datetime, timedelta

from flask import has_request_context, request
from extensions import db
from models.deletion_request import DeletionHold, DeletionRequest
from models.session import AuditLog, SessionToken
from models.user import User
from models.user_role import UserRole
from utils.auth_helpers import user_is_admin


class DeletionPolicyError(ValueError):
    """Raised when a deletion transition violates policy."""


def _retention_days():
    raw = os.getenv("DELETION_RETENTION_DAYS", "30")
    try:
        days = int(raw)
    except ValueError as exc:
        raise DeletionPolicyError("DELETION_RETENTION_DAYS must be an integer") from exc
    if days < 0 or days > 3650:
        raise DeletionPolicyError("DELETION_RETENTION_DAYS must be between 0 and 3650")
    return days


def _audit(actor_id, action, status, resource_id, details=None, resource_type="deletion_request"):
    """Persist only stable references and policy metadata, never clinical content."""
    in_request = has_request_context()
    db.session.add(AuditLog(
        user_id=actor_id,
        action=action,
        status=status,
        resource_type=resource_type,
        resource_id=resource_id,
        details=json.dumps(details or {}, sort_keys=True),
        ip_address=request.remote_addr if in_request else None,
        user_agent=(request.user_agent.string[:255] if in_request else None),
    ))


def _active_holds(subject_user_id, now=None):
    now = now or datetime.utcnow()
    return [
        hold
        for hold in DeletionHold.query.filter_by(subject_user_id=subject_user_id).all()
        if hold.is_active(now)
    ]


def create_request(requester_id, reason, policy_basis, subject_user_id=None):
    subject_user_id = subject_user_id or requester_id
    if subject_user_id != requester_id and not user_is_admin(requester_id):
        raise DeletionPolicyError("Only an approved administrator may request deletion for another user")
    if not reason or len(reason.strip()) < 5 or len(reason) > 1000:
        raise DeletionPolicyError("A deletion reason between 5 and 1000 characters is required")
    if not policy_basis or len(policy_basis.strip()) > 255:
        raise DeletionPolicyError("A valid policy basis is required")
    if not User.query.filter_by(id=subject_user_id).first():
        raise DeletionPolicyError("Subject user does not exist")

    existing = DeletionRequest.query.filter(
        DeletionRequest.subject_user_id == subject_user_id,
        DeletionRequest.status.in_(["pending", "approved", "executing"]),
    ).first()
    if existing:
        return existing, False

    now = datetime.utcnow()
    deletion_request = DeletionRequest(
        requester_id=requester_id,
        subject_user_id=subject_user_id,
        reason=reason.strip(),
        policy_basis=policy_basis.strip(),
        status="pending",
        requested_at=now,
        retention_eligible_at=now + timedelta(days=_retention_days()),
    )
    db.session.add(deletion_request)
    db.session.flush()
    _audit(requester_id, "DELETION_REQUESTED", "success", deletion_request.id, {
        "subject_user_id": subject_user_id,
        "policy_basis": deletion_request.policy_basis,
        "retention_eligible_at": deletion_request.retention_eligible_at.isoformat(),
    })
    db.session.commit()
    return deletion_request, True


def review_request(reviewer_id, request_id, decision, review_reason):
    if not user_is_admin(reviewer_id):
        raise DeletionPolicyError("Compliance or owner permission is required")
    deletion_request = db.session.get(DeletionRequest, request_id)
    if not deletion_request:
        raise DeletionPolicyError("Deletion request not found")
    if deletion_request.requester_id == reviewer_id:
        raise DeletionPolicyError("The requester cannot review the same request")
    if deletion_request.status != "pending":
        raise DeletionPolicyError("Only pending requests can be reviewed")
    if decision not in {"approved", "rejected"}:
        raise DeletionPolicyError("Decision must be approved or rejected")
    if not review_reason or len(review_reason.strip()) < 5:
        raise DeletionPolicyError("A review reason is required")

    deletion_request.status = decision
    deletion_request.reviewed_by = reviewer_id
    deletion_request.reviewed_at = datetime.utcnow()
    deletion_request.review_reason = review_reason.strip()[:1000]
    _audit(reviewer_id, f"DELETION_{decision.upper()}", "success", request_id, {
        "subject_user_id": deletion_request.subject_user_id,
    })
    db.session.commit()
    return deletion_request


def execute_request(executor_id, request_id, confirmation):
    if not user_is_admin(executor_id):
        raise DeletionPolicyError("Compliance or owner permission is required")
    if confirmation != "DELETE_ACCOUNT":
        raise DeletionPolicyError("Explicit deletion confirmation is required")

    deletion_request = db.session.get(DeletionRequest, request_id)
    if not deletion_request:
        raise DeletionPolicyError("Deletion request not found")
    if deletion_request.status == "completed":
        return deletion_request
    if deletion_request.status != "approved":
        raise DeletionPolicyError("Only approved requests can be executed")
    if deletion_request.reviewed_by == executor_id:
        raise DeletionPolicyError("The reviewer cannot execute the same request")
    now = datetime.utcnow()
    if deletion_request.retention_eligible_at > now:
        raise DeletionPolicyError(
            f"Retention period has not elapsed; eligible at {deletion_request.retention_eligible_at.isoformat()}"
        )
    holds = _active_holds(deletion_request.subject_user_id, now)
    if holds:
        raise DeletionPolicyError("Deletion is blocked by an active legal or safety hold")

    subject = db.session.get(User, deletion_request.subject_user_id)
    if not subject:
        deletion_request.status = "completed"
        deletion_request.executed_by = executor_id
        deletion_request.executed_at = now
        db.session.commit()
        return deletion_request

    try:
        deletion_request.status = "executing"
        db.session.flush()
        subject.is_active = False
        subject.email = f"deleted-{subject.id}@invalid.local"
        subject.username = f"deleted-{subject.id}"
        subject.first_name = None
        subject.last_name = None
        subject.phone_number = None
        subject.location = None
        subject.date_of_birth = None
        subject.password_hash = "!deleted!"
        UserRole.query.filter_by(user_id=subject.id, is_active=True).update({"is_active": False})
        SessionToken.query.filter_by(user_id=subject.id, is_revoked=False).update({"is_revoked": True})
        deletion_request.status = "completed"
        deletion_request.executed_by = executor_id
        deletion_request.executed_at = now
        _audit(executor_id, "DELETION_EXECUTED", "success", request_id, {
            "subject_user_id": deletion_request.subject_user_id,
            "account_deactivated": True,
            "direct_identifiers_scrubbed": True,
        })
        db.session.commit()
        return deletion_request
    except Exception as exc:
        db.session.rollback()
        deletion_request = db.session.get(DeletionRequest, request_id)
        deletion_request.status = "failed"
        deletion_request.failure_reason = "Deletion execution failed"
        _audit(executor_id, "DELETION_EXECUTED", "failure", request_id, {
            "subject_user_id": deletion_request.subject_user_id,
        })
        db.session.commit()
        raise DeletionPolicyError("Deletion execution failed") from exc


def create_hold(actor_id, subject_user_id, hold_type, reason, expires_at=None):
    if not user_is_admin(actor_id):
        raise DeletionPolicyError("Compliance or owner permission is required")
    if hold_type not in {"legal", "safety"}:
        raise DeletionPolicyError("Hold type must be legal or safety")
    if not reason or len(reason.strip()) < 5:
        raise DeletionPolicyError("A hold reason is required")
    if not User.query.filter_by(id=subject_user_id).first():
        raise DeletionPolicyError("Subject user does not exist")
    hold = DeletionHold(
        subject_user_id=subject_user_id,
        hold_type=hold_type,
        reason=reason.strip()[:1000],
        created_by=actor_id,
        expires_at=expires_at,
    )
    db.session.add(hold)
    db.session.flush()
    _audit(
        actor_id,
        "DELETION_HOLD_CREATED",
        "success",
        hold.id,
        {"subject_user_id": subject_user_id, "hold_type": hold_type},
        resource_type="deletion_hold",
    )
    db.session.commit()
    return hold


def release_hold(actor_id, hold_id):
    if not user_is_admin(actor_id):
        raise DeletionPolicyError("Compliance or owner permission is required")
    hold = db.session.get(DeletionHold, hold_id)
    if not hold:
        raise DeletionPolicyError("Deletion hold not found")
    if hold.released_at:
        return hold
    hold.released_by = actor_id
    hold.released_at = datetime.utcnow()
    _audit(
        actor_id,
        "DELETION_HOLD_RELEASED",
        "success",
        hold.id,
        {"subject_user_id": hold.subject_user_id, "hold_type": hold.hold_type},
        resource_type="deletion_hold",
    )
    db.session.commit()
    return hold

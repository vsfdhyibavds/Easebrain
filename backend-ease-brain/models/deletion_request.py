from datetime import datetime

from extensions import db


class DeletionRequest(db.Model):
    """Governed request to erase a user's account data."""

    __tablename__ = "deletion_requests"

    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    reason = db.Column(db.String(1000), nullable=False)
    policy_basis = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    retention_eligible_at = db.Column(db.DateTime, nullable=False)
    requested_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reviewed_at = db.Column(db.DateTime)
    review_reason = db.Column(db.String(1000))
    executed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    executed_at = db.Column(db.DateTime)
    failure_reason = db.Column(db.String(1000))

    requester = db.relationship("User", foreign_keys=[requester_id])
    subject_user = db.relationship("User", foreign_keys=[subject_user_id])
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])
    executor = db.relationship("User", foreign_keys=[executed_by])

    def to_dict(self):
        return {
            "id": self.id,
            "requester_id": self.requester_id,
            "subject_user_id": self.subject_user_id,
            "reason": self.reason,
            "policy_basis": self.policy_basis,
            "status": self.status,
            "retention_eligible_at": self.retention_eligible_at.isoformat(),
            "requested_at": self.requested_at.isoformat(),
            "reviewed_by": self.reviewed_by,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "review_reason": self.review_reason,
            "executed_by": self.executed_by,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "failure_reason": self.failure_reason,
        }


class DeletionHold(db.Model):
    """Legal or safety hold that blocks deletion of a user account."""

    __tablename__ = "deletion_holds"

    id = db.Column(db.Integer, primary_key=True)
    subject_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    hold_type = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.String(1000), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime)
    released_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    released_at = db.Column(db.DateTime)

    subject_user = db.relationship("User", foreign_keys=[subject_user_id])
    creator = db.relationship("User", foreign_keys=[created_by])
    releaser = db.relationship("User", foreign_keys=[released_by])

    def is_active(self, now=None):
        now = now or datetime.utcnow()
        return self.released_at is None and (
            self.expires_at is None or self.expires_at > now
        )

    def to_dict(self):
        return {
            "id": self.id,
            "subject_user_id": self.subject_user_id,
            "hold_type": self.hold_type,
            "reason": self.reason,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "released_by": self.released_by,
            "released_at": self.released_at.isoformat() if self.released_at else None,
        }

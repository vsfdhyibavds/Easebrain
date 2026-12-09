import os
from datetime import datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app import app, db
from models.deletion_request import DeletionHold, DeletionRequest
from models.role import Role
from models.session import AuditLog
from models.user import User
from models.user_role import UserRole


@pytest.fixture()
def deletion_app(tmp_path, monkeypatch):
    db_path = tmp_path / "deletion.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("DELETION_RETENTION_DAYS", "0")
    app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}")
    with app.app_context():
        db.drop_all()
        db.create_all()
        admin_role = Role(name="Admin", role_type="admin", is_caregiver=False)
        db.session.add(admin_role)
        admin_one = User(
            email="admin-one@example.test",
            password_hash=generate_password_hash("secret"),
            is_active=True,
        )
        admin_two = User(
            email="admin-two@example.test",
            password_hash=generate_password_hash("secret"),
            is_active=True,
        )
        subject = User(
            email="subject@example.test",
            username="subject",
            first_name="Subject",
            last_name="Person",
            password_hash=generate_password_hash("secret"),
            is_active=True,
        )
        db.session.add_all([admin_one, admin_two, subject])
        db.session.flush()
        db.session.add_all(
            [
                UserRole(user_id=admin_one.id, role_id=admin_role.id, is_active=True),
                UserRole(user_id=admin_two.id, role_id=admin_role.id, is_active=True),
            ]
        )
        db.session.commit()
        yield {
            "admin_one": admin_one.id,
            "admin_two": admin_two.id,
            "subject": subject.id,
        }
        db.session.remove()
        db.drop_all()


def token(user_id):
    return create_access_token(identity=str(user_id))


def test_governed_deletion_requires_review_hold_and_separate_executor(deletion_app):
    ids = deletion_app
    client = app.test_client()
    subject_headers = {"Authorization": f"Bearer {token(ids['subject'])}"}
    reviewer_headers = {"Authorization": f"Bearer {token(ids['admin_one'])}"}
    executor_headers = {"Authorization": f"Bearer {token(ids['admin_two'])}"}

    created = client.post(
        "/api/deletion-requests",
        headers=subject_headers,
        json={"reason": "I want my account removed", "policy_basis": "user_request"},
    )
    assert created.status_code == 201
    request_id = created.json["id"]

    self_review = client.post(
        f"/api/deletion-requests/{request_id}/approve",
        headers=subject_headers,
        json={"reason": "Cannot review my own request"},
    )
    assert self_review.status_code == 400

    hold = client.post(
        "/api/admin/deletion-holds",
        headers=reviewer_headers,
        json={
            "subject_user_id": ids["subject"],
            "hold_type": "safety",
            "reason": "Active safety review",
        },
    )
    assert hold.status_code == 201
    hold_id = hold.json["id"]

    approved = client.post(
        f"/api/deletion-requests/{request_id}/approve",
        headers=reviewer_headers,
        json={"reason": "Reviewed and approved"},
    )
    assert approved.status_code == 200

    blocked = client.post(
        f"/api/deletion-requests/{request_id}/execute",
        headers=executor_headers,
        json={"confirmation": "DELETE_ACCOUNT"},
    )
    assert blocked.status_code == 400
    assert "hold" in blocked.json["error"].lower()

    released = client.post(
        f"/api/admin/deletion-holds/{hold_id}/release",
        headers=reviewer_headers,
    )
    assert released.status_code == 200

    executed = client.post(
        f"/api/deletion-requests/{request_id}/execute",
        headers=executor_headers,
        json={"confirmation": "DELETE_ACCOUNT"},
    )
    assert executed.status_code == 200
    assert executed.json["status"] == "completed"

    with app.app_context():
        subject = db.session.get(User, ids["subject"])
        assert subject.is_active is False
        assert subject.email == f"deleted-{ids['subject']}@invalid.local"
        assert subject.first_name is None
        assert db.session.get(DeletionRequest, request_id).status == "completed"
        actions = [
            row.action
            for row in AuditLog.query.filter_by(resource_type="deletion_request").all()
        ]
        assert "DELETION_REQUESTED" in actions
        assert "DELETION_APPROVED" in actions
        assert "DELETION_EXECUTED" in actions
        assert all("I want my account" not in (row.details or "") for row in AuditLog.query.all())


def test_retention_and_duplicate_request_are_enforced(deletion_app, monkeypatch):
    ids = deletion_app
    monkeypatch.setenv("DELETION_RETENTION_DAYS", "30")
    client = app.test_client()
    headers = {"Authorization": f"Bearer {token(ids['subject'])}"}

    first = client.post(
        "/api/deletion-requests",
        headers=headers,
        json={"reason": "Please remove this account", "policy_basis": "user_request"},
    )
    second = client.post(
        "/api/deletion-requests",
        headers=headers,
        json={"reason": "Please remove this account again", "policy_basis": "user_request"},
    )
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json["id"] == first.json["id"]

    with app.app_context():
        request_row = db.session.get(DeletionRequest, first.json["id"])
        request_row.status = "approved"
        request_row.reviewed_by = ids["admin_one"]
        db.session.commit()

    response = client.post(
        f"/api/deletion-requests/{first.json['id']}/execute",
        headers={"Authorization": f"Bearer {token(ids['admin_two'])}"},
        json={"confirmation": "DELETE_ACCOUNT"},
    )
    assert response.status_code == 400
    assert "retention" in response.json["error"].lower()

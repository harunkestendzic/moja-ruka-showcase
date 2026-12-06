"""Permission checks. Services call these; routes never decide on their own."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MemberRole, Offer, OrganizationMember, User


def require_admin(user: User) -> User:
    """Return `user` if they are an admin, otherwise answer 403."""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Samo za administratore.")
    return user


def get_membership(
    db: Session, user: User, organization_id: uuid.UUID
) -> OrganizationMember | None:
    return db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user.id,
        )
    )


def require_member(
    db: Session,
    user: User,
    organization_id: uuid.UUID,
    roles: tuple[MemberRole, ...] | None = None,
) -> OrganizationMember:
    """Return the user's membership, or answer 404 (not a member) / 403 (role too low).

    Non-members get 404 so they cannot tell whether the organization exists.
    Members already know it exists, so a missing role is an honest 403.
    """
    member = get_membership(db, user, organization_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Organizacija nije pronađena.")
    if roles is not None and member.role not in roles:
        raise HTTPException(status_code=403, detail="Nemate dozvolu za ovu radnju.")
    return member


def require_owner(db: Session, user: User, organization_id: uuid.UUID) -> OrganizationMember:
    return require_member(db, user, organization_id, roles=(MemberRole.owner,))


def require_offer_member(db: Session, user: User, offer: Offer) -> OrganizationMember:
    """Owners and editors of the offer's organization may change it. Everyone else gets 404,
    the same answer as for an offer that does not exist (admins too: they moderate through
    the admin pages and do not edit other people's offers)."""
    member = get_membership(db, user, offer.organization_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Akcija nije pronađena.")
    return member

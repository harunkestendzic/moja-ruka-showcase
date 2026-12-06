"""Applications ("Javi se"): a volunteer who applies takes a spot at once; the organization is
told and can see who is coming. All rules and permission checks live here.

Accepting and declining by the organization is gone for now: it comes back, in a different
shape, together with trust and ratings."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.rate_limit import RateLimiter
from app.models import (
    Application,
    ApplicationStatus,
    Offer,
    User,
)
from app.schemas.application import ApplicationInput
from app.services import offers, permissions, throttle
from app.services.errors import ServiceError

NOT_FOUND = "Prijava nije pronađena."
FULL = "Sva mjesta su popunjena."


def now() -> datetime:
    return datetime.now(UTC)


def spots_taken(db: Session, offer_id: uuid.UUID) -> int:
    """How many volunteers were accepted for the offer."""
    return db.scalar(
        select(func.count()).where(
            Application.offer_id == offer_id, Application.status == ApplicationStatus.accepted
        )
    )


def spots_taken_by_offer(db: Session, offer_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """`spots_taken` for many offers in one query. Offers with no one are left out."""
    if not offer_ids:
        return {}
    rows = db.execute(
        select(Application.offer_id, func.count())
        .where(
            Application.offer_id.in_(offer_ids), Application.status == ApplicationStatus.accepted
        )
        .group_by(Application.offer_id)
    )
    return {offer_id: count for offer_id, count in rows}


# --- Volunteers -----------------------------------------------------------------


def get_my_application(db: Session, user: User, offer_id: uuid.UUID) -> Application | None:
    return db.scalar(
        select(Application).where(Application.offer_id == offer_id, Application.user_id == user.id)
    )


class OverlapWarning(ServiceError):
    """The volunteer is already going to something at the same time. Not a refusal: the page
    shows the warning and the volunteer may apply anyway."""

    def __init__(self, clashing: list[Offer]) -> None:
        names = ", ".join(f"„{each.title}“" for each in clashing)
        super().__init__(f"Već ste prijavljeni na akciju koja se održava u isto vrijeme: {names}.")
        self.clashing = clashing


def ends_at(offer: Offer) -> datetime:
    """When an action is over: its start plus its duration (or a default length)."""
    return _ends_at(offer)


def _ends_at(offer: Offer) -> datetime:
    return offer.ends_at


def overlapping_offers(db: Session, user: User, offer: Offer) -> list[Offer]:
    """Offers the user has already taken a spot in that run at the same time as `offer`."""
    mine = db.scalars(
        select(Offer)
        .join(Application, Application.offer_id == Offer.id)
        .where(
            Application.user_id == user.id,
            Application.status == ApplicationStatus.accepted,
            Offer.id != offer.id,
            Offer.expires_at > now(),
        )
    )
    return [
        other
        for other in mine
        if other.starts_at < _ends_at(offer) and offer.starts_at < _ends_at(other)
    ]


def apply_to_offer(
    db: Session,
    limiter: RateLimiter,
    user: User,
    offer_id: uuid.UUID,
    data: ApplicationInput,
    *,
    confirm_overlap: bool = False,
) -> Application:
    """ "Javi se". Public offers only (anything else is a 404), once per offer. The volunteer
    takes a spot at once. If two offers overlap in time the first try ends in an
    `OverlapWarning`; the volunteer may confirm and apply anyway."""
    offer = offers.get_public_offer(db, offer_id)
    if permissions.get_membership(db, user, offer.organization_id) is not None:
        raise ServiceError("Članovi organizacije se ne mogu javiti na vlastitu akciju.")

    application = get_my_application(db, user, offer_id)
    # `declined` rows are legacy (migration 0007 turned them into `withdrawn`).
    if application is not None and application.status != ApplicationStatus.withdrawn:
        raise ServiceError("Već ste prijavljeni na ovu akciju.")
    if not confirm_overlap:
        clashing = overlapping_offers(db, user, offer)
        if clashing:
            raise OverlapWarning(clashing)

    if offer.spots is not None:
        # Lock the offer's row while counting, so two volunteers applying at the same moment
        # cannot both take the last spot.
        db.execute(select(Offer.id).where(Offer.id == offer.id).with_for_update())
        if spots_taken(db, offer_id) >= offer.spots:
            raise ServiceError(FULL)

    if not throttle.allow_application(limiter, user.id):
        raise ServiceError("Previše prijava u kratkom roku. Pokušajte kasnije.")

    if application is None:
        application = Application(offer_id=offer_id, user_id=user.id)
        db.add(application)
    # A withdrawn application is opened again, so there is still one row per offer and user.
    application.status = ApplicationStatus.accepted
    application.note = data.note
    application.created_at = now()
    application.decided_at = now()
    application.decided_by_id = None
    try:
        db.commit()
    except IntegrityError as error:
        # Two clicks at once: the other request created the row first.
        db.rollback()
        raise ServiceError("Već ste prijavljeni na ovu akciju.") from error
    return application


def list_my_applications(db: Session, user: User) -> list[Application]:
    return list(
        db.scalars(
            select(Application)
            .options(
                joinedload(Application.offer).joinedload(Offer.organization),
                joinedload(Application.offer).joinedload(Offer.topic),
            )
            .where(Application.user_id == user.id)
            .order_by(Application.created_at.desc())
        )
    )


@dataclass
class MySpots:
    """The spots a volunteer holds: the next one (for "Tvoje sljedeće mjesto") and the ids of
    every action they are going to (for "Ti ideš" on the cards)."""

    next: Application | None
    offer_ids: set[uuid.UUID]


def _split(
    held: list[Application], moment: datetime
) -> tuple[list[Application], list[Application]]:
    """Spots still to come or going on now (public actions that have not ended, soonest
    first), and the ones that are over (newest first). A spot stays "next" until its action
    ends, so the address and the organizer's phone are there when someone is running late.
    An action taken down before it ended is left out."""
    coming = sorted(
        (each for each in held if _ends_at(each.offer) >= moment and each.offer.is_public),
        key=lambda each: each.offer.starts_at,
    )
    past = sorted(
        (each for each in held if _ends_at(each.offer) < moment),
        key=lambda each: each.offer.starts_at,
        reverse=True,
    )
    return coming, past


def _held(db: Session, user: User) -> list[Application]:
    return [
        application
        for application in list_my_applications(db, user)
        if application.status in (ApplicationStatus.applied, ApplicationStatus.accepted)
    ]


def my_spots(db: Session, user: User | None) -> MySpots:
    if user is None:
        return MySpots(next=None, offer_ids=set())
    held = _held(db, user)
    coming, _ = _split(held, now())
    return MySpots(
        next=coming[0] if coming else None,
        offer_ids={each.offer_id for each in held},
    )


@dataclass
class SpotList:
    """ "Moja mjesta": the next spot, the others still to come, and the past ones (newest
    first) with the hours the organizers recorded."""

    next: Application | None
    soon: list[Application]
    past: list[Application]
    past_hours: int


def list_my_spots(db: Session, user: User) -> SpotList:
    coming, past = _split(_held(db, user), now())
    return SpotList(
        next=coming[0] if coming else None,
        soon=coming[1:],
        past=past,
        past_hours=sum(each.hours or 0 for each in past if each.attendance is not None),
    )


def withdraw_application(db: Session, user: User, application_id: uuid.UUID) -> Application:
    """Only the volunteer's own application (anyone else's is a 404), and only before the
    offer starts."""
    application = db.scalar(
        select(Application)
        .where(Application.id == application_id, Application.user_id == user.id)
        .with_for_update()
    )
    if application is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    # After the start the organization records who came; withdrawing then would hide a
    # no-show (or freeze a wrong mark), so it is closed.
    if application.offer.has_started or application.attendance is not None:
        raise ServiceError("Akcija je počela, pa se prijava više ne može povući.")
    application.status = ApplicationStatus.withdrawn  # the spot is free again
    db.commit()
    return application


# --- The organization's members -------------------------------------------------


def list_applicants(
    db: Session, user: User, offer_id: uuid.UUID
) -> tuple[Offer, list[Application], int]:
    """Members of the offer's organization see who applied. Everyone else, admins too, gets
    404. Returns the offer, the applicants (not the withdrawn ones) and the accepted count."""
    offer = offers.get_offer_for_editing(db, user, offer_id)
    rows = db.scalars(
        select(Application)
        .options(joinedload(Application.user))
        .where(
            Application.offer_id == offer_id,
            # Only people who hold a spot: the organization keeps no list (and no phone
            # numbers) of people who left.
            Application.status.in_((ApplicationStatus.applied, ApplicationStatus.accepted)),
        )
        .order_by(Application.created_at)
    )
    applicants = list(rows)
    return offer, applicants, spots_taken(db, offer_id)

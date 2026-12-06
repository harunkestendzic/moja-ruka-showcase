"""Who may create, edit, delete and list an organization's offers.

Rule: owners and editors of the offer's organization. Everyone else (anonymous, volunteer,
member of another organization, admin) is refused, and learns nothing about hidden offers.
"""

import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Offer, OfferStatus, OrganizationMember, OrganizationStatus
from app.services import permissions
from tests.factories import login_as, make_offer, make_org, make_user, offer_form
from tests.helpers import post


def count_offers(db: Session) -> int:
    return db.query(Offer).count()


# --- The permission function itself ---------------------------------------------


def test_owner_and_editor_pass_the_offer_check(db_session: Session) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    offer = make_offer(db_session, make_org(db_session, owner, editors=(editor,)))

    for member in (owner, editor):
        assert permissions.require_offer_member(db_session, member, offer).user_id == member.id


def test_outsiders_and_admins_fail_the_offer_check_with_404(db_session: Session) -> None:
    offer = make_offer(db_session, make_org(db_session, make_user(db_session)))
    other_owner = make_user(db_session)
    make_org(db_session, other_owner, name="Druga organizacija")

    for stranger in (make_user(db_session), other_owner, make_user(db_session, admin=True)):
        with pytest.raises(HTTPException) as error:
            permissions.require_offer_member(db_session, stranger, offer)
        assert error.value.status_code == 404


# --- Create ---------------------------------------------------------------------


def test_owner_and_editor_can_create_an_offer(client: TestClient, db_session: Session) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    org = make_org(db_session, owner, editors=(editor,))

    for member in (owner, editor):
        login_as(client, db_session, member)
        assert client.get(f"/organizacije/{org.id}/ponude/nova").status_code == 200
        response = post(
            client,
            f"/organizacije/{org.id}/ponude/nova",
            offer_form(db_session),
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"].startswith("/ponude/")

    offers = db_session.query(Offer).all()
    assert {offer.created_by_id for offer in offers} == {owner.id, editor.id}
    assert {offer.organization_id for offer in offers} == {org.id}


def test_anonymous_visitor_is_sent_to_login_instead_of_creating(
    client: TestClient, db_session: Session
) -> None:
    org = make_org(db_session, make_user(db_session))
    url = f"/organizacije/{org.id}/ponude/nova"

    page = client.get(url, follow_redirects=False)
    submit = post(client, url, offer_form(db_session), follow_redirects=False)

    assert (page.status_code, page.headers["location"]) == (303, "/prijava")
    assert (submit.status_code, submit.headers["location"]) == (303, "/prijava")
    assert count_offers(db_session) == 0


def test_volunteer_cannot_create_an_offer_for_an_organization(
    client: TestClient, db_session: Session
) -> None:
    org = make_org(db_session, make_user(db_session), status=OrganizationStatus.verified)
    login_as(client, db_session, make_user(db_session))
    url = f"/organizacije/{org.id}/ponude/nova"

    assert client.get(url).status_code == 404
    assert post(client, url, offer_form(db_session)).status_code == 404
    assert count_offers(db_session) == 0


def test_member_of_another_organization_cannot_create_an_offer(
    client: TestClient, db_session: Session
) -> None:
    org = make_org(db_session, make_user(db_session), status=OrganizationStatus.verified)
    other_owner = make_user(db_session)
    make_org(db_session, other_owner, name="Druga organizacija")
    login_as(client, db_session, other_owner)

    assert post(
        client, f"/organizacije/{org.id}/ponude/nova", offer_form(db_session)
    ).status_code == (404)
    assert count_offers(db_session) == 0


def test_admin_cannot_create_an_offer_for_someone_elses_organization(
    client: TestClient, db_session: Session
) -> None:
    org = make_org(db_session, make_user(db_session))
    login_as(client, db_session, make_user(db_session, admin=True))

    assert post(
        client, f"/organizacije/{org.id}/ponude/nova", offer_form(db_session)
    ).status_code == (404)
    assert count_offers(db_session) == 0


def test_outsider_gets_404_even_with_an_invalid_form(
    client: TestClient, db_session: Session
) -> None:
    """The permission is checked before the form, so outsiders cannot probe with bad input."""
    org = make_org(db_session, make_user(db_session))
    login_as(client, db_session, make_user(db_session))

    response = post(client, f"/organizacije/{org.id}/ponude/nova", {"title": ""})

    assert response.status_code == 404


def test_creating_for_an_unknown_organization_gives_404(
    client: TestClient, db_session: Session
) -> None:
    login_as(client, db_session, make_user(db_session))

    response = post(client, f"/organizacije/{uuid.uuid4()}/ponude/nova", offer_form(db_session))

    assert response.status_code == 404


# --- The organization's own list ------------------------------------------------


def test_members_see_all_their_offers_whatever_the_status(
    client: TestClient, db_session: Session
) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    org = make_org(db_session, owner, editors=(editor,))
    make_offer(db_session, org, title="Objavljena akcija")
    make_offer(db_session, org, title="Akcija koja čeka", status=OfferStatus.pending)
    make_offer(db_session, org, title="Odbijena akcija", status=OfferStatus.rejected)

    for member in (owner, editor):
        login_as(client, db_session, member)
        response = client.get(f"/organizacije/{org.id}/ponude")
        assert response.status_code == 200
        for title in ("Objavljena akcija", "Akcija koja čeka", "Odbijena akcija"):
            assert title in response.text


def test_only_members_see_the_organizations_offer_list(
    client: TestClient, db_session: Session
) -> None:
    org = make_org(db_session, make_user(db_session))
    other_owner = make_user(db_session)
    make_org(db_session, other_owner, name="Druga organizacija")
    url = f"/organizacije/{org.id}/ponude"

    anonymous = client.get(url, follow_redirects=False)
    assert (anonymous.status_code, anonymous.headers["location"]) == (303, "/prijava")
    for stranger in (make_user(db_session), other_owner, make_user(db_session, admin=True)):
        login_as(client, db_session, stranger)
        assert client.get(url).status_code == 404


def test_the_list_shows_only_the_organizations_own_offers(
    client: TestClient, db_session: Session
) -> None:
    owner = make_user(db_session)
    org = make_org(db_session, owner)
    other = make_org(db_session, make_user(db_session), name="Druga organizacija")
    make_offer(db_session, org, title="Naša akcija")
    make_offer(db_session, other, title="Tuđa akcija")
    login_as(client, db_session, owner)

    response = client.get(f"/organizacije/{org.id}/ponude")

    assert "Naša akcija" in response.text
    assert "Tuđa akcija" not in response.text


# --- Edit -----------------------------------------------------------------------


def test_owner_and_editor_can_edit_an_offer(client: TestClient, db_session: Session) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    org = make_org(db_session, owner, editors=(editor,))
    offer = make_offer(db_session, org)

    for number, member in enumerate((owner, editor)):
        login_as(client, db_session, member)
        page = client.get(f"/ponude/{offer.id}/uredi")
        assert page.status_code == 200
        assert offer.title in page.text
        response = post(
            client,
            f"/ponude/{offer.id}/uredi",
            offer_form(db_session, title=f"Novi naslov {number}"),
            follow_redirects=False,
        )
        assert (response.status_code, response.headers["location"]) == (303, f"/ponude/{offer.id}")
        db_session.refresh(offer)
        assert offer.title == f"Novi naslov {number}"


def test_anonymous_visitor_is_sent_to_login_instead_of_editing(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, make_org(db_session, make_user(db_session)))

    page = client.get(f"/ponude/{offer.id}/uredi", follow_redirects=False)
    submit = post(
        client,
        f"/ponude/{offer.id}/uredi",
        offer_form(db_session, title="Izmijenjeno"),
        follow_redirects=False,
    )

    assert (page.status_code, page.headers["location"]) == (303, "/prijava")
    assert (submit.status_code, submit.headers["location"]) == (303, "/prijava")
    db_session.refresh(offer)
    assert offer.title != "Izmijenjeno"


def test_nobody_outside_the_organization_can_edit_an_offer(
    client: TestClient, db_session: Session
) -> None:
    """Volunteer, member of another organization and admin all get 404, even though the
    offer itself is public."""
    offer = make_offer(db_session, make_org(db_session, make_user(db_session)))
    other_owner = make_user(db_session)
    make_org(db_session, other_owner, name="Druga organizacija")

    for stranger in (make_user(db_session), other_owner, make_user(db_session, admin=True)):
        login_as(client, db_session, stranger)
        assert client.get(f"/ponude/{offer.id}/uredi").status_code == 404
        response = post(
            client, f"/ponude/{offer.id}/uredi", offer_form(db_session, title="Izmijenjeno")
        )
        assert response.status_code == 404

    db_session.refresh(offer)
    assert offer.title != "Izmijenjeno"


def test_editing_an_unknown_offer_gives_404(client: TestClient, db_session: Session) -> None:
    login_as(client, db_session, make_user(db_session))

    assert client.get(f"/ponude/{uuid.uuid4()}/uredi").status_code == 404


def test_a_removed_editor_can_no_longer_edit(client: TestClient, db_session: Session) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    org = make_org(db_session, owner, editors=(editor,))
    offer = make_offer(db_session, org, created_by=editor)
    member = db_session.scalar(
        select(OrganizationMember).where(OrganizationMember.user_id == editor.id)
    )
    login_as(client, db_session, make_user(db_session, admin=True))
    post(client, f"/admin/organizacije/{org.id}/clanovi/{member.id}/ukloni")

    login_as(client, db_session, editor)
    assert client.get(f"/ponude/{offer.id}/uredi").status_code == 404
    db_session.refresh(editor)
    assert editor.is_organizer is False


# --- Delete ---------------------------------------------------------------------


def test_owner_and_editor_can_delete_an_offer(client: TestClient, db_session: Session) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    org = make_org(db_session, owner, editors=(editor,))

    for member in (owner, editor):
        offer = make_offer(db_session, org)
        login_as(client, db_session, member)
        response = post(client, f"/ponude/{offer.id}/obrisi", follow_redirects=False)
        assert (response.status_code, response.headers["location"]) == (
            303,
            f"/organizacije/{org.id}/ponude",
        )

    assert count_offers(db_session) == 0


def test_nobody_outside_the_organization_can_delete_an_offer(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, make_org(db_session, make_user(db_session)))
    other_owner = make_user(db_session)
    make_org(db_session, other_owner, name="Druga organizacija")

    anonymous = post(client, f"/ponude/{offer.id}/obrisi", follow_redirects=False)
    assert (anonymous.status_code, anonymous.headers["location"]) == (303, "/prijava")
    for stranger in (make_user(db_session), other_owner, make_user(db_session, admin=True)):
        login_as(client, db_session, stranger)
        assert post(client, f"/ponude/{offer.id}/obrisi").status_code == 404

    assert count_offers(db_session) == 1


def test_deleting_one_offer_leaves_the_others(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    org = make_org(db_session, owner)
    doomed, kept = make_offer(db_session, org), make_offer(db_session, org, title="Ostaje")
    login_as(client, db_session, owner)

    post(client, f"/ponude/{doomed.id}/obrisi")

    assert [offer.id for offer in db_session.query(Offer)] == [kept.id]

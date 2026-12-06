"""Volunteers applying to offers ("Javi se"), withdrawing, and seeing their applications."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Application,
    ApplicationStatus,
    OfferStatus,
    OrganizationStatus,
)
from tests.conftest import FakeNotifier
from tests.factories import (
    login_as,
    make_application,
    make_offer,
    make_org,
    make_user,
)
from tests.helpers import post


def apply(client: TestClient, offer, note: str = "", **kwargs):  # noqa: ANN001, ANN201
    return post(client, f"/ponude/{offer.id}/javi-se", {"note": note}, **kwargs)


def count_applications(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Application))


def verified_org(db: Session, owner=None, **kwargs):  # noqa: ANN001, ANN003, ANN201
    return make_org(db, owner or make_user(db), status=OrganizationStatus.verified, **kwargs)


# --- Applying -------------------------------------------------------------------


def test_volunteer_applies_to_a_public_offer(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    volunteer = make_user(db_session)
    login_as(client, db_session, volunteer)

    response = apply(client, offer, "Mogu doći s prijateljem.", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (
        303,
        f"/ponude/{offer.id}?javljeno=1",
    )
    application = db_session.scalar(select(Application))
    assert application.user_id == volunteer.id
    assert application.status == ApplicationStatus.accepted  # the spot is taken at once
    assert application.note == "Mogu doći s prijateljem."
    assert "Ideš" in client.get(f"/ponude/{offer.id}").text


def test_the_note_is_optional(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    login_as(client, db_session, make_user(db_session))

    apply(client, offer, "")

    assert db_session.scalar(select(Application)).note is None


def test_anonymous_visitor_is_sent_to_login_and_nothing_is_saved(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))

    response = apply(client, offer, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/prijava")
    assert count_applications(db_session) == 0


def test_offer_page_invites_anonymous_visitors_to_log_in(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))

    page = client.get(f"/ponude/{offer.id}").text

    assert f'href="/registracija?sljedece=/ponude/{offer.id}"' in page
    assert "/javi-se" not in page  # no form to submit


def test_offer_page_shows_the_apply_form_to_a_volunteer(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    login_as(client, db_session, make_user(db_session))

    page = client.get(f"/ponude/{offer.id}").text

    assert f'action="/ponude/{offer.id}/javi-se"' in page


def test_one_application_per_offer_and_user(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    login_as(client, db_session, make_user(db_session))
    apply(client, offer)

    response = apply(client, offer)

    assert response.status_code == 400
    assert "Već ste prijavljeni" in response.text
    assert count_applications(db_session) == 1


def test_two_volunteers_can_apply_to_the_same_offer(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    for _ in range(2):
        login_as(client, db_session, make_user(db_session))
        assert apply(client, offer).status_code == 200

    assert count_applications(db_session) == 2


def test_members_of_the_organization_cannot_apply_to_its_offers(
    client: TestClient, db_session: Session
) -> None:
    owner, editor = make_user(db_session), make_user(db_session)
    offer = make_offer(db_session, verified_org(db_session, owner, editors=(editor,)))

    for member in (owner, editor):
        login_as(client, db_session, member)
        response = apply(client, offer)
        assert response.status_code == 400
        assert "vlastitu akciju" in response.text

    assert count_applications(db_session) == 0


def test_a_member_of_another_organization_can_apply(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    other_owner = make_user(db_session)
    make_org(db_session, other_owner, name="Druga")
    login_as(client, db_session, other_owner)

    assert apply(client, offer).status_code == 200
    assert count_applications(db_session) == 1


def test_offers_that_are_not_public_cannot_be_applied_to(
    client: TestClient, db_session: Session
) -> None:
    org = verified_org(db_session)
    rejected_org = make_org(
        db_session, make_user(db_session), name="Odbijena", status=OrganizationStatus.rejected
    )
    hidden = [
        make_offer(db_session, org, status=OfferStatus.pending),
        make_offer(db_session, org, status=OfferStatus.rejected),
        make_offer(db_session, org, status=OfferStatus.expired),
        make_offer(db_session, org, starts_in=timedelta(days=1), expires_in=timedelta(seconds=-5)),
        make_offer(db_session, rejected_org),
    ]
    login_as(client, db_session, make_user(db_session))

    for offer in hidden:
        assert apply(client, offer).status_code == 404

    assert count_applications(db_session) == 0


def test_unknown_offer_gets_404(client: TestClient, db_session: Session) -> None:
    import uuid

    login_as(client, db_session, make_user(db_session))

    response = post(client, f"/ponude/{uuid.uuid4()}/javi-se", {"note": ""})

    assert response.status_code == 404


def test_a_full_offer_takes_no_more_applications(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    offer.spots = 1
    db_session.commit()
    make_application(db_session, offer, make_user(db_session), status=ApplicationStatus.accepted)
    newcomer = make_user(db_session)
    login_as(client, db_session, newcomer)

    response = apply(client, offer)

    assert response.status_code == 400
    assert "Sva mjesta su popunjena" in response.text
    assert count_applications(db_session) == 1


def test_applications_that_are_not_accepted_do_not_fill_the_spots(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    offer.spots = 1
    db_session.commit()
    for status in (ApplicationStatus.applied, ApplicationStatus.declined):
        make_application(db_session, offer, make_user(db_session), status=status)
    login_as(client, db_session, make_user(db_session))

    assert apply(client, offer).status_code == 200


def test_a_minor_can_apply_and_nobody_is_blocked(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    today = date.today()
    teenager = make_user(db_session, date_of_birth=today.replace(year=today.year - 15))
    login_as(client, db_session, teenager)

    assert apply(client, offer).status_code == 200
    assert count_applications(db_session) == 1


def test_a_note_that_is_too_long_or_has_hidden_characters_is_refused(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    login_as(client, db_session, make_user(db_session))

    for note in ("x" * 501, "poruka \x00 kraj", "poruka ‮ obrnuto"):
        assert apply(client, offer, note).status_code == 400

    assert count_applications(db_session) == 0


def test_a_volunteer_can_only_apply_to_so_many_offers_per_hour(
    client: TestClient, db_session: Session
) -> None:
    org = verified_org(db_session)
    login_as(client, db_session, make_user(db_session))
    offers = [
        make_offer(db_session, org, title=f"Akcija {number}", starts_in=timedelta(days=number + 1))
        for number in range(31)
    ]
    results = [apply(client, offer).status_code for offer in offers]

    assert results == [200] * 30 + [400]


# --- Withdrawing and the volunteer's own list -----------------------------------


def test_volunteer_withdraws_and_can_apply_again(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    volunteer = make_user(db_session)
    application = make_application(db_session, offer, volunteer)
    login_as(client, db_session, volunteer)

    response = post(client, f"/prijave/{application.id}/povuci", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/moje-prijave")
    db_session.refresh(application)
    assert application.status == ApplicationStatus.withdrawn
    assert apply(client, offer, "Ipak mogu.").status_code == 200
    db_session.refresh(application)
    assert application.status == ApplicationStatus.accepted
    assert application.note == "Ipak mogu."
    assert count_applications(db_session) == 1


def test_an_accepted_volunteer_may_withdraw(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    volunteer = make_user(db_session)
    application = make_application(db_session, offer, volunteer, status=ApplicationStatus.accepted)
    login_as(client, db_session, volunteer)

    post(client, f"/prijave/{application.id}/povuci")

    db_session.refresh(application)
    assert application.status == ApplicationStatus.withdrawn


def test_nobody_can_withdraw_someone_elses_application(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    application = make_application(db_session, offer, make_user(db_session))
    login_as(client, db_session, make_user(db_session))

    assert post(client, f"/prijave/{application.id}/povuci").status_code == 404
    db_session.refresh(application)
    assert application.status == ApplicationStatus.applied


def test_anonymous_visitor_cannot_withdraw_or_list(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    application = make_application(db_session, offer, make_user(db_session))

    withdraw = post(client, f"/prijave/{application.id}/povuci", follow_redirects=False)
    listing = client.get("/moje-prijave", follow_redirects=False)

    assert withdraw.headers["location"] == listing.headers["location"] == "/prijava"
    db_session.refresh(application)
    assert application.status == ApplicationStatus.applied


def test_my_applications_lists_only_my_own_with_their_status(
    client: TestClient, db_session: Session
) -> None:
    org = verified_org(db_session)
    mine = make_offer(db_session, org, title="Moja akcija")
    other = make_offer(db_session, org, title="Tuđa akcija")
    me = make_user(db_session)
    make_application(db_session, mine, me, status=ApplicationStatus.accepted)
    make_application(db_session, other, make_user(db_session))
    login_as(client, db_session, me)

    page = client.get("/moje-prijave").text

    assert "Moja akcija" in page
    assert "Ti ideš" in page
    assert "Tuđa akcija" not in page


def test_my_applications_when_there_are_none(client: TestClient, db_session: Session) -> None:
    login_as(client, db_session, make_user(db_session))

    assert "Još nemaš nijedno mjesto" in client.get("/moje-prijave").text


def test_reapplying_after_a_withdrawal_goes_to_the_end_of_the_queue(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    first, second = make_user(db_session), make_user(db_session)
    early = make_application(db_session, offer, first)
    make_application(db_session, offer, second)
    early.status = ApplicationStatus.withdrawn
    db_session.commit()
    before = early.created_at
    login_as(client, db_session, first)

    apply(client, offer)

    db_session.refresh(early)
    assert early.created_at > before


# --- A spot is taken at once ----------------------------------------------------


def test_applying_fills_a_spot_and_withdrawing_frees_it(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    offer.spots = 1
    db_session.commit()
    first, second = make_user(db_session), make_user(db_session)
    login_as(client, db_session, first)
    assert apply(client, offer).status_code == 200  # a redirect, followed

    login_as(client, db_session, second)
    assert apply(client, offer).status_code == 400  # full

    login_as(client, db_session, first)
    application = db_session.scalar(select(Application))
    post(client, f"/prijave/{application.id}/povuci")

    login_as(client, db_session, second)
    assert apply(client, offer).status_code == 200
    assert count_applications(db_session) == 2


# --- Two offers at the same time ------------------------------------------------


def test_a_second_offer_at_the_same_time_gets_a_warning_and_can_be_confirmed(
    client: TestClient, db_session: Session
) -> None:
    org = verified_org(db_session)
    first = make_offer(db_session, org, title="Prva akcija", starts_in=timedelta(days=2))
    second = make_offer(
        db_session, org, title="Druga akcija", starts_in=timedelta(days=2, minutes=30)
    )
    login_as(client, db_session, make_user(db_session))
    apply(client, first)

    response = apply(client, second)

    assert response.status_code == 200
    assert "U to vrijeme već imaš mjesto" in response.text
    assert "Prva akcija" in response.text
    assert "Javi se svejedno" in response.text
    assert count_applications(db_session) == 1  # nothing was saved yet

    confirmed = post(client, f"/ponude/{second.id}/javi-se", {"note": "", "confirm_overlap": "1"})
    assert confirmed.status_code == 200
    assert count_applications(db_session) == 2


def test_offers_at_different_times_or_withdrawn_ones_give_no_warning(
    client: TestClient, db_session: Session
) -> None:
    org = verified_org(db_session)
    morning = make_offer(db_session, org, title="Jutarnja", starts_in=timedelta(days=2))
    evening = make_offer(db_session, org, title="Večernja", starts_in=timedelta(days=2, hours=8))
    same_time = make_offer(db_session, org, title="Istovremena", starts_in=timedelta(days=2))
    volunteer = make_user(db_session)
    login_as(client, db_session, volunteer)
    apply(client, morning)

    assert "Upozorenje" not in apply(client, evening).text

    application = db_session.scalar(select(Application).where(Application.offer_id == morning.id))
    post(client, f"/prijave/{application.id}/povuci")
    assert "Upozorenje" not in apply(client, same_time).text
    assert count_applications(db_session) == 3


# --- The organization is told ---------------------------------------------------


def test_the_organizations_members_are_told_when_someone_applies(
    client: TestClient, db_session: Session, notifier: FakeNotifier
) -> None:
    owner, editor = (
        make_user(db_session, "vlasnik@example.com"),
        make_user(db_session, "urednik@example.com"),
    )
    offer = make_offer(db_session, verified_org(db_session, owner, editors=(editor,)))
    login_as(client, db_session, make_user(db_session, name="Lejla Volonterka"))

    apply(client, offer)

    assert sorted(email for email, _ in notifier.sent) == [
        "urednik@example.com",
        "vlasnik@example.com",
    ]
    message = notifier.sent[0][1]
    assert "Lejla Volonterka" not in message.body  # the name stays on the applicants page
    assert f"/ponude/{offer.id}/prijave" in message.body


def test_a_refused_application_tells_nobody(
    client: TestClient, db_session: Session, notifier: FakeNotifier
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    offer.spots = 1
    db_session.commit()
    make_application(db_session, offer, make_user(db_session), status=ApplicationStatus.accepted)
    login_as(client, db_session, make_user(db_session))

    apply(client, offer)

    assert notifier.sent == []


# --- Withdrawing from the offer page --------------------------------------------


def test_the_offer_page_lets_a_volunteer_withdraw(client: TestClient, db_session: Session) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    volunteer = make_user(db_session)
    login_as(client, db_session, volunteer)
    apply(client, offer)
    application = db_session.scalar(select(Application))

    page = client.get(f"/ponude/{offer.id}").text
    assert f'action="/prijave/{application.id}/povuci"' in page
    response = post(
        client,
        f"/prijave/{application.id}/povuci",
        {"nazad": "ponuda"},
        follow_redirects=False,
    )

    assert (response.status_code, response.headers["location"]) == (303, f"/ponude/{offer.id}")
    db_session.refresh(application)
    assert application.status == ApplicationStatus.withdrawn
    can_apply = f'action="/ponude/{offer.id}/javi-se"'
    assert can_apply in client.get(f"/ponude/{offer.id}").text


def test_withdrawing_from_my_applications_still_goes_back_there(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    login_as(client, db_session, make_user(db_session))
    apply(client, offer)
    application = db_session.scalar(select(Application))

    response = post(client, f"/prijave/{application.id}/povuci", {}, follow_redirects=False)

    assert response.headers["location"] == "/moje-prijave"


def test_nobody_can_withdraw_someone_elses_application_from_the_offer_page(
    client: TestClient, db_session: Session
) -> None:
    offer = make_offer(db_session, verified_org(db_session))
    login_as(client, db_session, make_user(db_session))
    apply(client, offer)
    application = db_session.scalar(select(Application))

    login_as(client, db_session, make_user(db_session))
    page = client.get(f"/ponude/{offer.id}").text
    response = post(client, f"/prijave/{application.id}/povuci", {"nazad": "ponuda"})

    assert f"/prijave/{application.id}/povuci" not in page
    assert response.status_code == 404
    db_session.refresh(application)
    assert application.status == ApplicationStatus.accepted

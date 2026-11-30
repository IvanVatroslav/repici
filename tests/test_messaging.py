"""Contact through the site: conversations, verification, notifications and safeguards."""

from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from contacts.models import PosterContact
from jobs.models import Job
from messaging.models import BlockedEmail, Conversation, Message, Participant
from reports.models import Report

from .conftest import (
    contact_data,
    contact_poster,
    manage_link_from_mail,
    post_report,
    thread_link_from_mail,
)

pytestmark = pytest.mark.django_db


def start(report, client=None, **overrides):
    client = client or Client()
    response = contact_poster(client, report, **overrides)
    assert response.status_code == 302, response.content.decode()[:3000]
    assert response["Location"] == "/poruka-poslana/"
    return client


def mails_to(address):
    return [m for m in mail.outbox if m.to == [address]]


# --- The contact form -------------------------------------------------------


def test_report_page_shows_contact_form_when_poster_accepts(contactable):
    report, _owner, _link = contactable
    html = Client().get(f"/oglas/{report.public_id}/").content.decode()
    assert f'action="/oglas/{report.public_id}/kontakt/"' in html
    assert 'name="website"' in html  # honeypot
    assert "Nikad nikome ne plaćaj" in html  # the safety banner, in Croatian


def test_owner_sees_no_contact_form_on_own_report(contactable):
    report, owner, _link = contactable
    html = owner.get(f"/oglas/{report.public_id}/").content.decode()
    assert 'name="consent"' not in html
    response = contact_poster(owner, report)
    assert response.status_code == 200
    assert not Conversation.objects.exists()


def test_no_form_without_contact_consent(client):
    post_report(client, "lost")  # consent_contact not ticked
    report = Report.objects.get()
    html = Client().get(f"/oglas/{report.public_id}/").content.decode()
    assert 'name="consent"' not in html
    response = contact_poster(Client(), report)
    assert response.status_code == 200
    assert not Conversation.objects.exists()


def test_no_form_on_resolved_or_expired_reports(contactable):
    report, _owner, _link = contactable
    Report.objects.filter(pk=report.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    assert 'name="consent"' not in Client().get(f"/oglas/{report.public_id}/").content.decode()
    contact_poster(Client(), report)
    report.refresh_from_db()
    report.resolve()
    contact_poster(Client(), report)
    assert not Conversation.objects.exists()


def test_start_conversation_creates_two_participants_and_one_email_to_sender(contactable):
    report, _owner, _link = contactable
    start(report)
    conversation = Conversation.objects.get()
    assert conversation.report == report
    roles = dict(conversation.participants.values_list("role", "email"))
    assert roles == {"poster": "", "sender": "finder@example.net"}
    assert conversation.messages.get().via_contact_form
    # Exactly one email to the (unverified) sender, with the thread link.
    sender_mails = mails_to("finder@example.net")
    assert len(sender_mails) == 1
    assert "/razgovor/" in sender_mails[0].body
    # The poster is verified, so the poster is notified.
    owner_mails = mails_to("owner@example.org")
    assert len(owner_mails) == 1
    assert "Mislim da sam vidio" in owner_mails[0].body


def test_tokens_are_stored_hashed(contactable):
    report, _owner, _link = contactable
    start(report)
    token = thread_link_from_mail(0).rstrip("/").split("/")[-1]
    sender = Participant.objects.get(role="sender")
    assert sender.token_hash and token not in sender.token_hash
    assert sender.token_matches(token)


def test_consent_and_email_are_required(contactable):
    report, _owner, _link = contactable
    response = contact_poster(Client(), report, consent=None)
    assert response.status_code == 400
    response = contact_poster(Client(), report, email="")
    assert response.status_code == 400
    assert not Conversation.objects.exists()


def test_honeypot_blocks_bots(contactable):
    report, _owner, _link = contactable
    response = contact_poster(Client(), report, website="http://spam.example")
    assert response.status_code == 400
    assert not Conversation.objects.exists()
    assert not mail.outbox


def test_first_name_cannot_carry_an_address(contactable):
    report, _owner, _link = contactable
    response = contact_poster(Client(), report, first_name="ana@example.net")
    assert response.status_code == 400
    response = contact_poster(Client(), report, first_name="Ana 0911234567")
    assert response.status_code == 400


def test_same_email_continues_the_same_conversation(contactable):
    report, _owner, _link = contactable
    start(report, email="Finder@Example.net")
    start(report, email="finder+again@example.net", message="Još nešto: imala je ogrlicu.")
    assert Conversation.objects.count() == 1
    assert Message.objects.count() == 2
    # Still exactly one email to the sender.
    assert len([m for m in mail.outbox if "finder" in m.to[0].lower()]) == 1


def test_different_email_starts_a_new_conversation(contactable):
    report, _owner, _link = contactable
    start(report)
    start(report, email="other@example.net")
    assert Conversation.objects.count() == 2


def test_writing_to_your_own_report_does_nothing_but_looks_the_same(contactable):
    report, _owner, _link = contactable
    response = contact_poster(Client(), report, email="OWNER@example.org")
    assert response.status_code == 302
    assert response["Location"] == "/poruka-poslana/"
    assert not Conversation.objects.exists()
    assert not mail.outbox


# --- Thread access and verification -----------------------------------------


def test_sender_link_verifies_address_and_shows_thread(contactable):
    report, _owner, _link = contactable
    start(report)
    link = thread_link_from_mail(0)
    sender = Participant.objects.get(role="sender")
    assert sender.email_verified_at is None
    browser = Client()
    response = browser.get(link)
    assert response.status_code == 200
    html = response.content.decode()
    assert "Mislim da sam vidio" in html
    sender.refresh_from_db()
    assert sender.email_verified_at is not None
    # The browser is remembered: the page works without the token.
    conversation = Conversation.objects.get()
    assert browser.get(f"/razgovor/{conversation.public_id}/").status_code == 200


def test_thread_without_link_or_cookie_is_refused(contactable):
    report, _owner, _link = contactable
    start(report)
    conversation = Conversation.objects.get()
    assert Client().get(f"/razgovor/{conversation.public_id}/").status_code == 403
    assert Client().get(f"/razgovor/{conversation.public_id}/wrong-token/").status_code == 403
    assert Client().get("/razgovor/doesnotexist/").status_code == 403


def test_poster_opens_thread_from_manage_page(contactable):
    report, owner, _link = contactable
    start(report)
    conversation = Conversation.objects.get()
    manage = owner.get(f"/oglas/{report.public_id}/vlasnik/").content.decode()
    assert f"/razgovor/{conversation.public_id}/" in manage
    assert "Ana" in manage
    response = owner.get(f"/razgovor/{conversation.public_id}/")
    assert response.status_code == 200
    assert response.context["thread"].is_poster


def test_unverified_poster_gets_no_email_but_sees_messages_on_manage_page(client):
    post_report(client, "lost", consent_contact="on")
    report = Report.objects.get()
    mail.outbox.clear()  # the owner link email; never opened
    start(report)
    assert mails_to("owner@example.org") == []
    assert len(mails_to("finder@example.net")) == 1
    manage = client.get(f"/oglas/{report.public_id}/vlasnik/").content.decode()
    assert "Potvrdi svoju adresu e-pošte" in manage
    assert "Mislim da sam vidio" in manage
    thread = client.get(f"/razgovor/{Conversation.objects.get().public_id}/")
    assert "nećeš dobiti e-poruku" in thread.content.decode()


def test_unverified_sender_gets_nothing_after_the_first_email(contactable):
    report, owner, _link = contactable
    start(report)
    conversation = Conversation.objects.get()
    mail.outbox.clear()
    response = owner.post(
        f"/razgovor/{conversation.public_id}/", {"action": "reply", "body": "Hvala! Javi se."}
    )
    assert response.status_code == 302
    assert Message.objects.count() == 2
    assert mail.outbox == []  # the sender never opened the link


def test_verified_sender_is_notified_of_replies(contactable):
    report, owner, _link = contactable
    start(report)
    Client().get(thread_link_from_mail(0))  # sender confirms
    mail.outbox.clear()
    conversation = Conversation.objects.get()
    owner.post(f"/razgovor/{conversation.public_id}/", {"action": "reply", "body": "Hvala!"})
    (notice,) = mail.outbox
    assert notice.to == ["finder@example.net"]
    assert "Hvala!" in notice.body
    assert "/razgovor/" in notice.body
    assert "Nikad nikome ne plaćaj" in notice.body


def test_new_email_rotates_the_link_but_the_browser_stays_in(contactable):
    report, owner, _link = contactable
    start(report)
    first_link = thread_link_from_mail(0)
    sender_browser = Client()
    sender_browser.get(first_link)
    mail.outbox.clear()
    conversation = Conversation.objects.get()
    owner.post(f"/razgovor/{conversation.public_id}/", {"action": "reply", "body": "Hvala!"})
    new_link = thread_link_from_mail()
    assert new_link != first_link
    assert Client().get(first_link).status_code == 403
    assert Client().get(new_link).status_code == 200
    assert sender_browser.get(first_link).status_code == 200  # cookie


# --- Notification coalescing ------------------------------------------------


def test_notifications_are_coalesced_per_ten_minutes(contactable, settings):
    report, _owner, _link = contactable
    sender_browser = start(report)
    conversation = Conversation.objects.get()
    assert len(mails_to("owner@example.org")) == 1  # first message: right away
    url = f"/razgovor/{conversation.public_id}/"
    sender_browser.get(thread_link_from_mail(0))
    for text in ("Druga poruka.", "Treća poruka."):
        sender_browser.post(url, {"action": "reply", "body": text})
    assert len(mails_to("owner@example.org")) == 1  # nothing more within 10 minutes
    poster = Participant.objects.get(role="poster")
    assert poster.notify_due_at is not None
    # Ten minutes later the worker's periodic sweep sends one email with both.
    Participant.objects.filter(pk=poster.pk).update(
        notify_due_at=timezone.now() - timedelta(seconds=1),
        last_notified_at=timezone.now() - timedelta(minutes=11),
    )
    settings.JOBS_RUN_INLINE = False
    call_command("run_worker", "--once")
    owner_mails = mails_to("owner@example.org")
    assert len(owner_mails) == 2
    assert "Druga poruka." in owner_mails[-1].body and "Treća poruka." in owner_mails[-1].body
    assert "Mislim da sam vidio" not in owner_mails[-1].body  # already notified
    poster.refresh_from_db()
    assert poster.notify_due_at is None


def test_delayed_notification_job_is_queued_with_the_remaining_time(contactable, settings):
    report, _owner, _link = contactable
    sender_browser = start(report)
    sender_browser.get(thread_link_from_mail(0))
    conversation = Conversation.objects.get()
    settings.JOBS_RUN_INLINE = False
    sender_browser.post(
        f"/razgovor/{conversation.public_id}/", {"action": "reply", "body": "Još jedna."}
    )
    job = Job.objects.get(task="messaging.notify")
    wait = (job.run_after - timezone.now()).total_seconds()
    assert 590 <= wait <= 600
    # Running it early (for example a duplicate) sends nothing.
    Job.objects.filter(pk=job.pk).update(run_after=timezone.now())
    count = len(mail.outbox)
    call_command("run_worker", "--once")
    assert len(mail.outbox) == count


# --- Safeguards ------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Pogledaj https://example.com/macka",
        "Slike su na bit.ly/abc123",
        "Uplati na HR12 1001 0051 8630 0016 0 pa ti vratim mačku",
        "www.prevara.hr",
    ],
)
def test_links_and_ibans_are_refused_with_a_croatian_explanation(contactable, text):
    report, _owner, _link = contactable
    response = contact_poster(Client(), report, message=text)
    assert response.status_code == 400
    assert "poveznic" in response.content.decode()
    assert not Conversation.objects.exists()


def test_phone_numbers_and_own_email_are_allowed(contactable):
    report, _owner, _link = contactable
    start(report, message="Nazovi me na 091 555 1234 ili piši na ana.finder@gmail.com")
    assert Message.objects.count() == 1


def test_reply_with_link_is_refused(contactable):
    report, owner, _link = contactable
    start(report)
    conversation = Conversation.objects.get()
    response = owner.post(
        f"/razgovor/{conversation.public_id}/",
        {"action": "reply", "body": "vidi www.example.com"},
    )
    assert response.status_code == 400
    assert "poveznic" in response.content.decode()
    assert Message.objects.count() == 1


def test_risky_message_is_stored_and_the_recipient_is_warned(contactable):
    report, owner, _link = contactable
    sender_browser = start(
        report, message="Imam tvoju mačku. Pošalji mi kod iz poruke i 50 eura za prijevoz."
    )
    message = Message.objects.get()
    assert message.is_risky and set(message.risk_categories) == {"money", "code"}
    conversation = Conversation.objects.get()
    assert conversation.has_risky
    html = owner.get(f"/razgovor/{conversation.public_id}/").content.decode()
    assert "Oprezno s ovom porukom" in html
    # The author does not get the warning about their own message.
    sender_browser.get(thread_link_from_mail(0))
    html = sender_browser.get(f"/razgovor/{conversation.public_id}/").content.decode()
    assert "Oprezno s ovom porukom" not in html
    # The notification email warns too.
    assert "prijevara" in mails_to("owner@example.org")[0].body


def test_secret_mark_reminder_only_for_the_owner(contactable):
    report, owner, _link = contactable
    sender_browser = start(report)
    sender_browser.get(thread_link_from_mail(0))
    conversation = Conversation.objects.get()
    url = f"/razgovor/{conversation.public_id}/"
    owner_html = owner.get(url).content.decode()
    assert "tajni znak" in owner_html
    assert "bijela zvjezdica na prsima" in owner_html
    sender_html = sender_browser.get(url).content.decode()
    assert "tajni znak" not in sender_html
    assert "bijela zvjezdica" not in sender_html


def test_starting_conversations_is_rate_limited_per_ip(contactable, settings):
    report, _owner, _link = contactable
    settings.CONTACT_START_IP_LIMIT = 2
    browser = Client()
    for n in range(2):
        start(report, client=browser, email=f"f{n}@example.net")
    response = contact_poster(browser, report, email="f9@example.net")
    assert response.status_code == 429
    assert Conversation.objects.count() == 2


def test_starting_conversations_is_rate_limited_per_sender_email(client, settings):
    settings.CONTACT_START_EMAIL_LIMIT = 2
    reports = []
    for _seed in range(3):
        browser = Client()
        post_report(browser, "lost", consent_contact="on")
        reports.append(Report.objects.latest("id"))
    for r in reports[:2]:
        start(r, client=Client(REMOTE_ADDR=f"10.0.0.{r.pk % 250}"))
    response = contact_poster(Client(REMOTE_ADDR="10.9.9.9"), reports[2])
    assert response.status_code == 429


def test_messages_per_conversation_are_rate_limited(contactable, settings):
    report, owner, _link = contactable
    settings.MESSAGE_RATE_LIMIT = 3
    start(report)
    conversation = Conversation.objects.get()
    url = f"/razgovor/{conversation.public_id}/"
    owner.post(url, {"action": "reply", "body": "1"})
    owner.post(url, {"action": "reply", "body": "2"})
    response = owner.post(url, {"action": "reply", "body": "3"}, follow=True)
    assert "Previše poruka" in response.content.decode()
    assert Message.objects.count() == 3


def test_blocked_sender_cannot_start_or_continue(contactable):
    report, owner, _link = contactable
    sender_browser = start(report)
    sender_browser.get(thread_link_from_mail(0))
    BlockedEmail.block("FINDER@example.net")
    conversation = Conversation.objects.get()
    response = sender_browser.post(
        f"/razgovor/{conversation.public_id}/", {"action": "reply", "body": "Hej"}, follow=True
    )
    assert "Tvoju poruku nije moguće poslati." in response.content.decode()
    response = contact_poster(Client(), report, email="finder+x@example.net")
    assert response.status_code == 400
    assert "Tvoju poruku nije moguće poslati." in response.content.decode()
    assert Message.objects.count() == 1
    # Dots matter outside Gmail, so this is a different address and may write.
    start(report, email="f.i.n.d.e.r@example.net")
    assert Message.objects.count() == 2


def test_either_participant_can_close(contactable):
    report, owner, _link = contactable
    sender_browser = start(report)
    sender_browser.get(thread_link_from_mail(0))
    conversation = Conversation.objects.get()
    url = f"/razgovor/{conversation.public_id}/"
    sender_browser.post(url, {"action": "close"})
    conversation.refresh_from_db()
    assert conversation.status == "closed" and conversation.closed_by == "sender"
    owner.post(url, {"action": "reply", "body": "Ima li koga?"})
    assert Message.objects.count() == 1
    assert 'name="body"' not in owner.get(url).content.decode()
    # The contact form cannot reopen it either.
    response = contact_poster(Client(), report)
    assert response.status_code == 400
    assert Message.objects.count() == 1


def test_report_conversation_flags_it(contactable):
    report, owner, _link = contactable
    start(report)
    conversation = Conversation.objects.get()
    owner.post(f"/razgovor/{conversation.public_id}/", {"action": "flag", "reason": "Traži novac."})
    conversation.refresh_from_db()
    assert conversation.is_flagged and conversation.flagged_by == "poster"
    assert conversation.flag_reason == "Traži novac."


def test_poster_resolves_report_from_thread(contactable):
    report, owner, _link = contactable
    sender_browser = start(report)
    sender_browser.get(thread_link_from_mail(0))
    conversation = Conversation.objects.get()
    url = f"/razgovor/{conversation.public_id}/"
    # The sender cannot.
    sender_browser.post(url, {"action": "resolve"})
    report.refresh_from_db()
    assert report.status == "active"
    assert 'value="resolve"' not in sender_browser.get(url).content.decode()
    owner.post(url, {"action": "resolve"})
    report.refresh_from_db()
    assert report.status == "resolved" and report.resolved_at


def test_owner_can_turn_contact_form_off_and_on(contactable):
    report, owner, _link = contactable
    owner.post(f"/oglas/{report.public_id}/vlasnik/kontakt/", {"allow": "0"})
    assert not PosterContact.objects.get(report=report).consent_contact
    assert 'name="consent"' not in Client().get(f"/oglas/{report.public_id}/").content.decode()
    owner.post(f"/oglas/{report.public_id}/vlasnik/kontakt/", {"allow": "1"})
    assert PosterContact.objects.get(report=report).consent_contact
    assert Client().post(f"/oglas/{report.public_id}/vlasnik/kontakt/").status_code == 403


def test_deleting_the_report_closes_and_keeps_conversations(contactable):
    report, owner, link = contactable
    start(report)
    owner.post(link + "obrisi/")
    conversation = Conversation.objects.get()
    assert conversation.report is None
    assert conversation.status == "closed" and conversation.report_gone_at
    assert Participant.objects.get(role="poster").contact is None


# --- Retention ---------------------------------------------------------------


def test_retention_deletes_conversations_90_days_after_resolution(contactable):
    from messaging.services import purge_old_conversations

    report, _owner, _link = contactable
    start(report)
    report.resolve()
    assert purge_old_conversations() == 0
    Report.objects.filter(pk=report.pk).update(resolved_at=timezone.now() - timedelta(days=91))
    assert purge_old_conversations() == 1
    assert not Conversation.objects.exists()
    assert not Message.objects.exists() and not Participant.objects.exists()
    assert Report.objects.filter(pk=report.pk).exists()


def test_retention_after_expiry_and_after_deletion(contactable, settings):
    from messaging.services import purge_old_conversations

    report, owner, link = contactable
    start(report)
    start(report, email="other@example.net")
    Report.objects.filter(pk=report.pk).update(expires_at=timezone.now() - timedelta(days=89))
    assert purge_old_conversations() == 0
    settings.MESSAGE_RETENTION_DAYS = 30
    assert purge_old_conversations() == 2

    post_report(owner, "found", consent_contact="on")
    other = Report.objects.latest("id")
    start(other)
    other.delete_with_files()
    assert purge_old_conversations() == 0
    Conversation.objects.update(report_gone_at=timezone.now() - timedelta(days=31))
    assert purge_old_conversations() == 1


def test_retention_deletes_contact_but_keeps_anonymous_report(contactable):
    from contacts.retention import purge_old_contacts

    report, _owner, _link = contactable
    report.resolve()
    assert purge_old_contacts() == 0
    Report.objects.filter(pk=report.pk).update(resolved_at=timezone.now() - timedelta(days=91))
    assert purge_old_contacts() == 1
    report.refresh_from_db()
    assert not PosterContact.objects.filter(report=report).exists()
    assert report.secret_mark == "" and report.microchip_number == ""
    assert Client().get(f"/oglas/{report.public_id}/").status_code == 200


def test_retention_jobs_run_in_the_worker(contactable, settings):
    report, _owner, _link = contactable
    start(report)
    Report.objects.filter(pk=report.pk).update(expires_at=timezone.now() - timedelta(days=100))
    settings.JOBS_RUN_INLINE = False
    call_command("run_worker", "--once")
    assert not Conversation.objects.exists()
    assert not PosterContact.objects.filter(report=report).exists()


def test_report_without_contact_cannot_be_extended(contactable):
    report, owner, _link = contactable
    PosterContact.objects.filter(report=report).delete()
    Report.objects.filter(pk=report.pk).update(
        status="expired", expires_at=timezone.now() - timedelta(days=1)
    )
    owner.post(f"/oglas/{report.public_id}/vlasnik/produlji/")
    report.refresh_from_db()
    assert report.status == "expired"


def test_contact_data_helper_matches_form():
    assert set(contact_data()) == {"message", "email", "first_name", "consent", "website"}


def test_manage_link_helper_still_works(client):
    post_report(client, "spotted")
    assert "/vlasnik/" in manage_link_from_mail()

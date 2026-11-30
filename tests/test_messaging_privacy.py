"""The privacy boundary for contact through the site.

Neither participant may ever see the other's email address, or the poster's
phone number, on any page, in GeoJSON or in any email, unless they typed it
into a message themselves. The secret mark reaches only the owner, and never
any email. A link for one conversation never opens another.
"""

import json

import pytest
from django.core import mail
from django.db.models import Model
from django.test import Client

from messaging.models import BlockedEmail, Conversation, Message, Participant
from reports.models import Report

from .conftest import contact_poster, manage_link_from_mail, post_report, thread_link_from_mail

pytestmark = pytest.mark.django_db

POSTER = {
    "email": "secret-poster-addr@example.org",
    "phone": "+385 98 765 4321",
    "secret_mark": "QWERTY crni prsten oko lijevog oka",
    "microchip_number": "191100000999888",
}
SENDER_EMAIL = "secret-sender-addr@example.net"


def _bodies_and_headers():
    return [(m.to, m.message().as_string()) for m in mail.outbox]


@pytest.fixture
def exchange():
    """Post, confirm, start a conversation, confirm the sender, two messages each way."""
    owner = Client()
    response = post_report(
        owner,
        "lost",
        email=POSTER["email"],
        phone=POSTER["phone"],
        secret_mark=POSTER["secret_mark"],
        microchip_number=POSTER["microchip_number"],
        consent_contact="on",
    )
    assert response.status_code == 302
    report = Report.objects.get()
    owner.get(manage_link_from_mail())  # poster confirms

    sender = Client()
    response = contact_poster(sender, report, email=SENDER_EMAIL, first_name="Iva")
    assert response.status_code == 302
    sender_mail = next(m for m in mail.outbox if m.to == [SENDER_EMAIL])
    sender_link = thread_link_from_mail(mail.outbox.index(sender_mail))
    assert sender.get(sender_link).status_code == 200  # sender confirms
    conversation = Conversation.objects.get()
    url = f"/razgovor/{conversation.public_id}/"
    for text in ("Prva poruka vlasnika.", "Druga poruka vlasnika."):
        assert owner.post(url, {"action": "reply", "body": text}).status_code == 302
        Participant.objects.update(notify_due_at=None, last_notified_at=None)
    assert sender.post(url, {"action": "reply", "body": "Druga poruka nalaznika."}).status_code
    Participant.objects.update(notify_due_at=None, last_notified_at=None)
    assert owner.post(url, {"action": "reply", "body": "Treća poruka vlasnika."}).status_code
    assert Message.objects.count() == 5
    return report, conversation, owner, sender, sender_link


def _sender_pages(report, conversation, sender_link):
    pid = report.public_id
    return [
        f"/razgovor/{conversation.public_id}/",
        sender_link,
        f"/oglas/{pid}/",
        f"/oglas/{pid}/kontakt/",
        "/poruka-poslana/",
        "/oglasi/",
        "/oglasi/karta.geojson",
        "/oglasi/karta.geojson?scope=all",
    ]


def _poster_pages(report, conversation):
    pid = report.public_id
    return [
        f"/razgovor/{conversation.public_id}/",
        f"/oglas/{pid}/vlasnik/",
        f"/oglas/{pid}/",
        "/oglasi/karta.geojson",
    ]


def test_sender_never_sees_poster_contact_or_secret_mark(exchange):
    report, conversation, _owner, sender, sender_link = exchange
    for url in _sender_pages(report, conversation, sender_link):
        response = sender.get(url)
        assert response.status_code == 200, url
        body = response.content.decode()
        for label, value in POSTER.items():
            assert value not in body, f"poster {label} leaked to the sender on {url}"
        assert "secret-poster-addr" not in body


def test_poster_never_sees_sender_address(exchange):
    report, conversation, owner, _sender, _link = exchange
    for url in _poster_pages(report, conversation):
        response = owner.get(url)
        assert response.status_code == 200, url
        body = response.content.decode()
        assert SENDER_EMAIL not in body, url
        assert "secret-sender-addr" not in body, url
    # The owner does see the first name the sender chose to give.
    assert "Iva" in owner.get(f"/razgovor/{conversation.public_id}/").content.decode()


def test_secret_mark_only_on_the_owners_thread_page(exchange):
    report, conversation, owner, sender, _link = exchange
    url = f"/razgovor/{conversation.public_id}/"
    assert POSTER["secret_mark"] in owner.get(url).content.decode()
    assert POSTER["secret_mark"] not in sender.get(url).content.decode()
    assert sender.get(url).context["thread"].secret_mark == ""


def test_no_email_contains_the_other_party_or_the_secret_mark(exchange):
    sent = _bodies_and_headers()
    to_sender = [text for to, text in sent if to == [SENDER_EMAIL]]
    to_poster = [text for to, text in sent if to == [POSTER["email"]]]
    assert len(to_sender) >= 2 and len(to_poster) >= 3  # link + notices; owner link + notices
    for text in to_sender:
        assert POSTER["email"] not in text
        assert POSTER["phone"] not in text
        assert "secret-poster-addr" not in text
    for text in to_poster:
        assert SENDER_EMAIL not in text
        assert "secret-sender-addr" not in text
    for _to, text in sent:
        assert POSTER["secret_mark"] not in text
        assert "QWERTY" not in text
        assert POSTER["microchip_number"] not in text


def test_geojson_has_no_contact_data(exchange):
    raw = Client().get("/oglasi/karta.geojson?scope=all").content.decode()
    data = json.loads(raw)
    assert data["features"]
    for value in [*POSTER.values(), SENDER_EMAIL]:
        assert value not in raw


def test_an_address_typed_in_a_message_is_passed_on(exchange):
    """The one way an address reaches the other side: someone writes it."""
    _report, conversation, owner, sender, _link = exchange
    url = f"/razgovor/{conversation.public_id}/"
    sender.post(url, {"action": "reply", "body": "Moj broj je 091 222 3333."})
    assert "091 222 3333" in owner.get(url).content.decode()


def test_thread_templates_never_receive_model_instances(exchange):
    report, conversation, owner, sender, sender_link = exchange
    pages = [(sender, u) for u in _sender_pages(report, conversation, sender_link)]
    pages += [(owner, f"/razgovor/{conversation.public_id}/")]
    pages += [(Client(), f"/oglas/{report.public_id}/kontakt/"), (Client(), "/poruka-poslana/")]
    for browser, url in pages:
        response = browser.get(url)
        if response.context is None:
            continue  # JSON
        for ctx in response.context:
            for key, value in ctx.flatten().items():
                if key in {"form", "reply_form", "flag_form", "view", "user", "perms", "request"}:
                    continue
                values = value if isinstance(value, (list, tuple)) else [value]
                for item in values:
                    if isinstance(item, Model):
                        pytest.fail(f"model instance {key!r} passed to template on {url}")


def test_a_link_for_one_conversation_does_not_open_another(exchange):
    report, conversation_a, _owner, sender_a, link_a = exchange
    sender_b = Client()
    assert contact_poster(sender_b, report, email="b@example.net").status_code == 302
    conversation_b = Conversation.objects.exclude(pk=conversation_a.pk).get()
    token_a = link_a.rstrip("/").split("/")[-1]
    # A's token in B's URL.
    assert Client().get(f"/razgovor/{conversation_b.public_id}/{token_a}/").status_code == 403
    # A's browser (participant cookie) cannot open B.
    assert sender_a.get(f"/razgovor/{conversation_b.public_id}/").status_code == 403
    assert sender_a.get(f"/razgovor/{conversation_b.public_id}/{token_a}/").status_code == 403
    # Nor post into it.
    response = sender_a.post(
        f"/razgovor/{conversation_b.public_id}/", {"action": "reply", "body": "upad"}
    )
    assert response.status_code == 403
    assert not conversation_b.messages.filter(body="upad").exists()
    # The owner of report 1 is the poster in both, and can open both.


def test_poster_token_does_not_open_another_report_conversation(exchange):
    report, conversation_a, owner, _sender, _link = exchange
    other_owner = Client()
    post_report(other_owner, "found", consent_contact="on", email="x@example.org")
    other = Report.objects.exclude(pk=report.pk).get()
    other_owner.get(manage_link_from_mail())
    assert contact_poster(Client(), other, email="c@example.net").status_code == 302
    conversation_c = Conversation.objects.get(report=other)
    # The first report's owner has no access to the other report's conversation.
    assert owner.get(f"/razgovor/{conversation_c.public_id}/").status_code == 403


def test_blocked_sender_cannot_post(exchange):
    report, conversation, _owner, sender, _link = exchange
    BlockedEmail.block(SENDER_EMAIL)
    count = Message.objects.count()
    sender.post(f"/razgovor/{conversation.public_id}/", {"action": "reply", "body": "Opet ja"})
    response = contact_poster(Client(), report, email=SENDER_EMAIL.upper())
    assert response.status_code == 400
    response = contact_poster(Client(), report, email="secret-sender-addr+2@example.net")
    assert response.status_code == 400
    assert Message.objects.count() == count
    # The error does not say why.
    assert "blok" not in response.content.decode().lower()


def test_blocklist_stores_only_a_hash():
    entry = BlockedEmail.block("Someone@Example.org")
    assert "someone" not in entry.email_hash and "@" not in entry.email_hash
    assert len(entry.email_hash) == 64

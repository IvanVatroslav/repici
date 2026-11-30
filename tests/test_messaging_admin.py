import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from messaging.models import BlockedEmail, Conversation, email_hash

from .conftest import contact_poster

pytestmark = pytest.mark.django_db


@pytest.fixture
def moderator(db):
    get_user_model().objects.create_superuser("mod", "mod@example.org", "pw-for-tests-only")
    c = Client()
    c.login(username="mod", password="pw-for-tests-only")
    return c


@pytest.fixture
def conversation(contactable):
    report, owner, _link = contactable
    contact_poster(Client(), report, message="Pošalji mi kod iz poruke.")
    conv = Conversation.objects.get()
    owner.post(f"/razgovor/{conv.public_id}/", {"action": "flag", "reason": "traži kod"})
    conv.refresh_from_db()
    return conv


def test_changelist_filters_and_search(moderator, conversation):
    base = "/admin/messaging/conversation/"
    for query in (
        "",
        "?is_flagged__exact=1",
        "?status__exact=open",
        "?status__exact=closed",
        "?has_risky__exact=1",
        "?q=kod+iz+poruke",
        "?q=finder%40example.net",
        f"?q={conversation.report.public_id}",
    ):
        response = moderator.get(base + query)
        assert response.status_code == 200, query
    assert conversation.public_id in moderator.get(base + "?is_flagged__exact=1").content.decode()
    assert conversation.public_id in moderator.get(base + "?q=kod+iz+poruke").content.decode()
    assert (
        conversation.public_id not in moderator.get(base + "?status__exact=closed").content.decode()
    )


def test_change_page_shows_messages_and_participants(moderator, conversation):
    html = moderator.get(
        f"/admin/messaging/conversation/{conversation.pk}/change/"
    ).content.decode()
    assert "Pošalji mi kod iz poruke." in html  # moderators can read messages
    assert "finder@example.net" in html


def test_message_admin(moderator, conversation):
    response = moderator.get("/admin/messaging/message/?is_risky__exact=1")
    assert response.status_code == 200
    assert "Pošalji mi kod" in response.content.decode()


def test_close_action(moderator, conversation):
    moderator.post(
        "/admin/messaging/conversation/",
        {"action": "close_conversations", "_selected_action": [conversation.pk]},
    )
    conversation.refresh_from_db()
    assert conversation.status == "closed" and conversation.closed_by == "admin"


def test_block_sender_action(moderator, conversation):
    moderator.post(
        "/admin/messaging/conversation/",
        {"action": "block_senders", "_selected_action": [conversation.pk]},
    )
    conversation.refresh_from_db()
    assert conversation.status == "closed"
    assert BlockedEmail.objects.filter(email_hash=email_hash("finder@example.net")).exists()
    response = contact_poster(Client(), conversation.report, email="finder@example.net")
    assert response.status_code == 400


def test_add_blocked_address_in_admin_stores_hash(moderator, db):
    response = moderator.post(
        "/admin/messaging/blockedemail/add/", {"email": "Spammer@Example.com", "note": "spam"}
    )
    assert response.status_code == 302
    entry = BlockedEmail.objects.get()
    assert entry.email_hash == email_hash("spammer@example.com")
    assert "spammer" not in str(entry.__dict__)
    # Searching by address finds the hash.
    html = moderator.get("/admin/messaging/blockedemail/?q=spammer%40example.com").content.decode()
    assert entry.email_hash[:16] in html
    # Adding it twice is refused.
    response = moderator.post(
        "/admin/messaging/blockedemail/add/", {"email": "spammer+x@example.com", "note": ""}
    )
    assert response.status_code == 200
    assert BlockedEmail.objects.count() == 1

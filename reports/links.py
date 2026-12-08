"""Video and fundraiser links on a report: checked by fixed rules, never fetched.

A poster may add one video link (Instagram, TikTok, YouTube or Facebook) and,
when ``FUNDRAISING`` is on, one link to a fundraiser on a site listed in
``FUNDRAISER_HOSTS``. The site never hosts a video and never handles money.

Everything here works on the text of the address alone: the scheme must be
https, the host must be on a fixed list and the path must have a known shape.
Nothing in this module (or anywhere else in the app) requests these
addresses, so checking a link costs nothing and cannot be used to make the
server call another machine. The stored address is rebuilt from the parts
that identify the video or the fundraiser, so tracking query strings
(``?igsh=...``, ``?si=...``, ``utm_...``) never reach the page.

An embed address is given only where the provider documents an embeddable
player for that kind of link, or where it was checked by hand (see
docs/DECISIONS.md, "Video and fundraiser links"). Short links that would
need resolving (``fb.watch``, Facebook ``/share/`` links) and Facebook reels
are shown as plain outbound links instead.

Public pages load an embed address only after the visitor presses the play
button (``static/js/video-embed.js``), because these players set trackers.
"""

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.text import get_text_list
from django.utils.translation import gettext_lazy as _

MAX_LENGTH = 300
HTTPS_PORT = 443

INSTAGRAM = "instagram"
TIKTOK = "tiktok"
YOUTUBE = "youtube"
FACEBOOK = "facebook"

# Shown on the play button, and in the line saying where the video comes from.
WATCH_LABEL = {
    INSTAGRAM: _("Watch the video on Instagram"),
    TIKTOK: _("Watch the video on TikTok"),
    YOUTUBE: _("Watch the video on YouTube"),
    FACEBOOK: _("Watch the video on Facebook"),
}
EMBED_NOTE = {
    INSTAGRAM: _("The video comes from Instagram and loads only when you press the button."),
    TIKTOK: _("The video comes from TikTok and loads only when you press the button."),
    YOUTUBE: _("The video comes from YouTube and loads only when you press the button."),
    FACEBOOK: _("The video comes from Facebook and loads only when you press the button."),
}
PROVIDER_NAME = {INSTAGRAM: "Instagram", TIKTOK: "TikTok", YOUTUBE: "YouTube", FACEBOOK: "Facebook"}

# The iframe's sandbox, without allow-top-navigation, so a player can never
# move the report page elsewhere. Only for players seen playing with it in
# Chrome (4 December 2026: YouTube, an Instagram reel, a Facebook video).
# TikTok answered every try with "rate limited", sandboxed or not, so its
# player gets no sandbox rather than an unproven one.
PLAYER_SANDBOX = (
    "allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox"
)
SANDBOXED = (INSTAGRAM, YOUTUBE, FACEBOOK)

LINK_NOTE = {
    INSTAGRAM: _("The link opens the video on Instagram."),
    TIKTOK: _("The link opens the video on TikTok."),
    YOUTUBE: _("The link opens the video on YouTube."),
    FACEBOOK: _("The link opens the video on Facebook."),
}

VIDEO_ERROR = _(
    "This is not a video link we can accept. Paste the whole link, starting with https://, "
    "to a video on Instagram (reel or post), TikTok, YouTube or Facebook."
)
FUNDRAISER_ERROR = _(
    "This is not a fundraiser link we can accept. Paste the whole link, starting with "
    "https://, to a fundraiser on %(hosts)s."
)

_INSTAGRAM_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}
_TIKTOK_HOSTS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com"}
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
_FACEBOOK_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com"}

# Digits are written [0-9], never \d: in Python \d also matches Arabic-Indic,
# fullwidth and other Unicode digits, which would end up in embed addresses.

# /reel/<code>/, /p/<code>/, /tv/<code>/, also /reels/<code>/ and the newer
# /<account>/reel/<code>/ share form.
_INSTAGRAM_PATH = re.compile(r"/(?:[A-Za-z0-9._]{1,30}/)?(reels?|p|tv)/([A-Za-z0-9_-]{5,64})/?")
_TIKTOK_PATH = re.compile(r"/(@[A-Za-z0-9._]{1,40})/video/([0-9]{5,25})/?")
_YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_YOUTUBE_SHORTS = re.compile(r"/shorts/([A-Za-z0-9_-]{11})/?")
_YOUTUBE_SHORT_LINK = re.compile(r"/([A-Za-z0-9_-]{11})/?")
_FACEBOOK_VIDEOS = re.compile(
    r"/([A-Za-z0-9.\-]{1,80})/videos/(?:[A-Za-z0-9.\-]{1,120}/)?([0-9]{5,25})/?"
)
_FACEBOOK_REEL = re.compile(r"/reel/([0-9]{5,25})/?")
_FACEBOOK_SHARE = re.compile(r"/share/([vr])/([A-Za-z0-9]{5,40})/?")
_FB_WATCH = re.compile(r"/([A-Za-z0-9_-]{5,40})/?")
_DIGITS = re.compile(r"[0-9]{5,25}")

# Fundraiser path shapes for the default hosts; other hosts added through
# FUNDRAISER_HOSTS get the generic rule below.
_FUNDRAISER_PATHS = {
    "gofundme.com": re.compile(r"/f/[A-Za-z0-9-]{1,120}/?"),
    "4fund.com": re.compile(
        r"/(?:[a-z]{2}/)?(?:[a-z0-9]{6}(?:/s/[A-Za-z0-9-]{1,80})?|profile/[a-z0-9-]{1,120})/?"
    ),
}
_GENERIC_PATH = re.compile(r"/[A-Za-z0-9._~\-]+(?:/[A-Za-z0-9._~\-]+)*/?")


class LinkError(ValueError):
    pass


@dataclass(frozen=True)
class VideoLink:
    provider: str
    url: str  # canonical, shown and stored
    embed_url: str = ""  # "" when the link is shown as a plain outbound link
    portrait: bool = False  # reels, shorts and TikToks are upright

    @property
    def watch_label(self) -> str:
        return str(WATCH_LABEL[self.provider])

    @property
    def frame_title(self) -> str:
        return str(_("Video: %(site)s") % {"site": PROVIDER_NAME[self.provider]})

    @property
    def sandbox(self) -> str:
        return PLAYER_SANDBOX if self.provider in SANDBOXED else ""

    @property
    def note(self) -> str:
        return str(EMBED_NOTE[self.provider] if self.embed_url else LINK_NOTE[self.provider])


@dataclass(frozen=True)
class FundraiserLink:
    url: str
    host: str


def _split(raw: str):
    """Split an address and check what every allowed link has in common."""
    text = (raw or "").strip()
    if not text or len(text) > MAX_LENGTH or any(c.isspace() for c in text):
        raise LinkError("empty, too long or contains spaces")
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError as exc:
        raise LinkError("unparsable") from exc
    if parts.scheme.lower() != "https":
        raise LinkError("not https")
    # "https://www.instagram.com@evil.example/" shows a known name but leads
    # to evil.example, and another port is another service on the same name.
    if parts.username is not None or parts.password is not None:
        raise LinkError("user info in the address")
    if port not in (None, HTTPS_PORT):
        raise LinkError("unusual port")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise LinkError("no host")
    return host, parts.path or "/", parts.query


def _full(pattern: re.Pattern, path: str):
    match = pattern.fullmatch(path)
    if match is None:
        raise LinkError("unknown path")
    return match


def parse_video(raw: str) -> VideoLink:
    """The provider, canonical address and embed address of a video link.

    Raises LinkError for anything that is not a known video address.
    """
    host, path, query = _split(raw)
    if host in _INSTAGRAM_HOSTS:
        kind, code = _full(_INSTAGRAM_PATH, path).groups()
        kind = "reel" if kind.startswith("reel") else kind
        url = f"https://www.instagram.com/{kind}/{code}/"
        return VideoLink(INSTAGRAM, url, url + "embed/", portrait=kind == "reel")
    if host in _TIKTOK_HOSTS:
        user, video_id = _full(_TIKTOK_PATH, path).groups()
        return VideoLink(
            TIKTOK,
            f"https://www.tiktok.com/{user}/video/{video_id}",
            f"https://www.tiktok.com/player/v1/{video_id}",
            portrait=True,
        )
    if host in _YOUTUBE_HOSTS or host == "youtu.be":
        if host == "youtu.be":
            video_id, shorts = _full(_YOUTUBE_SHORT_LINK, path).group(1), False
        elif path.rstrip("/") == "/watch":
            video_id = (parse_qs(query).get("v") or [""])[0]
            if not _YOUTUBE_ID.fullmatch(video_id):
                raise LinkError("no video id")
            shorts = False
        else:
            video_id, shorts = _full(_YOUTUBE_SHORTS, path).group(1), True
        url = (
            f"https://www.youtube.com/shorts/{video_id}"
            if shorts
            else f"https://www.youtube.com/watch?v={video_id}"
        )
        return VideoLink(
            YOUTUBE, url, f"https://www.youtube-nocookie.com/embed/{video_id}", portrait=shorts
        )
    if host in _FACEBOOK_HOSTS:
        return _facebook(path, query)
    if host == "fb.watch":
        code = _full(_FB_WATCH, path).group(1)
        # A short link: only Facebook knows which video it means.
        return VideoLink(FACEBOOK, f"https://fb.watch/{code}/")
    raise LinkError("host not allowed")


def _facebook(path: str, query: str) -> VideoLink:
    if path.rstrip("/") == "/watch":
        video_id = (parse_qs(query).get("v") or [""])[0]
        if not _DIGITS.fullmatch(video_id):
            raise LinkError("no video id")
        return _facebook_embeddable(f"https://www.facebook.com/watch/?v={video_id}")
    if match := _FACEBOOK_VIDEOS.fullmatch(path):
        page, video_id = match.groups()
        if not page.strip("."):
            raise LinkError("a page name of dots only")  # "/../videos/1/" is not a page
        return _facebook_embeddable(f"https://www.facebook.com/{page}/videos/{video_id}/")
    if match := _FACEBOOK_REEL.fullmatch(path):
        # Whether the video player plugin shows reels was not confirmed.
        return VideoLink(FACEBOOK, f"https://www.facebook.com/reel/{match.group(1)}/")
    if match := _FACEBOOK_SHARE.fullmatch(path):
        kind, token = match.groups()
        # Share links redirect to the video; resolving them would mean fetching.
        return VideoLink(FACEBOOK, f"https://www.facebook.com/share/{kind}/{token}/")
    raise LinkError("unknown path")


def _facebook_embeddable(url: str) -> VideoLink:
    embed = (
        "https://www.facebook.com/plugins/video.php?href="
        + quote(url, safe="")
        + "&show_text=false"
    )
    return VideoLink(FACEBOOK, url, embed)


def _bare_host(entry: str) -> str:
    """A FUNDRAISER_HOSTS entry as a bare host name, also when it was written
    as an address ("https://www.4fund.com/" is "4fund.com")."""
    entry = entry.strip().lower()
    if "://" not in entry:
        entry = "https://" + entry
    try:
        host = urlsplit(entry).hostname or ""
    except ValueError:
        return ""
    return host.rstrip(".").removeprefix("www.")


def fundraiser_hosts() -> list[str]:
    return [host for host in map(_bare_host, settings.FUNDRAISER_HOSTS) if host]


def hosts_text() -> str:
    """The accepted hosts for a sentence: "4fund.com ili gofundme.com"."""
    return str(get_text_list(fundraiser_hosts()))  # Django's own "or", "ili" in Croatian


def parse_fundraiser(raw: str) -> FundraiserLink:
    """The canonical address of a fundraiser on one of ``FUNDRAISER_HOSTS``."""
    host, path, _query = _split(raw)
    bare = host.removeprefix("www.")
    if bare not in fundraiser_hosts():
        raise LinkError("host not allowed")
    _full(_FUNDRAISER_PATHS.get(bare, _GENERIC_PATH), path)
    return FundraiserLink(url=f"https://{host}{path}", host=bare)


def video_or_none(stored: str) -> VideoLink | None:
    """For pages: a stored link parsed again, or None (also for anything odd)."""
    if not stored:
        return None
    try:
        return parse_video(stored)
    except LinkError:
        return None


def fundraiser_or_none(stored: str) -> FundraiserLink | None:
    if not stored:
        return None
    try:
        return parse_fundraiser(stored)
    except LinkError:
        return None


def clean_video(raw: str) -> str:
    """Form and model validation: the canonical address, or a ValidationError."""
    if not (raw or "").strip():
        return ""
    try:
        return parse_video(raw).url
    except LinkError as exc:
        raise ValidationError(VIDEO_ERROR, code="video_link") from exc


def clean_fundraiser(raw: str) -> str:
    if not (raw or "").strip():
        return ""
    try:
        return parse_fundraiser(raw).url
    except LinkError as exc:
        raise ValidationError(
            FUNDRAISER_ERROR, code="fundraiser_link", params={"hosts": hosts_text()}
        ) from exc


def validate_video_url(value: str) -> None:
    """Model field validator, so the admin can only store accepted links too."""
    clean_video(value)


def validate_fundraiser_url(value: str) -> None:
    clean_fundraiser(value)

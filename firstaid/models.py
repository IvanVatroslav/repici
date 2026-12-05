"""First-aid entries: curated text that staff keep in the admin.

Nothing reaches the public before a vet has read it: an entry cannot be
published without the date a vet read it (``clean`` and a check
constraint). Public pages never get these model instances: firstaid/public.py
builds a ``PublicEntry`` from an explicit list of fields, so the editor's
note and unpublished entries stay inside the admin.

Each text exists once per language (``_hr``, ``_en``). Lists ("do", "do
not", ...) are plain text, one item per line.
"""

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

LANGUAGES = ("hr", "en")
# The texts a language has; the first three make it complete (``has_language``).
TEXT_FIELDS = ("name", "summary", "do", "dont", "how_fast", "tell_vet", "search_words")
REQUIRED_TEXT_FIELDS = ("name", "summary", "do")


class Kind(models.TextChoices):
    # Plural: they are also the list page's headings.
    POISON = "poison", _("Poisons")
    EMERGENCY = "emergency", _("Injuries and illness")
    FOUND_INJURED = "found_injured", _("A found injured animal")
    PREVENTION = "prevention", _("Prevention")


class Animal(models.TextChoices):
    CAT = "cat", _("Cats")
    DOG = "dog", _("Dogs")
    BOTH = "both", _("Cats and dogs")


class Urgency(models.TextChoices):
    VET_NOW = "vet_now", _("Go to a vet now")
    VET_TODAY = "vet_today", _("Call a vet today")
    WATCH = "watch", _("Watch, and call a vet if it changes")


def validate_not_in_future(day) -> None:
    if day > timezone.localdate():
        raise ValidationError(_("The date cannot be in the future."), code="future")


def validate_source_lines(text: str) -> None:
    """Every line of the sources is one web address."""
    check = URLValidator(schemes=["https", "http"])
    for line in lines(text):
        try:
            check(line)
        except ValidationError as error:
            raise ValidationError(
                _("Each line must be one web address: %(line)s"),
                code="source",
                params={"line": line},
            ) from error


def lines(text: str) -> list[str]:
    """The non-empty lines of a list field, stripped."""
    return [line.strip() for line in text.splitlines() if line.strip()]


SEARCH_WORDS_HELP = _("Never shown. Only searched: other names, misspellings, how people say it.")


def _text(label, **options):
    return models.TextField(label, blank=True, **options)


class FirstAidEntry(models.Model):
    slug = models.SlugField(
        _("address"),
        max_length=80,
        unique=True,
        help_text=_(
            "The end of the page's address, without Croatian letters: /prva-pomoc/<address>/."
        ),
    )
    kind = models.CharField(_("kind"), max_length=20, choices=Kind.choices)
    animal = models.CharField(_("animal"), max_length=10, choices=Animal.choices)
    urgency = models.CharField(_("how urgent"), max_length=20, choices=Urgency.choices)

    name_hr = models.CharField(_("name (Croatian)"), max_length=120, blank=True)
    summary_hr = _text(_("one line (Croatian)"))
    do_hr = _text(_("do (Croatian), one item per line"))
    dont_hr = _text(_("do not (Croatian), one item per line"))
    how_fast_hr = _text(_("how fast (Croatian), one item per line"))
    tell_vet_hr = _text(_("bring or tell the vet (Croatian), one item per line"))
    search_words_hr = _text(_("words people type for it (Croatian)"), help_text=SEARCH_WORDS_HELP)

    name_en = models.CharField(_("name (English)"), max_length=120, blank=True)
    summary_en = _text(_("one line (English)"))
    do_en = _text(_("do (English), one item per line"))
    dont_en = _text(_("do not (English), one item per line"))
    how_fast_en = _text(_("how fast (English), one item per line"))
    tell_vet_en = _text(_("bring or tell the vet (English), one item per line"))
    search_words_en = _text(_("words people type for it (English)"), help_text=SEARCH_WORDS_HELP)

    sources = models.TextField(
        _("sources"),
        blank=True,
        validators=[validate_source_lines],
        help_text=_('Public, under "Sources". One web address per line.'),
    )
    editor_note = models.TextField(
        _("note for the editor and the vet"),
        blank=True,
        help_text=_(
            "Internal. Never shown on the site: open questions, what was left out and why."
        ),
    )
    vet_read_on = models.DateField(
        _("read by a vet on"),
        null=True,
        blank=True,
        validators=[validate_not_in_future],
        help_text=_("The day a vet read this entry, in every language it has, and agreed with it."),
    )
    is_published = models.BooleanField(
        _("published"),
        default=False,
        help_text=_("Only published entries are shown on the site. Needs the date a vet read it."),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name_hr",)
        verbose_name = _("first-aid entry")
        verbose_name_plural = _("first-aid entries")
        constraints = [
            # The rule of clean() again, so no path round the admin can break it.
            models.CheckConstraint(
                condition=Q(is_published=False) | Q(vet_read_on__isnull=False),
                name="firstaid_published_needs_vet_read",
            ),
        ]

    def __str__(self):
        return self.name_hr or self.name_en or self.slug

    def text(self, field: str, language: str) -> str:
        return getattr(self, f"{field}_{language}")

    def has_language(self, language: str) -> bool:
        """Whether the entry can be shown in ``language``: its name, line and "do" are filled."""
        return all(self.text(field, language).strip() for field in REQUIRED_TEXT_FIELDS)

    def clean(self):
        if not self.is_published:
            return
        if self.vet_read_on is None:
            raise ValidationError(
                {
                    "is_published": _(
                        "An entry can be published only after a vet has read it. "
                        "Fill in the date first."
                    )
                },
                code="vet_not_read",
            )
        # Croatian is the site's own language and the x-default of every page.
        if not self.has_language("hr"):
            raise ValidationError(
                {"is_published": _('Fill in the Croatian name, line and "do" before publishing.')},
                code="no_croatian",
            )

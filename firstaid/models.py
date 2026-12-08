"""First aid and the food guide: curated text that staff keep in the admin.

Two kinds of entry share one way of reaching the public (``CuratedText``):
an entry is published only with the date a vet read it, or the date
someone compared every shown line with its sources, and only with its
sources listed (``clean`` and a check constraint). The page then says
which of the two happened (firstaid/public.py), never more.

Public pages never get these model instances: firstaid/public.py builds a
``PublicEntry`` or a ``PublicGuideEntry`` from an explicit list of fields,
so the editor's note, the claims used for checking, the words people type
and unpublished entries stay inside the admin.

Each text exists once per language (``_hr``, ``_en``). Lists ("do", "do
not", "why", ...) are plain text, one item per line.
"""

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_slug
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

LANGUAGES = ("hr", "en")
# A first-aid entry's texts; the first three make a language complete (``has_language``).
TEXT_FIELDS = ("name", "summary", "do", "dont", "how_fast", "tell_vet", "search_words")
REQUIRED_TEXT_FIELDS = ("name", "summary", "do")
# A guide entry's texts; its name and line make a language complete.
GUIDE_TEXT_FIELDS = ("name", "summary", "why", "instead", "if_eaten", "search_words")
GUIDE_REQUIRED_TEXT_FIELDS = ("name", "summary")
# Column widths, in characters; a choice column has room for its longest value.
SLUG_MAX_LENGTH = 80
NAME_MAX_LENGTH = 120
KIND_MAX_LENGTH = 20
URGENCY_MAX_LENGTH = 20
ANIMAL_MAX_LENGTH = 10
VERDICT_MAX_LENGTH = 10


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


class Verdict(models.TextChoices):
    NEVER = "never", _("Never give it")
    CAREFUL = "careful", _("Only with care")
    FINE = "fine", _("Fine to give")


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


def validate_slug_lines(text: str) -> None:
    """Every line of "see also" is one first-aid address (a slug)."""
    for line in lines(text):
        try:
            validate_slug(line)
        except ValidationError as error:
            raise ValidationError(
                _("Each line must be one first-aid address: %(line)s"),
                code="slug",
                params={"line": line},
            ) from error


def lines(text: str) -> list[str]:
    """The non-empty lines of a list field, stripped."""
    return [line.strip() for line in text.splitlines() if line.strip()]


SEARCH_WORDS_HELP = _("Never shown. Only searched: other names, misspellings, how people say it.")


def _text(label, **options):
    return models.TextField(label, blank=True, **options)


class CuratedText(models.Model):
    """What first-aid and guide entries share: sources, the two ways to be
    published, and the marks the loader and the reviewers leave."""

    # Overridden by each kind of entry: the texts that make a language complete.
    REQUIRED_FIELDS: tuple[str, ...] = ()

    sources = models.TextField(
        _("sources"),
        blank=True,
        validators=[validate_source_lines],
        help_text=_('Public, under "Sources". One web address per line.'),
    )
    claims = models.JSONField(
        _("claims for checking"),
        default=list,
        blank=True,
        help_text=_(
            "Internal. Never shown on the site: for each shown line, the page it rests on."
        ),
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
    sources_checked_on = models.DateField(
        _("compared with its sources on"),
        null=True,
        blank=True,
        validators=[validate_not_in_future],
        help_text=_(
            "The day someone who did not write the entry compared every shown line, "
            "in every language it has, with its sources and found each one there. "
            'The page then says "Put together from the sources below. No vet has read this."'
        ),
    )
    is_published = models.BooleanField(
        _("published"),
        default=False,
        help_text=_(
            "Only published entries are shown on the site. Needs its sources and the date "
            "a vet read it or the date it was compared with its sources."
        ),
    )
    loaded_from_file = models.BooleanField(
        _("as loaded from the file"),
        default=False,
        editable=False,
        help_text=_(
            "Set by the loader, cleared when the entry is saved in the admin. Only an "
            "unpublished entry with this mark is replaced when the file is loaded again "
            "with --replace-drafts."
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        constraints = [
            # The rule of clean() again, so no path round the admin can break it.
            models.CheckConstraint(
                condition=Q(is_published=False)
                | (
                    ~Q(sources="")
                    & (Q(vet_read_on__isnull=False) | Q(sources_checked_on__isnull=False))
                ),
                name="%(app_label)s_%(class)s_published_needs_reading",
            ),
        ]

    def text(self, field: str, language: str) -> str:
        return getattr(self, f"{field}_{language}")

    def has_language(self, language: str) -> bool:
        """Whether the entry can be shown in ``language``: its required texts are filled."""
        return all(self.text(field, language).strip() for field in self.REQUIRED_FIELDS)

    def clean(self):
        if not self.is_published:
            return
        if self.vet_read_on is None and self.sources_checked_on is None:
            message = _(
                "An entry can be published only after a vet has read it or every line "
                "was compared with its sources. Fill in one of the two dates first."
            )
            raise ValidationError({"is_published": ValidationError(message, code="not_read")})
        if not lines(self.sources):
            message = _("A published entry lists its sources.")
            raise ValidationError({"sources": ValidationError(message, code="no_sources")})
        # Croatian is the site's own language and the x-default of every page.
        if not self.has_language("hr"):
            message = _("Fill in the Croatian texts before publishing.")
            raise ValidationError({"is_published": ValidationError(message, code="no_croatian")})


class FirstAidEntry(CuratedText):
    REQUIRED_FIELDS = REQUIRED_TEXT_FIELDS

    slug = models.SlugField(
        _("address"),
        max_length=SLUG_MAX_LENGTH,
        unique=True,
        help_text=_(
            "The end of the page's address, without Croatian letters: /prva-pomoc/<address>/."
        ),
    )
    kind = models.CharField(_("kind"), max_length=KIND_MAX_LENGTH, choices=Kind.choices)
    animal = models.CharField(_("animal"), max_length=ANIMAL_MAX_LENGTH, choices=Animal.choices)
    urgency = models.CharField(
        _("how urgent"),
        max_length=URGENCY_MAX_LENGTH,
        choices=Urgency.choices,
        help_text=_(
            "Not shown on prevention entries: they say what to do before anything has happened."
        ),
    )

    name_hr = models.CharField(_("name (Croatian)"), max_length=NAME_MAX_LENGTH, blank=True)
    summary_hr = _text(_("one line (Croatian)"))
    do_hr = _text(_("do (Croatian), one item per line"))
    dont_hr = _text(_("do not (Croatian), one item per line"))
    how_fast_hr = _text(_("how fast (Croatian), one item per line"))
    tell_vet_hr = _text(_("bring or tell the vet (Croatian), one item per line"))
    search_words_hr = _text(_("words people type for it (Croatian)"), help_text=SEARCH_WORDS_HELP)

    name_en = models.CharField(_("name (English)"), max_length=NAME_MAX_LENGTH, blank=True)
    summary_en = _text(_("one line (English)"))
    do_en = _text(_("do (English), one item per line"))
    dont_en = _text(_("do not (English), one item per line"))
    how_fast_en = _text(_("how fast (English), one item per line"))
    tell_vet_en = _text(_("bring or tell the vet (English), one item per line"))
    search_words_en = _text(_("words people type for it (English)"), help_text=SEARCH_WORDS_HELP)

    class Meta(CuratedText.Meta):
        ordering = ("name_hr",)
        verbose_name = _("first-aid entry")
        verbose_name_plural = _("first-aid entries")

    def __str__(self):
        return self.name_hr or self.name_en or self.slug


class GuideEntry(CuratedText):
    """One food, treat or feeding habit: whether cats or dogs may have it, and why."""

    REQUIRED_FIELDS = GUIDE_REQUIRED_TEXT_FIELDS

    slug = models.SlugField(
        _("address"),
        max_length=SLUG_MAX_LENGTH,
        unique=True,
        help_text=_(
            "The end of the page's address, without Croatian letters: /sto-smije/<address>/."
        ),
    )
    animal = models.CharField(_("animal"), max_length=ANIMAL_MAX_LENGTH, choices=Animal.choices)
    verdict = models.CharField(_("verdict"), max_length=VERDICT_MAX_LENGTH, choices=Verdict.choices)
    see_also = models.TextField(
        _("if it has already eaten it: first-aid entries"),
        blank=True,
        validators=[validate_slug_lines],
        help_text=_(
            "One first-aid address per line. Linked only while that entry is published "
            "in the page's language."
        ),
    )

    name_hr = models.CharField(_("name (Croatian)"), max_length=NAME_MAX_LENGTH, blank=True)
    summary_hr = _text(_("one line (Croatian)"))
    why_hr = _text(_("why (Croatian), one item per line"))
    instead_hr = _text(_("what to give instead (Croatian), one item per line"))
    if_eaten_hr = _text(_("what to watch for (Croatian), one item per line"))
    search_words_hr = _text(_("words people type for it (Croatian)"), help_text=SEARCH_WORDS_HELP)

    name_en = models.CharField(_("name (English)"), max_length=NAME_MAX_LENGTH, blank=True)
    summary_en = _text(_("one line (English)"))
    why_en = _text(_("why (English), one item per line"))
    instead_en = _text(_("what to give instead (English), one item per line"))
    if_eaten_en = _text(_("what to watch for (English), one item per line"))
    search_words_en = _text(_("words people type for it (English)"), help_text=SEARCH_WORDS_HELP)

    class Meta(CuratedText.Meta):
        ordering = ("name_hr",)
        verbose_name = _("food guide entry")
        verbose_name_plural = _("food guide entries")

    def __str__(self):
        return self.name_hr or self.name_en or self.slug

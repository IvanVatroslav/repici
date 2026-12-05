"""The search plan for a lost pet, and what each reminder email contains.

Cats come first: a frightened cat usually hides close to home, so the cat
plan is about searching nearby, slowly and at night, day by day. Dogs can
travel farther, so the dog plan is shorter and starts wider.

Only general advice lives here. No phone numbers, addresses, opening hours or
statistics: nobody has verified them for this site, and a wrong number on a
page like this does real harm. The city shelter is named only as the Dumovec
shelter. Phone numbers live on the page of vets and shelters (places/), which
staff check by phone; the shelter and vet steps link to it.

The plan is shown to the owner of a LOST cat or dog report (report page right
after posting, and the manage page). The reminder emails (reports.tasks
.send_nudge) repeat the part of the plan that fits the day.
"""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

from .models import Status


@dataclass(frozen=True)
class Step:
    text: str
    # What the page links to after the text. "poster": the report's printable
    # poster. "places": the page of vets and shelters, only while
    # PLACES_VISIBLE is on. Reminder emails carry only the poster link.
    link: str = ""


@dataclass(frozen=True)
class Group:
    key: str
    title: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Plan:
    species: str
    groups: tuple[Group, ...]

    def group(self, key: str) -> Group | None:
        return next((g for g in self.groups if g.key == key), None)


SHELTER = Step(
    _(
        "Call the Dumovec shelter (the city shelter for Zagreb), describe your pet "
        "and ask whether an animal like it has been brought in. Look through the "
        "found animals it publishes too."
    ),
    link="places",
)
SHELTER_AGAIN = Step(
    _(
        "Call the Dumovec shelter again every few days and look through its found "
        "animals. A description on the phone is easy to miss."
    ),
    link="places",
)
POSTERS = Step(
    _("Print posters and put them up nearby: at entrances, shops, vets and bus stops."),
    link="poster",
)
POSTERS_AGAIN = Step(
    _("Replace posters that have been torn down or got wet, and put up new ones a bit farther."),
    link="poster",
)
CHIP = Step(
    _(
        "If someone thinks they have found your pet, ask them to take it to a vet to "
        "scan its microchip."
    )
)

CAT_PLAN = Plan(
    species="cat",
    groups=(
        Group(
            "today",
            _("Today"),
            (
                Step(
                    _(
                        "Search slowly, 3 to 5 houses in every direction from where your "
                        "cat was last seen. A frightened cat usually hides close by and "
                        "stays quiet."
                    )
                ),
                Step(
                    _(
                        "Look into basements, garages and sheds, and under cars and "
                        "bushes. Call softly, then wait and listen."
                    )
                ),
                Step(
                    _(
                        "Ask neighbours to check their own basements, garages and sheds: "
                        "a cat can get shut in without anyone noticing."
                    )
                ),
                Step(
                    _(
                        "Search again tonight with a torch, when the street is quiet. "
                        "A cat's eyes shine back in the light."
                    )
                ),
                Step(
                    _(
                        "Put something that smells familiar outside your door, for "
                        "example a blanket your cat sleeps on or a shirt you have worn."
                    )
                ),
            ),
        ),
        Group(
            "days_2_3",
            _("Days 2 and 3"),
            (
                SHELTER,
                POSTERS,
                Step(
                    _(
                        "Keep searching at night and early in the morning, a little "
                        "farther each time."
                    )
                ),
                CHIP,
            ),
        ),
        Group(
            "days_4_7",
            _("Days 4 to 7"),
            (
                Step(
                    _(
                        "Set a humane trap where your cat was last seen and check it "
                        "often. Ask a vet or an animal welfare group where to borrow one."
                    )
                ),
                SHELTER_AGAIN,
                Step(_("Ask neighbours again: someone who was away may have seen something.")),
                POSTERS_AGAIN,
            ),
        ),
        Group(
            "later",
            _("After the first week"),
            (
                Step(
                    _(
                        "Do not give up. Keep the report active, answer messages and "
                        "keep searching at night now and then."
                    )
                ),
                SHELTER_AGAIN,
                POSTERS_AGAIN,
            ),
        ),
    ),
)

DOG_PLAN = Plan(
    species="dog",
    groups=(
        Group(
            "today",
            _("Today"),
            (
                Step(
                    _(
                        "Dogs can travel far. Search a wider area quickly, on foot, by "
                        "bike or by car, and ask people walking their dogs."
                    )
                ),
                Step(
                    _(
                        "Do not chase your dog if you see it. Crouch down, call it calmly "
                        "or sit still and let it come to you."
                    )
                ),
                SHELTER,
                Step(_("Tell vets nearby at once that your dog is missing."), link="places"),
                POSTERS,
                CHIP,
            ),
        ),
        Group(
            "later",
            _("The next days"),
            (
                SHELTER_AGAIN,
                POSTERS_AGAIN,
                Step(
                    _(
                        "Go back to where your dog was last seen, at the same time of "
                        "day, and leave something that smells of home there."
                    )
                ),
            ),
        ),
    ),
)

PLANS = {"cat": CAT_PLAN, "dog": DOG_PLAN}


def plan_for(report_type: str, species: str) -> Plan | None:
    """The plan for a report, or None (only lost cats and dogs get one)."""
    if report_type != "lost":
        return None
    return PLANS.get(species)


def shown_plan(status: str, report_type: str, species: str) -> Plan | None:
    """The plan its owner sees: only while the report is active."""
    if status != Status.ACTIVE:
        return None
    return plan_for(report_type, species)


# The day each part of the plan starts, counted from the day of posting (0).
STAGE_STARTS = {
    "cat": ((0, "today"), (1, "days_2_3"), (3, "days_4_7"), (7, "later")),
    "dog": ((0, "today"), (1, "later")),
}


def current_stage(plan: Plan, days_since_posting: int) -> Group:
    """The part of the plan an owner should be doing now; the manage page
    shows it and folds the rest."""
    key = next(
        k for start, k in reversed(STAGE_STARTS[plan.species]) if days_since_posting >= start
    )
    return plan.group(key)


# Reminder number (1-based) -> which part of the plan the email repeats.
NUDGE_GROUPS = {
    "cat": {1: "days_2_3", 2: "days_4_7", 3: "later", 4: "later"},
    "dog": {1: "later", 2: "later", 3: "later", 4: "later"},
}


def nudge_steps(species: str, number: int) -> tuple[Step, ...]:
    """The plan steps reminder ``number`` repeats; none for other animals.

    A reminder beyond the last one listed repeats the last, because
    NUDGE_DELAYS_SECONDS may hold more than four delays.
    """
    plan = PLANS.get(species)
    if plan is None:
        return ()
    keys = NUDGE_GROUPS[species]
    group = plan.group(keys.get(number, keys[max(keys)]))
    return group.steps if group else ()

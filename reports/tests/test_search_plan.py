"""reports/search_plan.py: who gets a search plan and which part each reminder repeats."""

from django.test import SimpleTestCase

from reports.search_plan import (
    CAT_PLAN,
    DOG_PLAN,
    current_stage,
    nudge_steps,
    plan_for,
    shown_plan,
)

FIRST_REMINDER = 1
SECOND_REMINDER = 2
THIRD_REMINDER = 3
FOURTH_REMINDER = 4
FIFTH_REMINDER = 5
REMINDERS = (FIRST_REMINDER, SECOND_REMINDER, THIRD_REMINDER, FOURTH_REMINDER)
# Days since posting and the part of the cat plan shown on them.
CAT_STAGES_BY_DAY = {
    0: "today",
    1: "days_2_3",
    2: "days_2_3",
    3: "days_4_7",
    6: "days_4_7",
    7: "later",
    60: "later",
}


class PlanForTests(SimpleTestCase):
    def test_only_lost_reports_get_a_plan(self):
        """The plan tells an owner how to search; a finder or spotter has nothing to search for."""
        self.assertIs(plan_for("lost", "cat"), CAT_PLAN)
        self.assertIs(plan_for("lost", "dog"), DOG_PLAN)
        self.assertIsNone(plan_for("found", "cat"))
        self.assertIsNone(plan_for("spotted", "dog"))

    def test_other_animals_get_no_plan(self):
        """Nobody wrote search advice for a rabbit or a parrot; no advice beats wrong advice."""
        self.assertIsNone(plan_for("lost", "other"))

    def test_the_plan_is_shown_only_while_the_report_is_active(self):
        """ "Search the yard tonight" under an animal that is already home would be absurd."""
        self.assertIs(shown_plan("active", "lost", "cat"), CAT_PLAN)
        self.assertIsNone(shown_plan("resolved", "lost", "cat"))
        self.assertIsNone(shown_plan("expired", "lost", "cat"))


class NudgeStepsTests(SimpleTestCase):
    def test_cat_reminders_follow_the_days_of_the_plan(self):
        """The day-1 email repeats days 2 to 3, the day-3 email days 4 to 7, then "later"."""
        self.assertEqual(nudge_steps("cat", FIRST_REMINDER), CAT_PLAN.group("days_2_3").steps)
        self.assertEqual(nudge_steps("cat", SECOND_REMINDER), CAT_PLAN.group("days_4_7").steps)
        self.assertEqual(nudge_steps("cat", THIRD_REMINDER), CAT_PLAN.group("later").steps)
        self.assertEqual(nudge_steps("cat", FOURTH_REMINDER), CAT_PLAN.group("later").steps)

    def test_dog_reminders_repeat_the_later_part(self):
        """The dog plan has no day-by-day part, so every reminder repeats what to keep doing."""
        for number in REMINDERS:
            with self.subTest(number=number):
                self.assertEqual(nudge_steps("dog", number), DOG_PLAN.group("later").steps)

    def test_a_reminder_beyond_the_fourth_repeats_the_last_one(self):
        """NUDGE_DELAYS_SECONDS may list more than four reminders; the fifth must not fail."""
        self.assertEqual(nudge_steps("cat", FIFTH_REMINDER), CAT_PLAN.group("later").steps)

    def test_other_animals_get_a_reminder_without_steps(self):
        """The reminder still asks "still looking?"; it just carries no advice."""
        self.assertEqual(nudge_steps("other", 1), ())

    def test_every_part_a_reminder_names_exists_in_its_plan(self):
        """A renamed group would silently send reminders with no advice at all."""
        for species in ("cat", "dog"):
            for number in REMINDERS:
                with self.subTest(species=species, number=number):
                    self.assertGreater(len(nudge_steps(species, number)), 0)


class CurrentStageTests(SimpleTestCase):
    def test_the_stage_follows_the_days_since_posting(self):
        """The manage page shows what to do today, not the advice for a week later."""
        for days, key in CAT_STAGES_BY_DAY.items():
            with self.subTest(days=days):
                self.assertEqual(current_stage(CAT_PLAN, days).key, key)
        self.assertEqual(current_stage(DOG_PLAN, 0).key, "today")
        self.assertEqual(current_stage(DOG_PLAN, 1).key, "later")

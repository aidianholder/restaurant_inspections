"""The backfill command that re-reads report PDFs already on disk."""

import datetime as dt
import io
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from inspections.latest_inspection import refresh
from inspections.models import Inspection, PriorityLevel
from inspections.tests.test_output import cite, make_facility


def report(level):
    return {
        "inspection_id": "1",
        "violations": [
            {"item_number": "55", "code": "6-501.10", "priority_level": level,
             "comment": "Holes in ceiling.", "correct_by": None},
        ],
    }


class UncategorisedReparseTests(TestCase):
    def setUp(self):
        self.unsorted = self.inspection("UNSORTED DINER", "")
        self.sorted = self.inspection("SORTED DINER", PriorityLevel.PRIORITY)
        refresh()

    def inspection(self, name, level):
        inspection = Inspection.objects.create(
            facility=make_facility(name), date=dt.date(2026, 8, 3), inspection_type="Routine",
            report_pdf="reports/x.pdf", report_parsed_at=dt.datetime(2026, 8, 4, tzinfo=dt.UTC),
        )
        cite(inspection, level, "Holes in ceiling.")
        return inspection

    def test_only_unsorted_reports_are_reread_and_the_counts_follow(self):
        with patch("inspections.ingest.parse_report", return_value=report("C")) as parse:
            call_command("parse_reports", uncategorised=True, stdout=io.StringIO())

        self.assertEqual(parse.call_count, 1)
        self.assertEqual(self.unsorted.violations.get().priority_level, "C")
        self.assertEqual(self.sorted.violations.get().priority_level, "P")
        # The dashboard reads this column, not the violations themselves.
        self.unsorted.facility.refresh_from_db()
        self.assertEqual(self.unsorted.facility.latest_core, 1)

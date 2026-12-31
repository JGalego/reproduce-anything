from unittest import TestCase

from holidays.countries.azerbaijan import Azerbaijan


class TestAzerbaijanBayramiSpelling(TestCase):
    def test_eid_names_spelling(self):
        az_holidays = Azerbaijan(years=2023)
        self.assertEqual(
            {dt: az_holidays.get(dt) for dt in ("2023-04-21", "2023-06-28")},
            {"2023-04-21": "Ramazan bayramı", "2023-06-28": "Qurban bayramı"},
        )

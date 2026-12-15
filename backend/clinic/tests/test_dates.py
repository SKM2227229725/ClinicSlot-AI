from datetime import date, time

from django.test import SimpleTestCase

from clinic.dates import resolve

TODAY = date(2026, 12, 15)  # a Tuesday


class DateResolverTests(SimpleTestCase):
    def test_kal_nahi_saturday_subah(self):
        r = resolve("kal nahi, Saturday subah", TODAY)
        self.assertEqual(r.date, date(2026, 12, 19))
        self.assertEqual(r.part_of_day, "morning")

    def test_kal_means_tomorrow(self):
        self.assertEqual(resolve("kal", TODAY).date, date(2026, 12, 16))

    def test_parso_shaam(self):
        r = resolve("parso shaam", TODAY)
        self.assertEqual(r.date, date(2026, 12, 17))
        self.assertEqual(r.part_of_day, "evening")

    def test_hindi_weekday(self):
        self.assertEqual(resolve("shanivar ko", TODAY).date, date(2026, 12, 19))

    def test_same_weekday_is_next_week(self):
        self.assertEqual(resolve("next tuesday", TODAY).date, date(2026, 12, 22))

    def test_numeric_and_month_names(self):
        self.assertEqual(resolve("20/12", TODAY).date, date(2026, 12, 20))
        self.assertEqual(resolve("22 december", TODAY).date, date(2026, 12, 22))
        self.assertEqual(resolve("jan 5", TODAY).date, date(2027, 1, 5))

    def test_exact_times(self):
        self.assertEqual(resolve("kal 5 pm", TODAY).exact_time, time(17, 0))
        self.assertEqual(resolve("kal 10:40", TODAY).exact_time, time(10, 40))
        self.assertEqual(resolve("kal 11 baje subah", TODAY).exact_time, time(11, 0))
        self.assertEqual(resolve("saturday 6 baje shaam", TODAY).exact_time, time(18, 0))

    def test_only_negated_date_gives_no_date(self):
        r = resolve("kal nahi", TODAY)
        self.assertIsNone(r.date)

    def test_empty(self):
        self.assertFalse(resolve("", TODAY).has_date)

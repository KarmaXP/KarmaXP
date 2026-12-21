import unittest
from datetime import date, timedelta
from unittest.mock import patch

import build_card
from build_card import CONTRIBUTIONS_URL, THEMES, Activity, UnreadableContributionsError, download_contributions, draw_card

LAST_YEAR_PAGE_START = date(2025, 12, 21)
FIRST_DAY = date(2025, 12, 14)
LAST_DAY = date(2026, 12, 20)


def days_between(first_day: date, last_day: date) -> list[date]:
    return [first_day + timedelta(days=offset) for offset in range((last_day - first_day).days + 1)]


def tooltip_text(count: int) -> str:
    if count == 0:
        return "No contributions"
    return "1 contribution" if count == 1 else f"{count:,} contributions"


def day_cells(contributions: dict[date, int]) -> str:
    return "".join(
        f'<td tabindex="0" data-ix="{index}" data-date="{day}" id="contribution-day-component-{index}" data-level="0" class="ContributionCalendar-day"></td>'
        f'<tool-tip id="tooltip-{index}" for="contribution-day-component-{index}" popover="manual" class="sr-only">'
        f"{tooltip_text(count)} on {day:%B} {day.day}th.</tool-tip>"
        for index, (day, count) in enumerate(contributions.items())
    )


def heading(total: int, period: str) -> str:
    return f'<h2 id="js-contribution-activity-description" class="f4 text-normal mb-2">\n  {total:,}\n  contributions\n    in {period}\n</h2>'


def last_year_page(contributions: dict[date, int], *, first_day: date = FIRST_DAY, total: int | None = None) -> str:
    shown: dict[date, int] = {day: count for day, count in contributions.items() if day >= LAST_YEAR_PAGE_START}
    window_total: int = sum(count for day, count in contributions.items() if first_day <= day <= LAST_DAY) if total is None else total
    return (
        f'<div class="js-yearly-contributions">{heading(window_total, "the last year")}'
        f'<div data-graph-url="/users/KarmaXP/contributions"\n  data-from="{first_day} 00:00:00 UTC"\n  data-to="{LAST_DAY} 23:59:59 UTC"\n  data-org="">'
        f"<table>{day_cells(shown)}</table></div></div>"
    )


def calendar_year_page(contributions: dict[date, int], year: int, *, total: int | None = None) -> str:
    days: dict[date, int] = {day: count for day, count in contributions.items() if day.year == year}
    year_total: int = sum(days.values()) if total is None else total
    return f'<div class="js-yearly-contributions">{heading(year_total, f"{year}")}<table>{day_cells(days)}</table></div>'


def github_contributions() -> dict[date, int]:
    contributions: dict[date, int] = dict.fromkeys(days_between(date(2025, 1, 1), date(2026, 12, 31)), 0)
    contributions |= {date(2025, 12, 13): 5, date(2025, 12, 16): 3, date(2025, 12, 18): 1, date(2026, 5, 2): 1234, LAST_DAY: 2}
    return contributions


def pages_of(contributions: dict[date, int], *, first_day: date = FIRST_DAY, total: int | None = None) -> dict[str, str]:
    return {
        CONTRIBUTIONS_URL: last_year_page(contributions, first_day=first_day, total=total),
        f"{CONTRIBUTIONS_URL}?to=2025-12-31": calendar_year_page(contributions, 2025),
        f"{CONTRIBUTIONS_URL}?to=2026-12-31": calendar_year_page(contributions, 2026),
    }


def download_from(pages: dict[str, str]) -> dict[date, int]:
    with patch.object(build_card, "download_page", side_effect=pages.__getitem__):
        return download_contributions()


class DownloadContributionsTest(unittest.TestCase):
    def test_reads_every_day_github_counts_in_the_last_year_even_those_off_its_graph(self) -> None:
        contributions: dict[date, int] = github_contributions()

        read: dict[date, int] = download_from(pages_of(contributions))

        self.assertEqual(days_between(FIRST_DAY, LAST_DAY), list(read))
        self.assertEqual({date(2025, 12, 16): 3, date(2025, 12, 18): 1, date(2026, 5, 2): 1234, LAST_DAY: 2}, {day: count for day, count in read.items() if count})

    def test_fails_when_the_last_year_total_disagrees_with_its_days(self) -> None:
        pages: dict[str, str] = pages_of(github_contributions(), total=1239)

        with self.assertRaisesRegex(UnreadableContributionsError, "from 2025-12-14 to 2026-12-20 add up to 1240, the page says 1239"):
            download_from(pages)

    def test_fails_when_the_last_year_does_not_start_on_a_sunday(self) -> None:
        pages: dict[str, str] = pages_of(github_contributions(), first_day=date(2025, 12, 15))

        with self.assertRaisesRegex(UnreadableContributionsError, "starts on Monday 2025-12-15, the city needs a Sunday"):
            download_from(pages)

    def test_fails_when_the_page_has_no_dates_for_the_last_year(self) -> None:
        pages: dict[str, str] = pages_of(github_contributions())
        pages[CONTRIBUTIONS_URL] = pages[CONTRIBUTIONS_URL].replace("data-from", "data-since")

        with self.assertRaisesRegex(UnreadableContributionsError, "no dates for the last year"):
            download_from(pages)

    def test_fails_when_the_page_has_no_total_for_the_last_year(self) -> None:
        pages: dict[str, str] = pages_of(github_contributions())
        pages[CONTRIBUTIONS_URL] = pages[CONTRIBUTIONS_URL].replace("in the last year", "this year")

        with self.assertRaisesRegex(UnreadableContributionsError, "no total for the last year"):
            download_from(pages)

    def test_fails_when_a_calendar_year_misses_a_day(self) -> None:
        contributions: dict[date, int] = github_contributions()
        pages: dict[str, str] = pages_of(contributions)
        without_a_day: dict[date, int] = {day: count for day, count in contributions.items() if day != date(2025, 3, 1)}
        pages[f"{CONTRIBUTIONS_URL}?to=2025-12-31"] = calendar_year_page(without_a_day, 2025)

        with self.assertRaisesRegex(UnreadableContributionsError, "364 of the 365 days of 2025 read"):
            download_from(pages)

    def test_fails_when_a_calendar_year_total_disagrees_with_its_days(self) -> None:
        contributions: dict[date, int] = github_contributions()
        pages: dict[str, str] = pages_of(contributions)
        pages[f"{CONTRIBUTIONS_URL}?to=2026-12-31"] = calendar_year_page(contributions, 2026, total=1)

        with self.assertRaisesRegex(UnreadableContributionsError, "the days of 2026 add up to 1236, the page says 1"):
            download_from(pages)

    def test_reads_the_366_days_of_a_leap_year(self) -> None:
        contributions: dict[date, int] = dict.fromkeys(days_between(date(2024, 1, 1), date(2024, 12, 31)), 1)

        read: dict[date, int] = build_card.read_calendar_year(calendar_year_page(contributions, 2024), 2024)

        self.assertEqual(contributions, read)


class DrawCardTest(unittest.TestCase):
    def test_draws_a_54_week_city_whose_best_day_is_its_last(self) -> None:
        contributions: dict[date, int] = dict.fromkeys(days_between(FIRST_DAY, LAST_DAY), 1) | {LAST_DAY: 9}
        activity: Activity = Activity(contributions)

        card: str = draw_card(build_card.LAYOUTS[0], activity, THEMES[0])

        self.assertEqual(54, activity.weeks)
        self.assertEqual(54, card.count('class="week"'))


if __name__ == "__main__":
    unittest.main()

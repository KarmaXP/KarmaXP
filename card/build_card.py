import calendar
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape
from itertools import groupby, pairwise
from pathlib import Path
from urllib.request import Request, urlopen

CONTRIBUTIONS_URL = "https://github.com/users/KarmaXP/contributions"
CARD_FOLDER = Path(__file__).parent
ASSETS_FOLDER = CARD_FOLDER.parent / "assets"
OWL = json.loads((CARD_FOLDER / "owl.json").read_text())
LOGOS: dict[str, str] = json.loads((CARD_FOLDER / "logos.json").read_text())

NO_CONTRIBUTIONS = "No"
EMPTY_CELL = "."

NAME = "Carlos Palomero"
ROLE = "AI Software Engineer"
FOCUS = "LLM systems, machine learning and the backend under them"
STACK = {
    "AI": ["LangGraph", "TensorFlow", "scikit-learn"],
    "Backend": ["FastAPI", "Django", "Postgres", "Kafka"],
    "Languages": ["Python", "Go", "Java"],
}

FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
TEXT_SIZE = 13
LETTER_WIDTH = TEXT_SIZE * 0.602
OWL_GRID = 50
TICK_SECONDS = 0.08
TICKS_PER_IDLE_FRAME = 2
ARRIVAL_TICK = 4
LANDING_TICK = 11
STARTLE_TICK = 12
TICKS_TO_STRAIGHTEN_GLASSES = 3
TICKS_PER_BOW = 2
TICKS_PER_AIM = 3
GLIDE_TICKS = 10
VERDICT_TICKS = 22
GLOW_TICKS = 12
LIGHT_TICKS = 4
WEEK_STEP_X = 12.9
WEEK_STEP_Y = 3.75
TALLEST_GROWTH = 60
HEIGHT_EXPONENT = 0.4
LIGHT_OPACITY = 0.5
HIGHLIGHT_COLOUR = "#ffb02e"
DISTANCE_BETWEEN_HIGHLIGHTS = 170
WEEKS_SHAKEN = 8
TICKS_PER_SHAKEN_WEEK = 0.5
PLUME_CELLS = {
    "wing": ((0, 4), (1, 3), (2, 2), (3, 1)),
    "feather": ((1, 2), (2, 1), (3, 0), (4, 0), (2, 3), (3, 2), (4, 1)),
}
EXCLAMATION_MARK = "M42 2h3v6h-3zM42 9h3v2h-3z"
OWL_PALETTE = {
    "feather": "#c98850",
    "wing": "#98623a",
    "down": "#f8e3c0",
    "iris": "#ffb02e",
    "pupil": "#1b1410",
    "glint": "#ffffff",
    "beak": "#ff9a2e",
    "branch": "#8a6240",
    "leaf": "#39d353",
    "glasses": "#43464d",
    "rivet": "#e6edf3",
    "lens": "#5dffa8",
}
FLAT_MATERIALS = {"pupil", "glint", "rivet"}
GLOWING_MATERIALS = {"lens"}
SHADOW = "#0c0f16"


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    ink: str
    muted: str
    rule: str
    leader: str
    accent: str
    levels: tuple[str, str, str, str, str]
    weekday_bar: str
    scan: str


THEMES = (
    Theme(
        name="dark",
        ink="#e6edf3",
        muted="#8b949e",
        rule="#30363d",
        leader="#3d444d",
        accent="#56d364",
        levels=("#1c2229", "#0e4429", "#006d32", "#26a641", "#39d353"),
        weekday_bar="#006d32",
        scan="#4dffa6",
    ),
    Theme(
        name="light",
        ink="#1f2328",
        muted="#59636e",
        rule="#d1d9e0",
        leader="#c4ccd4",
        accent="#1a7f37",
        levels=("#eaeef2", "#aceebb", "#4ac26b", "#2da44e", "#116329"),
        weekday_bar="#2da44e",
        scan="#00c968",
    ),
)


@dataclass(frozen=True, slots=True)
class Degree:
    title: str
    grade: float
    highlights: tuple[tuple[str, str], tuple[str, str]]


DEGREES = (
    Degree("MSc Artificial Intelligence", 9.2, (("5", " Distinctions"), ("GenAI, NLP, Vision", " and more"))),
    Degree("BEng Software Engineering", 8.0, (("10/10", " Thesis"), ("Top 7%", " of the class"))),
)


@dataclass(frozen=True, slots=True)
class Layout:
    suffix: str
    width: int
    owl_x: float
    owl_y: float
    owl_cell: float
    facts_x: int
    facts_y: int
    facts_width: int
    degree_offset: int
    degree_width: int
    city_scale: float
    city_drop: int
    bars_drop: int


LAYOUTS = (
    Layout(
        suffix="",
        width=846,
        owl_x=-14,
        owl_y=52,
        owl_cell=6.7,
        facts_x=346,
        facts_y=34,
        facts_width=486,
        degree_offset=267,
        degree_width=219,
        city_scale=1,
        city_drop=0,
        bars_drop=0,
    ),
    Layout(
        suffix="-mobile",
        width=456,
        owl_x=73,
        owl_y=-12,
        owl_cell=6.2,
        facts_x=8,
        facts_y=310,
        facts_width=440,
        degree_offset=228,
        degree_width=206,
        city_scale=0.565,
        city_drop=66,
        bars_drop=34,
    ),
)


@dataclass(frozen=True, slots=True)
class Drawing:
    markup: str
    bottom: float


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class OwlCells:
    still: list[str]
    moving: list[list[str]]


@dataclass(frozen=True, slots=True)
class Building:
    week: int
    weekday: int
    count: int
    busiest_count: int

    @property
    def height(self) -> float:
        return 2 if self.count == 0 else 7 + TALLEST_GROWTH * (self.count / self.busiest_count) ** HEIGHT_EXPONENT

    @property
    def roof(self) -> Point:
        return Point(
            91 + (self.week - self.weekday) * WEEK_STEP_X,
            66 + (self.week + self.weekday) * WEEK_STEP_Y + self.weekday * 2.6 - self.height,
        )


@dataclass(frozen=True, slots=True)
class Month:
    name: str
    start_week: int
    end_week: int


@dataclass(frozen=True, slots=True)
class Highlight:
    label: str
    buildings: list[Building]

    @property
    def summit(self) -> Building:
        return min(self.buildings, key=lambda building: building.roof.y)


def ease(progress: float) -> float:
    return progress * progress * (3 - 2 * progress)


def glide(start: int, end: int) -> list[int]:
    return [round(start + (end - start) * ease(tick / GLIDE_TICKS)) for tick in range(GLIDE_TICKS)]


def hold(drawings: Sequence[int], ticks: int) -> list[int]:
    return [drawing for drawing in drawings for _ in range(ticks)]


@dataclass(frozen=True, slots=True)
class Scan:
    best_week: int
    weeks: int

    @property
    def start(self) -> int:
        return STARTLE_TICK + len(OWL["startle"]) + TICKS_PER_BOW * len(OWL["bow"]) + GLIDE_TICKS

    @property
    def end(self) -> int:
        return self.start + TICKS_PER_AIM * len(OWL["aims"])

    @property
    def verdict_end(self) -> int:
        return self.end + GLIDE_TICKS + VERDICT_TICKS

    @property
    def glow_end(self) -> int:
        return self.verdict_end + GLIDE_TICKS

    @property
    def timeline(self) -> list[int]:
        idle: list[int] = OWL["idle"]
        startle: list[int] = OWL["startle"]
        bow: list[int] = OWL["bow"]
        aims: list[int] = OWL["aims"]
        last: int = len(aims) - 1
        centre: int = last // 2
        best: int = self.best_week * len(aims) // self.weeks
        look_around: list[int] = [
            *glide(centre, 0),
            *hold(range(len(aims)), TICKS_PER_AIM),
            *glide(last, best),
            *hold([best], VERDICT_TICKS),
            *glide(best, centre),
        ]
        return [
            *hold(idle[:1], STARTLE_TICK),
            *startle,
            *hold(bow, TICKS_PER_BOW),
            *(aims[aim] for aim in look_around),
            *hold(bow[::-1], TICKS_PER_BOW),
            *hold(idle, TICKS_PER_IDLE_FRAME),
        ]

    @property
    def seconds(self) -> float:
        return len(self.timeline) * TICK_SECONDS

    def ticks_to_reach(self, week: int) -> float:
        return (self.end - self.start) * week / self.weeks

    def keyframes(self, name: str, style_by_tick: dict[float, str]) -> str:
        body: str = "".join(f"{100 * tick / len(self.timeline):.2f}%{{{style}}}" for tick, style in style_by_tick.items())
        return f"@keyframes {name}{{{body}}}"


class UnreadableContributionsError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class LastYear:
    first_day: date
    last_day: date
    total: int

    def __post_init__(self) -> None:
        if self.first_day.weekday() != calendar.SUNDAY:
            raise UnreadableContributionsError(f"the last year starts on {self.first_day:%A} {self.first_day}, the city needs a Sunday")

    @property
    def years(self) -> range:
        return range(self.first_day.year, self.last_day.year + 1)

    def select(self, contributions: dict[date, int]) -> dict[date, int]:
        selected: dict[date, int] = {day: count for day, count in sorted(contributions.items()) if self.first_day <= day <= self.last_day}
        if sum(selected.values()) != self.total:
            raise UnreadableContributionsError(
                f"the days from {self.first_day} to {self.last_day} add up to {sum(selected.values())}, the page says {self.total}"
            )
        return selected


def download_page(url: str) -> str:
    request: Request = Request(url, headers={"User-Agent": "profile-card", "Accept-Language": "en"})
    with urlopen(request, timeout=30) as response:
        page: bytes = response.read()
    return page.decode()


def read_total(page: str, period: str) -> int:
    heading: re.Match[str] | None = re.search(rf"([\d,]+)\s+contributions?\s+in {period}", page)
    if heading is None:
        raise UnreadableContributionsError(f"the page has no total for {period}")
    return int(heading[1].replace(",", ""))


def read_days(page: str) -> dict[date, int]:
    day_by_cell: dict[str, date] = {cell: date.fromisoformat(day) for day, cell in re.findall(r'data-date="([\d-]+)" id="([^"]+)"', page)}
    tooltips: list[tuple[str, str]] = re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>(No|[\d,]+) contributions? on', page)
    return {day_by_cell[cell]: 0 if count == NO_CONTRIBUTIONS else int(count.replace(",", "")) for cell, count in tooltips}


def read_last_year(page: str) -> LastYear:
    bounds: re.Match[str] | None = re.search(r'data-from="([\d-]+) [^"]*"\s+data-to="([\d-]+) ', page)
    if bounds is None:
        raise UnreadableContributionsError("the page has no dates for the last year")
    first_day, last_day = (date.fromisoformat(day) for day in bounds.groups())
    return LastYear(first_day=first_day, last_day=last_day, total=read_total(page, "the last year"))


def read_calendar_year(page: str, year: int) -> dict[date, int]:
    contributions: dict[date, int] = read_days(page)
    days_in_year: int = 366 if calendar.isleap(year) else 365
    calendar_days: set[date] = {date(year, 1, 1) + timedelta(days=offset) for offset in range(days_in_year)}
    if set(contributions) != calendar_days:
        raise UnreadableContributionsError(f"{len(calendar_days & set(contributions))} of the {days_in_year} days of {year} read")
    total: int = read_total(page, f"{year}")
    if sum(contributions.values()) != total:
        raise UnreadableContributionsError(f"the days of {year} add up to {sum(contributions.values())}, the page says {total}")
    return contributions


def download_contributions() -> dict[date, int]:
    last_year: LastYear = read_last_year(download_page(CONTRIBUTIONS_URL))
    contributions: dict[date, int] = {}
    for year in last_year.years:
        contributions |= read_calendar_year(download_page(f"{CONTRIBUTIONS_URL}?to={year}-12-31"), year)
    return last_year.select(contributions)


@dataclass(frozen=True, slots=True)
class Activity:
    contributions: dict[date, int]

    @property
    def total(self) -> int:
        return sum(self.contributions.values())

    @property
    def last_day(self) -> date:
        return max(self.contributions)

    @property
    def weeks(self) -> int:
        return math.ceil(len(self.contributions) / 7)

    @property
    def active_days(self) -> int:
        return sum(count > 0 for count in self.contributions.values())

    @property
    def best_day(self) -> date:
        return max(self.contributions, key=lambda day: self.contributions[day])

    @property
    def longest_streak(self) -> int:
        return max((len(list(days)) for active, days in groupby(self.contributions.values(), bool) if active), default=0)

    @property
    def current_streak(self) -> int:
        counts: list[int] = list(self.contributions.values())
        if counts[-1] == 0:
            counts.pop()
        return next((length for length, count in enumerate(reversed(counts)) if count == 0), len(counts))

    @property
    def buildings(self) -> list[Building]:
        counts: list[int] = list(self.contributions.values())
        return [Building(*divmod(position, 7), count, max(counts)) for position, count in enumerate(counts)]

    @property
    def best_building(self) -> Building:
        return max(self.buildings, key=lambda building: building.count)

    @property
    def months(self) -> list[Month]:
        days: list[date] = list(self.contributions)
        first_days: list[int] = [position for position, day in enumerate(days) if position == 0 or day.day == 1]
        boundaries: list[int] = [*(position // 7 for position in first_days), math.ceil(len(days) / 7)]
        return [Month(f"{days[position]:%b}", start, end) for position, (start, end) in zip(first_days, pairwise(boundaries), strict=True)]

    @property
    def highlights(self) -> list[Highlight]:
        streaks: list[list[Building]] = [list(days) for active, days in groupby(self.buildings, lambda building: building.count > 0) if active]
        candidates: tuple[Highlight, ...] = (
            Highlight("Best day", [self.best_building]),
            Highlight("Best streak", max(streaks, key=len)),
        )
        chosen: list[Highlight] = []
        for candidate in candidates:
            is_apart: bool = all(abs(candidate.summit.roof.x - other.summit.roof.x) >= DISTANCE_BETWEEN_HIGHLIGHTS for other in chosen)
            if is_apart:
                chosen.append(candidate)
        return chosen

    @property
    def weekday_totals(self) -> list[int]:
        counts: list[int] = list(self.contributions.values())
        return [sum(counts[weekday::7]) for weekday in range(7)]


def mix(colour: str, other: str, amount: float) -> str:
    channels: list[tuple[int, int]] = [(int(colour[i : i + 2], 16), int(other[i : i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(start + (end - start) * amount):02x}" for start, end in channels)


def text(x: float, y: float, content: str, colour: str, *, size: int = TEXT_SIZE, bold: bool = False, anchor: str = "start") -> str:
    weight: str = ' font-weight="700"' if bold else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" fill="{colour}" font-size="{size}" text-anchor="{anchor}"{weight}>{escape(content)}</text>'


def highlighted_text(x: float, y: float, strong: str, rest: str, theme: Theme) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{TEXT_SIZE}"><tspan fill="{theme.ink}" font-weight="700">{escape(strong)}</tspan>'
        f'<tspan fill="{theme.muted}">{escape(rest)}</tspan></text>'
    )


def section_title(x: float, y: float, width: float, title: str, theme: Theme) -> str:
    line_start: float = x + (len(title) + 1) * LETTER_WIDTH
    return text(x, y, title, theme.ink, bold=True) + f'<path d="M{line_start:.1f} {y - 4}H{x + width}" stroke="{theme.rule}"/>'


def label_with_leader(x: float, y: float, label: str, leader_end: float, theme: Theme) -> str:
    leader_start: float = x + (len(label) + 1) * LETTER_WIDTH
    leader: str = (
        f'<path d="M{leader_start:.1f} {y - 1}H{leader_end:.1f}" stroke="{theme.leader}" stroke-width="1.5" stroke-dasharray="1.5 6.3"/>'
    )
    return text(x, y, label, theme.accent) + leader


def grade_squares(x: float, y: float, width: float, grade: float, theme: Theme) -> str:
    def colour(position: int) -> str:
        if grade >= position + 1:
            return theme.levels[3]
        return theme.levels[1] if grade > position else theme.levels[0]

    pitch: float = width / 9.76
    side: str = f"{pitch * 0.76:.1f}"
    return "".join(
        f'<rect x="{x + position * pitch:.1f}" y="{y}" width="{side}" height="{side}" rx="2.5" fill="{colour(position)}"/>'
        for position in range(10)
    )


def draw_degree(x: float, y: float, width: float, degree: Degree, theme: Theme) -> str:
    return (
        text(x, y, degree.title, theme.accent, bold=True)
        + text(x - 2, y + 42, f"{degree.grade}", theme.ink, size=38, bold=True)
        + text(x + 74, y + 42, "/10", theme.muted, size=14)
        + grade_squares(x, y + 54, width, degree.grade, theme)
        + "".join(highlighted_text(x, y + 93 + line * 20, *highlight, theme) for line, highlight in enumerate(degree.highlights))
    )


def draw_stack_row(x: float, y: float, right: float, area: str, theme: Theme) -> str:
    logo_width, gap = 19, 12
    tools: list[str] = STACK[area]
    tool_x: float = right - sum(logo_width + len(tool) * LETTER_WIDTH for tool in tools) - gap * (len(tools) - 1)
    drawing: str = label_with_leader(x, y, area, tool_x - 8, theme)
    for tool in tools:
        drawing += f'<path transform="translate({tool_x:.1f} {y - 11.5}) scale(.583)" d="{LOGOS[tool]}" fill="{theme.ink}"/>'
        drawing += text(tool_x + logo_width, y, tool, theme.ink)
        tool_x += logo_width + len(tool) * LETTER_WIDTH + gap
    return drawing


def pluralise_days(count: int) -> str:
    return f"{count} day" if count == 1 else f"{count} days"


def draw_facts(layout: Layout, activity: Activity, theme: Theme) -> Drawing:
    x, y, width = layout.facts_x, layout.facts_y, layout.facts_width
    right: float = x + width
    drawing: str = text(x, y, NAME, theme.ink, size=24, bold=True)
    drawing += text(x, y + 23, ROLE, theme.accent, size=16, bold=True)
    drawing += text(x, y + 42, FOCUS, theme.muted)
    y += 74
    drawing += section_title(x, y, width, "Education", theme)
    for column, degree in enumerate(DEGREES):
        drawing += draw_degree(x + column * layout.degree_offset, y + 25, layout.degree_width, degree, theme)
    y += 172
    drawing += section_title(x, y, width, "Stack", theme)
    for row, area in enumerate(STACK):
        drawing += draw_stack_row(x, y + 23 + row * 22, right, area, theme)
    y += 97
    drawing += section_title(x, y, width, "Last 12 months", theme)
    best_day: date = activity.best_day
    records: dict[str, str] = {
        "Active days": f"{activity.active_days}",
        "Current streak": pluralise_days(activity.current_streak),
        "Longest streak": pluralise_days(activity.longest_streak),
        "Best day": f"{activity.contributions[best_day]} on {best_day.day} {best_day:%b}",
    }
    for row, (label, value) in enumerate(records.items()):
        row_y: float = y + 23 + row * 20
        drawing += label_with_leader(x, row_y, label, right - (len(value) + 1) * LETTER_WIDTH, theme)
        drawing += text(right, row_y, value, theme.ink, bold=True, anchor="end")
    return Drawing(drawing, y + 100)


def activity_level(count: int) -> int:
    return sum(count >= threshold for threshold in (1, 4, 10, 20))


def polygon(points: Sequence[Point], colour: str) -> str:
    return f'<path d="M{"L".join(f"{point.x:.1f} {point.y:.1f}" for point in points)}Z" fill="{colour}"/>'


def draw_building(building: Building, colour: str) -> str:
    half_width, right_depth, left_depth = 11.9, 3.45, 5.85
    height: float = building.height
    back: Point = building.roof
    right: Point = Point(back.x + half_width, back.y + right_depth)
    front: Point = Point(back.x, back.y + right_depth + left_depth)
    left: Point = Point(back.x - half_width, back.y + left_depth)

    def wall(start: Point, end: Point, darkness: float) -> str:
        corners: tuple[Point, ...] = (start, end, Point(end.x, end.y + height), Point(start.x, start.y + height))
        return polygon(corners, mix(colour, "#000000", darkness))

    return polygon((back, right, front, left), colour) + wall(left, front, 0.28) + wall(front, right, 0.46)


def draw_weekday_bars(x: float, baseline: float, activity: Activity, theme: Theme) -> str:
    totals: list[int] = activity.weekday_totals
    busiest: int = max(totals)
    drawing: str = ""
    for weekday, total in enumerate(totals):
        bar_x: float = x + weekday * 21
        height: float = 4 + 50 * total / max(busiest, 1)
        colour: str = theme.levels[4] if total == busiest else theme.weekday_bar
        drawing += f'<rect x="{bar_x}" y="{baseline - height:.1f}" width="16" height="{height:.1f}" rx="1.5" fill="{colour}"/>'
        drawing += text(bar_x + 8, baseline + 16, "SMTWTFS"[weekday], theme.muted, size=12, anchor="middle")
    return drawing


def draw_highlightable_building(building: Building, highlights: list[Highlight], theme: Theme) -> str:
    marks: str = "".join(
        f'<g class="mark{index}">{draw_building(building, HIGHLIGHT_COLOUR)}</g>'
        for index, highlight in enumerate(highlights)
        if building in highlight.buildings
    )
    return draw_building(building, theme.levels[activity_level(building.count)]) + marks


def draw_arriving_building(building: Building, highlights: list[Highlight], theme: Theme) -> str:
    empty_plot: str = draw_building(Building(building.week, building.weekday, 0, building.busiest_count), theme.levels[0])
    flash: str = f'<g class="flash">{draw_building(building, HIGHLIGHT_COLOUR)}</g>'
    return f'{empty_plot}<g class="arrival">{draw_highlightable_building(building, highlights, theme)}{flash}</g>'


def draw_week(week: int, activity: Activity, scan: Scan, theme: Theme) -> str:
    best: Building = activity.best_building
    highlights: list[Highlight] = activity.highlights
    drawing: str = "".join(
        draw_arriving_building(building, highlights, theme) if building == best else draw_highlightable_building(building, highlights, theme)
        for building in activity.buildings[week * 7 : week * 7 + 7]
    )
    distance: int = abs(best.week - week)
    if distance < WEEKS_SHAKEN:
        shake_delay: float = distance * TICKS_PER_SHAKEN_WEEK * TICK_SECONDS
        drawing = f'<g class="shake" style="animation-delay:{shake_delay:.2f}s">{drawing}</g>'
    delay: str = f'style="animation-delay:{scan.ticks_to_reach(week) * TICK_SECONDS:.2f}s"'
    light: str = f'<use href="#light" class="light" x="{week * WEEK_STEP_X:.1f}" y="{week * WEEK_STEP_Y:.1f}" {delay}/>'
    return f'<g class="week" {delay}>{drawing}</g>{light}'


def define_light(theme: Theme) -> str:
    centre: Point = Point(91 - 3 * WEEK_STEP_X, 72 + 3 * (WEEK_STEP_Y + 2.6))
    reach: Point = Point(4.4 * WEEK_STEP_X, -4.4 * (WEEK_STEP_Y + 2.6))
    height = 84
    corners: tuple[Point, ...] = (
        Point(centre.x - reach.x, centre.y - reach.y),
        Point(centre.x + reach.x, centre.y + reach.y),
        Point(centre.x + reach.x, centre.y + reach.y - height),
        Point(centre.x - reach.x, centre.y - reach.y - height),
    )
    plane: str = (
        'gradientUnits="userSpaceOnUse" '
        f'gradientTransform="matrix({reach.x:.1f} {reach.y:.1f} 0 {-height} {centre.x:.1f} {centre.y:.1f})"'
    )
    return (
        f'<defs><linearGradient id="rise" x1="0" y1="0" x2="0" y2="1" {plane}><stop stop-color="{theme.scan}"/>'
        f'<stop offset=".4" stop-color="{theme.scan}" stop-opacity=".5"/><stop offset="1" stop-color="{theme.scan}" stop-opacity="0"/></linearGradient>'
        f'<linearGradient id="ends" x1="-1" y1="0" x2="1" y2="0" {plane}><stop stop-color="#fff" stop-opacity="0"/>'
        '<stop offset=".3" stop-color="#fff"/><stop offset=".7" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        f'<mask id="soft">{polygon(corners, "url(#ends)")}</mask><g id="light" mask="url(#soft)">{polygon(corners, "url(#rise)")}</g></defs>'
    )


def draw_month(month: Month, layout: Layout, city_top: float, theme: Theme) -> str:
    size, line_gap, text_gap, line_drop = 11, 1.5, 12, 6
    scale: float = layout.city_scale
    slope: float = WEEK_STEP_Y / WEEK_STEP_X
    corner: Point = Point(15 + 91 - 6 * WEEK_STEP_X - 11.9, 66 + 6 * (WEEK_STEP_Y + 2.6) + 5.85)
    start: float = (corner.x + month.start_week * WEEK_STEP_X) * scale + line_gap
    end: float = (corner.x + month.end_week * WEEK_STEP_X) * scale - line_gap

    def edge(x: float) -> float:
        return city_top + corner.y * scale + (x - corner.x * scale) * slope + line_drop

    drawing: str = f'<path d="M{start:.1f} {edge(start):.1f}L{end:.1f} {edge(end):.1f}" stroke="{theme.muted}" stroke-width="1.5"/>'
    centre: float = (start + end) / 2
    if end - start < len(month.name) * size * 0.602:
        return drawing
    label: str = text(0, 0, month.name, theme.muted, size=size, anchor="middle")
    return f'{drawing}<g transform="matrix(1 {slope:.3f} 0 1 {centre:.1f} {edge(centre) + text_gap:.1f})">{label}</g>'


def draw_tag(highlight: Highlight, index: int, layout: Layout, city_top: float) -> str:
    size, height = 12, 18
    width: float = len(highlight.label) * size * 0.602 + 12
    roof: Point = highlight.summit.roof
    tip: Point = Point((15 + roof.x) * layout.city_scale, city_top + roof.y * layout.city_scale - 3)
    left: float = max(2, min(tip.x - width / 2, layout.width - width - 2))
    top: float = tip.y - height - 5
    return (
        f'<g class="tag{index}"><rect x="{left:.1f}" y="{top:.1f}" width="{width:.1f}" height="{height}" rx="4" fill="{HIGHLIGHT_COLOUR}"/>'
        f"{polygon((Point(tip.x - 5, top + height - 0.5), Point(tip.x + 5, top + height - 0.5), tip), HIGHLIGHT_COLOUR)}"
        f"{text(left + width / 2, top + 13, highlight.label, OWL_PALETTE['pupil'], size=size, bold=True, anchor='middle')}</g>"
    )


def arrival_keyframes(scan: Scan) -> str:
    lifted, falling, level = "transform:translateY(-110px)", "animation-timing-function:cubic-bezier(.5,0,1,.7)", "transform:none"
    removal: float = scan.glow_end + 44
    last: int = len(scan.timeline)
    return (
        scan.keyframes(
            "arrival",
            {
                0: f"opacity:0;{lifted}",
                ARRIVAL_TICK: f"opacity:0;{lifted};{falling}",
                ARRIVAL_TICK + 2: "opacity:1",
                LANDING_TICK: f"opacity:1;{level}",
                LANDING_TICK + 2: f"opacity:1;transform:translateY(-5px);{falling}",
                LANDING_TICK + 4: f"opacity:1;{level}",
                removal: f"opacity:1;{level}",
                removal + 12: f"opacity:0;{level}",
                last: f"opacity:0;{lifted}",
            },
        )
        + scan.keyframes("flash", {0: "opacity:1", LANDING_TICK + 2: "opacity:1", LANDING_TICK + 16: "opacity:0", last: "opacity:0"})
        + scan.keyframes(
            "shake", {0: level, LANDING_TICK: level, LANDING_TICK + 2: "transform:translateY(-5px)", LANDING_TICK + 5: level, last: level}
        )
        + scan.keyframes(
            "alert",
            {
                0: "opacity:0;transform:translateY(4px)",
                STARTLE_TICK: "opacity:0;transform:translateY(4px)",
                STARTLE_TICK + 2: "opacity:1;transform:translateY(-1px)",
                STARTLE_TICK + 4: f"opacity:1;{level}",
                STARTLE_TICK + 18: f"opacity:1;{level}",
                STARTLE_TICK + 22: f"opacity:0;{level}",
                last: f"opacity:0;{level}",
            },
        )
        + scan.keyframes(
            "plume",
            {
                0: "opacity:0;transform:none",
                STARTLE_TICK + 1: "opacity:0;transform:none",
                STARTLE_TICK + 3: "opacity:1;transform:translate(2px,-5px) rotate(50deg)",
                STARTLE_TICK + 10: "opacity:1;transform:translate(4px,0) rotate(-35deg)",
                STARTLE_TICK + 17: "opacity:1;transform:translate(0,6px) rotate(35deg)",
                STARTLE_TICK + 24: "opacity:1;transform:translate(3px,12px) rotate(-25deg)",
                STARTLE_TICK + 30: "opacity:0;transform:translate(1px,16px) rotate(15deg)",
                last: "opacity:0;transform:none",
            },
        )
    )


def highlight_keyframes(scan: Scan, highlights: list[Highlight]) -> str:
    hidden, visible = "opacity:0", "opacity:1"
    keyframes: str = ""
    for index, highlight in enumerate(highlights):
        found: float = scan.start + LIGHT_TICKS / 2 + scan.ticks_to_reach(highlight.summit.week)
        dismissed: float = scan.verdict_end if index == 0 else found + 24
        steps: dict[float, str] = {0: hidden, found: hidden, found + 4: visible, dismissed: visible, dismissed + 8: hidden, len(scan.timeline): hidden}
        keyframes += scan.keyframes(f"mark{index}", steps) + scan.keyframes(f"tag{index}", steps)
    return keyframes


def scan_animation(scan: Scan, highlights: list[Highlight]) -> str:
    lit: float = scan.start + LIGHT_TICKS / 2
    last: int = len(scan.timeline)
    glow_start: int = STARTLE_TICK + len(OWL["startle"]) - TICKS_TO_STRAIGHTEN_GLASSES
    names: list[str] = ["week", "light", "glow", "arrival", "flash", "shake", "alert", "plume"]
    names += [f"{kind}{index}" for kind in ("mark", "tag") for index in range(len(highlights))]
    animations: str = "".join(f".{name}{{animation:{name} {scan.seconds:.2f}s ease-in-out infinite backwards}}" for name in names)
    hidden, visible, level = "opacity:0", "opacity:1", "transform:none"
    return (
        f".light,.glow,.flash,.alert,.plume{{opacity:0}}.plume{{transform-box:fill-box;transform-origin:center}}@media(prefers-reduced-motion:no-preference){{{animations}}}"
        + scan.keyframes("week", {0: level, scan.start: level, lit: "transform:translateY(-7px)", lit + 8: level, last: level})
        + scan.keyframes(
            "light", {0: hidden, scan.start: hidden, lit: f"opacity:{LIGHT_OPACITY}", scan.start + LIGHT_TICKS: hidden, last: hidden}
        )
        + scan.keyframes(
            "glow",
            {
                0: hidden,
                glow_start: hidden,
                glow_start + GLOW_TICKS: visible,
                scan.glow_end: visible,
                scan.glow_end + GLOW_TICKS: hidden,
                last: hidden,
            },
        )
        + arrival_keyframes(scan)
        + highlight_keyframes(scan, highlights)
    )


def draw_city(layout: Layout, top: float, activity: Activity, scan: Scan, theme: Theme) -> Drawing:
    scale: float = layout.city_scale
    buildings: str = "".join(draw_week(week, activity, scan, theme) for week in range(activity.weeks))
    city_top: float = top + layout.city_drop
    ground: float = city_top + 300 * scale
    right: float = layout.facts_x + layout.facts_width
    drawing: str = f'<g transform="translate({15 * scale:.1f} {city_top:.1f}) scale({scale})">{define_light(theme)}{buildings}</g>'
    drawing += text(right, top + 44, f"{activity.total:,}", theme.accent, size=36, bold=True, anchor="end")
    drawing += text(right, top + 64, "Contributions in the last year", theme.muted, anchor="end")
    drawing += "".join(draw_month(month, layout, city_top, theme) for month in activity.months)
    drawing += draw_weekday_bars(14, ground - 36 * scale + layout.bars_drop, activity, theme)
    drawing += "".join(draw_tag(highlight, index, layout, city_top) for index, highlight in enumerate(activity.highlights))
    return Drawing(drawing, ground + 32 + layout.bars_drop / 2)


def owl_class(symbol: str) -> str:
    material, shade = divmod(OWL["symbols"].index(symbol), OWL["shades"])
    name: str = OWL["materials"][material]
    return name if name in FLAT_MATERIALS else f"{name}{shade}"


def owl_colours() -> str:
    rules: list[str] = []
    for material, colour in OWL_PALETTE.items():
        if material in FLAT_MATERIALS:
            rules.append(f".{material}{{fill:{colour}}}")
            continue
        darkest: int = OWL["shades"] - 1
        depth: float = 0.3 if material in GLOWING_MATERIALS else 0.66
        rules += [f".{material}{shade}{{fill:{mix(colour, SHADOW, depth * (1 - shade / darkest))}}}" for shade in range(OWL["shades"])]
    return "".join(rules)


def row_segments(y: int, row: str) -> dict[str, str]:
    segments: dict[str, str] = {}
    x = 0
    for symbol, run in groupby(row):
        length: int = len(list(run))
        if symbol != EMPTY_CELL:
            name: str = owl_class(symbol)
            segments[name] = segments.get(name, "") + f"M{x} {y}h{length}v1h-{length}z"
        x += length
    return segments


def draw_owl_cells(rows: list[str]) -> str:
    paths: dict[str, str] = {}
    for y, row in enumerate(rows):
        for name, segments in row_segments(y, row).items():
            paths[name] = paths.get(name, "") + segments
    return "".join(f'<path class="{name}" d="{path}"/>' for name, path in paths.items())


def split_still_cells(drawings: list[list[str]]) -> OwlCells:
    columns_by_row: list[list[set[str]]] = [[{drawing[y][x] for drawing in drawings} for x in range(OWL_GRID)] for y in range(OWL_GRID)]
    still: list[str] = ["".join(next(iter(cell)) if len(cell) == 1 else EMPTY_CELL for cell in row) for row in columns_by_row]
    moving: list[list[str]] = [
        ["".join(EMPTY_CELL if len(columns_by_row[y][x]) == 1 else drawing[y][x] for x in range(OWL_GRID)) for y in range(OWL_GRID)]
        for drawing in drawings
    ]
    return OwlCells(still, moving)


def visibility_keyframes(drawing_index: int, timeline: list[int]) -> str:
    steps: list[str] = []
    for frame, shown in enumerate(timeline):
        is_visible: bool = shown == drawing_index
        was_visible: bool = frame > 0 and timeline[frame - 1] == drawing_index
        has_changed: bool = frame == 0 or is_visible != was_visible
        if has_changed:
            steps.append(f"{100 * frame / len(timeline):.3f}%{{visibility:{'visible' if is_visible else 'hidden'}}}")
    return f"@keyframes drawing{drawing_index}{{{''.join(steps)}}}"


def owl_animation(scan: Scan) -> str:
    drawings: range = range(len(OWL["drawings"]))
    animations: str = "".join(f"#drawing{index}{{animation:drawing{index} {scan.seconds:.2f}s step-end infinite}}" for index in drawings)
    keyframes: str = "".join(visibility_keyframes(index, scan.timeline) for index in drawings)
    return f".drawing{{visibility:hidden}}#drawing0{{visibility:visible}}@media(prefers-reduced-motion:no-preference){{{animations}}}{keyframes}"


def draw_glow(rows: list[str]) -> str:
    return f'<g class="glow">{draw_owl_cells(rows)}</g>' if rows else ""


def draw_plume(x: float, y: float, direction: int, delay: float) -> str:
    cells: str = "".join(
        f'<rect x="{column + 0.07:.2f}" y="{row + 0.07:.2f}" width=".86" height=".86" rx=".2" fill="{OWL_PALETTE[material]}"/>'
        for material, positions in PLUME_CELLS.items()
        for column, row in positions
    )
    return f'<g transform="translate({x} {y}) scale({direction} 1)"><g class="plume" style="animation-delay:{delay}s">{cells}</g></g>'


def draw_owl(layout: Layout) -> str:
    cells: OwlCells = split_still_cells(OWL["drawings"])
    glows: dict[str, list[str]] = OWL["glows"]
    drawings: str = "".join(
        f'<g class="drawing" id="drawing{index}">{draw_owl_cells(rows)}{draw_glow(glows.get(str(index), []))}</g>'
        for index, rows in enumerate(cells.moving)
    )
    return (
        '<defs><pattern id="square" width="1" height="1" patternUnits="userSpaceOnUse">'
        '<rect x=".07" y=".07" width=".86" height=".86" rx=".2" fill="#fff"/></pattern>'
        f'<mask id="squares" maskUnits="userSpaceOnUse" x="0" y="0" width="{OWL_GRID}" height="{OWL_GRID}">'
        f'<rect width="{OWL_GRID}" height="{OWL_GRID}" fill="url(#square)"/></mask></defs>'
        f'<g transform="translate({layout.owl_x} {layout.owl_y}) scale({layout.owl_cell})"><g mask="url(#squares)">'
        f'{draw_owl_cells(cells.still)}{drawings}<path class="alert" d="{EXCLAMATION_MARK}" fill="{HIGHLIGHT_COLOUR}"/></g>'
        f"{draw_plume(12, 17, -1, 0)}{draw_plume(40, 18, 1, 0.24)}</g>"
    )


def draw_card(layout: Layout, activity: Activity, theme: Theme) -> str:
    scan: Scan = Scan(activity.highlights[0].summit.week, activity.weeks)
    facts: Drawing = draw_facts(layout, activity, theme)
    city: Drawing = draw_city(layout, facts.bottom, activity, scan, theme)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {layout.width} {city.bottom:.0f}" width="{layout.width}" height="{city.bottom:.0f}">'
        f"<style>text{{white-space:pre}}{owl_colours()}{owl_animation(scan)}{scan_animation(scan, activity.highlights)}</style>"
        f'<g font-family="{FONT}">{draw_owl(layout)}{facts.markup}{city.markup}</g></svg>\n'
    )


def main() -> None:
    activity: Activity = Activity(download_contributions())
    cards: dict[str, str] = {
        f"card{layout.suffix}-{theme.name}.svg": draw_card(layout, activity, theme) for layout in LAYOUTS for theme in THEMES
    }
    ASSETS_FOLDER.mkdir(exist_ok=True)
    for name, card in cards.items():
        (ASSETS_FOLDER / name).write_text(card)
    print(f"{activity.total:,} contributions up to {activity.last_day}, {len(cards)} cards written")


if __name__ == "__main__":
    main()

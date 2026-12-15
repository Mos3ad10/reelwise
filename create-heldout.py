"""Locked 40-prompt test. Author before inspecting results. Never tune against these labels."""

import json
from pathlib import Path

items = []


def add(category, prompt, rules, subgenres=[]):
    items.append(
        dict(category=category, prompt=prompt, rules=rules, subgenres=subgenres)
    )


for prompt, rules in [
    (
        "Could you pick a French comedy for this evening?",
        dict(language="French", genre="Comedy"),
    ),
    ("I'd like an adventure made in Japan.", dict(country="Japan", genre="Adventure")),
    (
        "Something in Spanish with plenty of action, please.",
        dict(language="Spanish", genre="Action"),
    ),
    (
        "Find me a German documentary I can finish in under 100 minutes.",
        dict(language="German", genre="Documentary", max_minutes=99),
    ),
    (
        "I'm in the mood for a mystery from the 1970s.",
        dict(genre="Mystery", decade=1970),
    ),
    (
        "Let's watch some animation on Hulu tonight.",
        dict(genre="Animation", streaming_platform="Hulu"),
    ),
    (
        "Any Italian romance with a rating of at least 8?",
        dict(language="Italian", genre="Romance", min_rating=8),
    ),
    (
        "Can you suggest a fantasy released after 2015?",
        dict(genre="Fantasy", after=2015),
    ),
]:
    add("natural", prompt, rules)
for prompt, rules in [
    ("A comedy without horror, please.", dict(genre="Comedy", exclude=["Horror"])),
    ("I want adventure, but no romance.", dict(genre="Adventure", exclude=["Romance"])),
    (
        "A drama without action or horror.",
        dict(genre="Drama", exclude=["Action", "Horror"]),
    ),
    (
        "English thriller, no sci-fi.",
        dict(language="English", genre="Thriller", exclude=["Sci-Fi"]),
    ),
    (
        "Animation on Disney+ without crime.",
        dict(genre="Animation", streaming_platform="Disney+", exclude=["Crime"]),
    ),
    (
        "A French mystery without fantasy.",
        dict(language="French", genre="Mystery", exclude=["Fantasy"]),
    ),
    (
        "Documentary before 2010, no comedy.",
        dict(genre="Documentary", before=2010, exclude=["Comedy"]),
    ),
    (
        "An adventure under 140 minutes without horror or thriller.",
        dict(genre="Adventure", max_minutes=139, exclude=["Horror", "Thriller"]),
    ),
]:
    add("negative", prompt, rules)
for prompt, rules in [
    (
        "Show me a Meryl Streep film from the 1980s.",
        dict(actor="Meryl Streep", decade=1980),
    ),
    (
        "A Scarlett Johansson thriller would be nice.",
        dict(actor="Scarlett Johansson", genre="Thriller"),
    ),
    (
        "Find Christian Bale in an English movie.",
        dict(actor="Christian Bale", language="English"),
    ),
    (
        "Jennifer Lawrence on Prime Video, please.",
        dict(actor="Jennifer Lawrence", streaming_platform="Prime Video"),
    ),
    (
        "Something James Cameron directed before 2005.",
        dict(director="James Cameron", before=2005),
    ),
    (
        "A Martin Scorsese crime movie with a rating of at least 7.",
        dict(director="Martin Scorsese", genre="Crime", min_rating=7),
    ),
    (
        "Pick a Patty Jenkins movie under 125 minutes.",
        dict(director="Patty Jenkins", max_minutes=124),
    ),
    (
        "A Steven Spielberg film from the 2010s.",
        dict(director="Steven Spielberg", decade=2010),
    ),
]:
    add("people", prompt, rules)
for prompt, subs in [
    (
        "I need something silly and easy after an exhausting week.",
        ["Slapstick", "Satire", "Comedy Animation"],
    ),
    (
        "I'd love a story of ordinary people falling in love.",
        ["Rom-Com", "Romantic Drama", "Teen Romance"],
    ),
    (
        "Make me uneasy with secrets and suspicious characters.",
        ["Psychological", "Conspiracy", "Whodunit", "Detective Mystery"],
    ),
    (
        "I feel like escaping into enchanted lands and mythical creatures.",
        ["Epic Fantasy", "Mythic", "Dark Fantasy", "Urban Fantasy"],
    ),
    ("Give me a tense tale about people trying to stay alive.", ["Survival"]),
    ("I'd like a sweeping journey among the stars.", ["Space Opera"]),
    ("Something about real people who made history.", ["Biography", "Historical"]),
    (
        "A treasure hunt through dangerous places sounds fun.",
        ["Treasure Hunt", "Jungle", "Epic Quest"],
    ),
]:
    add("vague_mood", prompt, {}, subs)
for prompt, rules in [
    (
        "English crime on Netflix from the 2000s, under 130 minutes, rated 7+.",
        dict(
            language="English",
            genre="Crime",
            streaming_platform="Netflix",
            decade=2000,
            max_minutes=129,
            min_rating=7,
        ),
    ),
    (
        "Japanese drama on Hulu after 1995, under 140 minutes.",
        dict(
            language="Japanese",
            genre="Drama",
            streaming_platform="Hulu",
            after=1995,
            max_minutes=139,
        ),
    ),
    (
        "French romance on Prime Video from the 1990s, under 120 minutes.",
        dict(
            language="French",
            genre="Romance",
            streaming_platform="Prime Video",
            decade=1990,
            max_minutes=119,
        ),
    ),
    (
        "English action from USA on Disney+, rated 7+.",
        dict(
            language="English",
            country="USA",
            genre="Action",
            streaming_platform="Disney+",
            min_rating=7,
        ),
    ),
    (
        "Mandarin fantasy on HBO Max from the 2010s, under 150 minutes.",
        dict(
            language="Mandarin",
            genre="Fantasy",
            streaming_platform="HBO Max",
            decade=2010,
            max_minutes=149,
        ),
    ),
    (
        "Spanish comedy on Peacock after 2000, rated 7+.",
        dict(
            language="Spanish",
            genre="Comedy",
            streaming_platform="Peacock",
            after=2000,
            min_rating=7,
        ),
    ),
    (
        "German mystery on MGM+ before 2000, under 125 minutes.",
        dict(
            language="German",
            genre="Mystery",
            streaming_platform="MGM+",
            before=2000,
            max_minutes=124,
        ),
    ),
    (
        "Hindi adventure on Paramount+ from the 1980s, under 140 minutes.",
        dict(
            language="Hindi",
            genre="Adventure",
            streaming_platform="Paramount+",
            decade=1980,
            max_minutes=139,
        ),
    ),
]:
    add("strict", prompt, rules)
assert len(items) == 40
Path("reports/polish/test-prompts.json").write_text(
    json.dumps(items, indent=2), encoding="utf8"
)

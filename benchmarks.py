"""Fixed real-movie benchmark labels, independent of retrieval and model output."""

import json
from pathlib import Path


def dev_tasks():
    genres = [
        "Adventure",
        "Horror",
        "Animation",
        "Sci-Fi",
        "Thriller",
        "Action",
        "Drama",
        "Crime",
        "Comedy",
        "Fantasy",
    ]
    for genre in genres:
        yield "genre", f"Recommend a highly rated {genre} movie", {"genre": genre}, []
    for language, genre in [
        ("English", "Thriller"),
        ("French", "Drama"),
        ("Japanese", "Animation"),
        ("Korean", "Thriller"),
        ("Hindi", "Drama"),
        ("Spanish", "Comedy"),
        ("Italian", "Crime"),
        ("German", "Drama"),
        ("Mandarin", "Action"),
        ("Arabic", "Drama"),
    ]:
        yield (
            "language",
            f"Recommend {language} {genre} films",
            dict(language=language, genre=genre),
            [],
        )
    for person in [
        "Tom Hanks",
        "Tom Holland",
        "Brad Pitt",
        "Emma Stone",
        "Scarlett Johansson",
        "Leonardo DiCaprio",
        "Keanu Reeves",
        "Robert Downey Jr.",
        "Christian Bale",
        "Meryl Streep",
    ]:
        yield "cast", f"Show me films starring {person}", {"actor": person}, []
    for person in [
        "Christopher Nolan",
        "Steven Spielberg",
        "Martin Scorsese",
        "Quentin Tarantino",
        "Denis Villeneuve",
        "Greta Gerwig",
        "Bong Joon Ho",
        "Sofia Coppola",
        "James Cameron",
        "Stanley Kubrick",
    ]:
        yield (
            "director",
            f"Show me films directed by {person}",
            {"director": person},
            [],
        )
    for prompt, rules in [
        (
            "Show me films starring Tom Holland, excluding Spider-Man films",
            dict(actor="Tom Holland", exclude_titles=["Spider-Man"]),
        ),
        (
            "Show me films starring Tom Hanks, excluding Toy Story films",
            dict(actor="Tom Hanks", exclude_titles=["Toy Story"]),
        ),
        ("Show me the movie titled Titanic", dict(title="Titanic")),
        ("Show me the movie titled Inception", dict(title="Inception")),
        ("Show me the movie titled The Matrix", dict(title="The Matrix")),
        ("Show me the movie titled Alien", dict(title="Alien")),
        ("Show me the movie titled Amélie", dict(title="Amélie")),
        ("Recommend Crime without Horror", dict(genre="Crime", exclude=["Horror"])),
        ("Recommend Comedy without Romance", dict(genre="Comedy", exclude=["Romance"])),
        ("Recommend Sci-Fi without Horror", dict(genre="Sci-Fi", exclude=["Horror"])),
    ]:
        yield "entity_negative", prompt, rules, []


def heldout_tasks():
    for language, genre in [
        ("French", "Comedy"),
        ("Japanese", "Drama"),
        ("Korean", "Action"),
        ("Spanish", "Thriller"),
        ("German", "Documentary"),
        ("Italian", "Romance"),
        ("English", "Mystery"),
        ("Hindi", "Romance"),
    ]:
        yield (
            "language",
            f"I would like a {language} {genre} film tonight",
            dict(language=language, genre=genre),
            [],
        )
    for actor, genre in [
        ("Tom Holland", "Adventure"),
        ("Meryl Streep", "Drama"),
        ("Scarlett Johansson", "Thriller"),
        ("Christian Bale", "Drama"),
        ("Jennifer Lawrence", "Drama"),
        ("Ryan Gosling", "Romance"),
        ("Denzel Washington", "Action"),
        ("Natalie Portman", "Drama"),
    ]:
        yield (
            "cast",
            f"Find {genre} starring {actor}",
            dict(actor=actor, genre=genre),
            [],
        )
    for person in [
        "Alfred Hitchcock",
        "Francis Ford Coppola",
        "Ridley Scott",
        "Wes Anderson",
        "David Fincher",
        "Hayao Miyazaki",
        "Ang Lee",
        "Pedro Almodóvar",
    ]:
        yield (
            "director",
            f"I would like a film directed by {person}",
            dict(director=person),
            [],
        )
    for prompt, rules in [
        ("Adventure without Romance", dict(genre="Adventure", exclude=["Romance"])),
        (
            "Drama without Action or Horror",
            dict(genre="Drama", exclude=["Action", "Horror"]),
        ),
        (
            "English Thriller without Sci-Fi",
            dict(genre="Thriller", language="English", exclude=["Sci-Fi"]),
        ),
        ("Animation without Crime", dict(genre="Animation", exclude=["Crime"])),
        (
            "French Mystery without Fantasy",
            dict(genre="Mystery", language="French", exclude=["Fantasy"]),
        ),
        (
            "Documentary before 2010 without Comedy",
            dict(genre="Documentary", before=2010, exclude=["Comedy"]),
        ),
        (
            "Comedy starring Tom Hanks, excluding Toy Story films",
            dict(actor="Tom Hanks", genre="Comedy", exclude_titles=["Toy Story"]),
        ),
        (
            "Action starring Tom Holland, excluding Spider-Man films",
            dict(actor="Tom Holland", genre="Action", exclude_titles=["Spider-Man"]),
        ),
    ]:
        yield "negative", prompt, rules, []
    for term in [
        "time travel",
        "heist",
        "space travel",
        "detective",
        "vampire",
        "zombie",
        "friendship",
        "world war ii",
    ]:
        yield "keyword", f"Recommend movies about {term}", dict(keyword=term), []


def write_manifest():
    out = {
        split: [
            dict(category=c, prompt=p, rules=r, subgenres=s) for c, p, r, s in tasks()
        ]
        for split, tasks in [("dev", dev_tasks), ("test", heldout_tasks)]
    }
    assert len(out["dev"]) == 50 and len(out["test"]) == 40
    assert not ({q["prompt"] for q in out["dev"]} & {q["prompt"] for q in out["test"]})
    Path("reports/benchmark-prompts.json").write_text(
        json.dumps(out, indent=2), encoding="utf8"
    )
    return out


if __name__ == "__main__":
    write_manifest()

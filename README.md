# Pokédex — Python

A desktop Pokédex app built with Python, Pygame, and the free [PokeAPI](https://pokeapi.co). No API key needed.

---

## Quick Start

**1. Install dependencies**
```bash
pip install -r requirements.txt
```

**2. Run the app**
```bash
python ui.py
```

---

## Run Tests

```bash
pip install pytest
pytest tests/ -v
```

---

## Features

- Search by name or partial name (type "char" → finds Charmander)
- Search by Pokédex number
- Random Pokémon button
- Filter random rolls by type (click a type badge first)
- Evolution chain display — click any stage to navigate
- Shiny sprite toggle
- Favorite Pokémon (saved in memory during session)
- Previous / Next navigation
- Base stats with color-coded animated bars
- Official artwork sprites

---

## Project Structure

```
pokedex-python/
├── pokemon.py          # Pokemon class, Pokedex class, API helpers
├── ui.py               # Pygame GUI
├── tests/
│   └── test_pokemon.py # Pytest tests for all classes
├── requirements.txt
└── README.md
```

---

## Classes

### `Pokemon`
Stores all data about a single Pokémon parsed from PokeAPI responses.

| Attribute | Type | Description |
|---|---|---|
| `id` | int | Pokédex number |
| `name` | str | Pokémon name |
| `types` | list[str] | Type(s) |
| `stats` | dict | Base stats |
| `abilities` | list[str] | Non-hidden abilities |
| `hidden_ability` | str or None | Hidden ability |
| `sprite_url` | str | Official artwork URL |
| `flavor_text` | str | Pokédex description |
| `evolution_chain_url` | str | URL to fetch evolutions |

### `Pokedex`
Handles all API calls with caching.

| Method | Description |
|---|---|
| `get_pokemon(name_or_id)` | Fetch a Pokémon by name or number |
| `get_random_pokemon(type_filter)` | Random Pokémon, optionally filtered by type |
| `fuzzy_search(query)` | Find best matching name from partial input |
| `get_evolution_chain(pokemon)` | Return list of names in evolution chain |

---

## Milestones

- [x] **Milestone 1** — PokeAPI data retrieval + searchable UI
- [x] **Milestone 2** — `Pokemon` and `Pokedex` classes complete
- [x] **Milestone 3** — Fuzzy search, type-filtered random
- [x] **Milestone 4** — Full display: sprites, stats, evolutions, types

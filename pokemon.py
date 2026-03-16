import random
import requests
from io import BytesIO
from PIL import Image

# base url for all pokeapi requests
BASE_URL = "https://pokeapi.co/api/v2"
MAX_POKEMON_ID = 898

# rgb color for each pokemon type, used for ui tinting
TYPE_COLORS = {
    "normal":   (168, 168, 120),
    "fire":     (240, 128,  48),
    "water":    (104, 144, 240),
    "electric": (248, 208,  48),
    "grass":    (120, 200,  80),
    "ice":      (152, 216, 216),
    "fighting": (192,  48,  40),
    "poison":   (160,  64, 160),
    "ground":   (224, 192, 104),
    "flying":   (168, 144, 240),
    "psychic":  (248,  88, 136),
    "bug":      (168, 184,  32),
    "rock":     (184, 160,  56),
    "ghost":    (112,  88, 152),
    "dragon":   (112,  56, 248),
    "dark":     (112,  88,  72),
    "steel":    (184, 184, 208),
    "fairy":    (238, 153, 172),
}

# colors and short labels for each base stat bar
STAT_COLORS = {
    "hp":              (255, 80,  80),
    "attack":          (240, 128,  48),
    "defense":         (250, 192,   0),
    "special-attack":  (104, 144, 240),
    "special-defense": (120, 200,  80),
    "speed":           (248,  88, 136),
}

STAT_LABELS = {
    "hp":              "HP",
    "attack":          "ATK",
    "defense":         "DEF",
    "special-attack":  "SP.ATK",
    "special-defense": "SP.DEF",
    "speed":           "SPD",
}


class Pokemon:
    # parses raw pokeapi response dicts into a clean object.
    # species_data is optional but adds flavor text, genus, and evolution info.
    def __init__(self, data: dict, species_data: dict = None):
        self.id = data["id"]
        self.name = data["name"]
        self.height = data["height"] / 10  # convert decimetres to metres
        self.weight = data["weight"] / 10  # convert hectograms to kg
        self.base_experience = data.get("base_experience", 0)

        self.types = [t["type"]["name"] for t in data["types"]]
        self.primary_type = self.types[0] if self.types else "normal"

        # separate visible abilities from the hidden one
        self.abilities = [
            a["ability"]["name"].replace("-", " ")
            for a in data["abilities"]
            if not a["is_hidden"]
        ]
        self.hidden_ability = next(
            (a["ability"]["name"].replace("-", " ")
             for a in data["abilities"] if a["is_hidden"]),
            None,
        )

        self.stats = {
            s["stat"]["name"]: s["base_stat"]
            for s in data["stats"]
        }
        self.total_stats = sum(self.stats.values())

        # prefer official artwork, fall back to the basic front sprite
        self.sprite_url = (
            data.get("sprites", {})
            .get("other", {})
            .get("official-artwork", {})
            .get("front_default")
            or data.get("sprites", {}).get("front_default")
        )
        self.shiny_sprite_url = (
            data.get("sprites", {})
            .get("other", {})
            .get("official-artwork", {})
            .get("front_shiny")
            or data.get("sprites", {}).get("front_shiny")
        )

        # species fields start empty and get filled if species_data is provided
        self.flavor_text = ""
        self.genus = ""
        self.evolution_chain_url = None
        self.generation = ""

        if species_data:
            self._load_species(species_data)

    def _load_species(self, species_data: dict):
        # grab the most recent english flavor text entry
        en_entries = [
            e for e in species_data.get("flavor_text_entries", [])
            if e["language"]["name"] == "en"
        ]
        if en_entries:
            self.flavor_text = (
                en_entries[-1]["flavor_text"]
                .replace("\f", " ")
                .replace("\n", " ")
            )

        self.genus = next(
            (g["genus"] for g in species_data.get("genera", [])
             if g["language"]["name"] == "en"),
            "",
        )

        chain = species_data.get("evolution_chain", {})
        self.evolution_chain_url = chain.get("url") if chain else None

        gen = species_data.get("generation", {})
        self.generation = gen.get("name", "").replace("generation-", "Gen ").upper()

    def get_type_color(self) -> tuple:
        # returns the rgb tuple for the primary type, defaulting to grey
        return TYPE_COLORS.get(self.primary_type, (100, 100, 100))

    def __repr__(self):
        return f"<Pokemon #{self.id:03d} {self.name.capitalize()}>"


class Pokedex:
    # handles all api calls and caches results to avoid duplicate requests
    def __init__(self):
        self._cache: dict[str, Pokemon] = {}
        self._all_names: list[str] = []

    def _fetch(self, url: str) -> dict:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()

    def get_pokemon(self, name_or_id) -> Pokemon:
        key = str(name_or_id).lower().strip()

        if key in self._cache:
            return self._cache[key]

        data = self._fetch(f"{BASE_URL}/pokemon/{key}")

        # species data is a separate endpoint, so we try it independently
        try:
            species_data = self._fetch(f"{BASE_URL}/pokemon-species/{data['name']}")
        except Exception:
            species_data = None

        pokemon = Pokemon(data, species_data)

        # cache by both name and id so either lookup works
        self._cache[pokemon.name] = pokemon
        self._cache[str(pokemon.id)] = pokemon
        return pokemon

    def get_evolution_chain(self, pokemon: Pokemon) -> list[str]:
        # returns an ordered list of names from base form to final evolution
        if not pokemon.evolution_chain_url:
            return [pokemon.name]
        try:
            data = self._fetch(pokemon.evolution_chain_url)
            names = []
            def walk(node):
                if not node:
                    return
                names.append(node["species"]["name"])
                for next_node in node.get("evolves_to", []):
                    walk(next_node)
            walk(data.get("chain"))
            return names
        except Exception:
            return [pokemon.name]

    def get_random_pokemon(self, type_filter: str = None) -> Pokemon:
        if type_filter:
            # fetch the full list for that type and pick from it
            data = self._fetch(f"{BASE_URL}/type/{type_filter.lower()}")
            entries = [
                p["pokemon"]["name"]
                for p in data.get("pokemon", [])
                if int(p["pokemon"]["url"].rstrip("/").split("/")[-1]) <= MAX_POKEMON_ID
            ]
            name = random.choice(entries)
            return self.get_pokemon(name)
        return self.get_pokemon(random.randint(1, MAX_POKEMON_ID))

    def fuzzy_search(self, query: str) -> str | None:
        # numbers skip the name list and go straight to the api
        q = query.lower().strip()
        if q.isdigit():
            return q

        # load all names once and reuse from cache on subsequent searches
        if not self._all_names:
            data = self._fetch(f"{BASE_URL}/pokemon?limit={MAX_POKEMON_ID}&offset=0")
            self._all_names = [r["name"] for r in data["results"]]

        # try exact, then starts-with, then contains
        exact = next((n for n in self._all_names if n == q), None)
        if exact:
            return exact

        starts = sorted([n for n in self._all_names if n.startswith(q)], key=len)
        if starts:
            return starts[0]

        contains = sorted([n for n in self._all_names if q in n], key=len)
        if contains:
            return contains[0]

        return None

    def load_sprite(self, url: str, size: tuple = (220, 220)) -> Image.Image | None:
        # downloads and resizes a sprite image, returns none on failure
        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            img = Image.open(BytesIO(resp.content)).convert("RGBA")
            img = img.resize(size, Image.LANCZOS)
            return img
        except Exception:
            return None

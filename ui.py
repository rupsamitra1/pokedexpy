import sys
import math
import threading
import pygame
from io import BytesIO
from PIL import Image
from pokemon import Pokedex, TYPE_COLORS, STAT_COLORS, STAT_LABELS

pygame.init()
pygame.font.init()

WIDTH, HEIGHT = 900, 660
FPS = 60

# color palette
BG_DEEP    = (15,  5, 32)
BG_CARD    = (30, 16, 53)
BG_SURFACE = (39, 21, 69)
BG_HOVER   = (50, 26, 88)
TEXT_WHITE = (240, 232, 255)
TEXT_MUTED = (153, 133, 196)
TEXT_DIM   = (90,  72, 120)
ACCENT     = (255, 203,   5)
RED        = (230,  57,  70)
GREEN      = (120, 200,  80)

# font sizes for different ui contexts
try:
    FONT_TITLE  = pygame.font.Font(None, 72)
    FONT_NAME   = pygame.font.Font(None, 52)
    FONT_MED    = pygame.font.Font(None, 28)
    FONT_SMALL  = pygame.font.Font(None, 22)
    FONT_TINY   = pygame.font.Font(None, 18)
    FONT_LABEL  = pygame.font.Font(None, 20)
except Exception:
    FONT_TITLE = FONT_NAME = FONT_MED = FONT_SMALL = FONT_TINY = FONT_LABEL = pygame.font.Font(None, 24)

TYPE_BADGE_W, TYPE_BADGE_H = 80, 22
STAT_MAX = 180  # cap for the stat bar fill calculation


def darken(color, factor=0.6):
    return tuple(max(0, int(c * factor)) for c in color)


def lighten(color, factor=1.4):
    return tuple(min(255, int(c * factor)) for c in color)


def alpha_surface(color, alpha, rect):
    # creates a semi-transparent surface for overlay effects
    s = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    s.fill((*color, alpha))
    return s


def draw_rounded_rect(surface, color, rect, radius=12):
    pygame.draw.rect(surface, color, rect, border_radius=radius)


def draw_rounded_rect_border(surface, color, rect, width=1, radius=12):
    pygame.draw.rect(surface, color, rect, width=width, border_radius=radius)


def pil_to_surface(img: Image.Image) -> pygame.Surface:
    # converts a pillow image into a pygame surface
    raw = img.tobytes()
    return pygame.image.fromstring(raw, img.size, "RGBA")


def wrap_text(text, font, max_width):
    # breaks a string into lines that fit within max_width pixels
    words = text.split()
    lines = []
    current = ""
    for word in words:
        test = (current + " " + word).strip()
        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


class Button:
    def __init__(self, rect, text, color=BG_SURFACE, text_color=TEXT_WHITE,
                 font=None, radius=10, accent_color=None):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = color
        self.hover_color = lighten(color, 1.3)
        self.text_color = text_color
        self.font = font or FONT_SMALL
        self.radius = radius
        self.accent_color = accent_color
        self.hovered = False
        self.active = False  # active buttons render with the accent color

    def draw(self, surface):
        color = self.hover_color if self.hovered else self.color
        if self.active:
            color = self.accent_color or ACCENT
            text_color = BG_DEEP
        else:
            text_color = self.text_color

        draw_rounded_rect(surface, color, self.rect, self.radius)
        if self.active and self.accent_color:
            draw_rounded_rect_border(surface, lighten(self.accent_color, 1.3), self.rect, 2, self.radius)

        label = self.font.render(self.text, True, text_color)
        lx = self.rect.centerx - label.get_width() // 2
        ly = self.rect.centery - label.get_height() // 2
        surface.blit(label, (lx, ly))

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                return True
        return False


class SearchBar:
    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.text = ""
        self.focused = False
        self.cursor_visible = True
        self.cursor_timer = 0

    def draw(self, surface):
        border_color = ACCENT if self.focused else (60, 40, 90)
        draw_rounded_rect(surface, BG_SURFACE, self.rect, 10)
        draw_rounded_rect_border(surface, border_color, self.rect, 2, 10)

        if not self.text:
            # show placeholder when empty
            ph = FONT_MED.render("Search by name or number...", True, TEXT_DIM)
            surface.blit(ph, (self.rect.x + 14, self.rect.centery - ph.get_height() // 2))
        else:
            txt_surf = FONT_MED.render(self.text, True, TEXT_WHITE)
            surface.blit(txt_surf, (self.rect.x + 14, self.rect.centery - txt_surf.get_height() // 2))
            if self.focused and self.cursor_visible:
                cx = self.rect.x + 14 + txt_surf.get_width() + 2
                cy = self.rect.centery - 10
                pygame.draw.line(surface, ACCENT, (cx, cy), (cx, cy + 20), 2)

    def update(self, dt):
        # blink the cursor every 500ms
        self.cursor_timer += dt
        if self.cursor_timer >= 500:
            self.cursor_visible = not self.cursor_visible
            self.cursor_timer = 0

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.focused = self.rect.collidepoint(event.pos)
        if event.type == pygame.KEYDOWN and self.focused:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return "submit"
            elif event.unicode and event.unicode.isprintable():
                self.text += event.unicode
        return None


class PokedexApp:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Pokedex")
        self.clock = pygame.time.Clock()
        self.pokedex = Pokedex()

        # current pokemon state
        self.pokemon = None
        self.sprite_surface = None
        self.shiny_sprite_surface = None
        self.evo_chain = []
        self.evo_sprites = {}  # name -> pygame surface for each evo stage
        self.show_shiny = False
        self.loading = False
        self.error = ""
        self.favorites: list[int] = []
        self.active_type_filter = ""

        self.search_bar = SearchBar((20, 14, 420, 42))

        self.btn_find   = Button((450, 14, 90, 42),              "Find",      BG_SURFACE, TEXT_WHITE)
        self.btn_random = Button((550, 14, 110, 42),             "Random",    BG_SURFACE, ACCENT)
        self.btn_prev   = Button((20, HEIGHT - 54, 120, 38),     "Prev",      BG_SURFACE)
        self.btn_next   = Button((160, HEIGHT - 54, 120, 38),    "Next",      BG_SURFACE)
        self.btn_shiny  = Button((WIDTH - 140, HEIGHT - 54, 120, 38), "Shiny", BG_SURFACE)
        self.btn_fav    = Button((WIDTH - 270, HEIGHT - 54, 120, 38), "Fave",  BG_SURFACE)

        self.type_buttons: list[tuple[Button, str]] = []
        self._build_type_buttons()
        self._evo_rects: dict[str, pygame.Rect] = {}

        self._load_pokemon_async("bulbasaur")

    def _build_type_buttons(self):
        # lay out the type filter pills in rows across the top
        types = list(TYPE_COLORS.keys())
        x, y = 20, 66
        for t in types:
            color = TYPE_COLORS[t]
            btn = Button((x, y, TYPE_BADGE_W, TYPE_BADGE_H), t, darken(color, 0.5),
                         TEXT_WHITE, FONT_LABEL, radius=20, accent_color=color)
            self.type_buttons.append((btn, t))
            x += TYPE_BADGE_W + 6
            if x + TYPE_BADGE_W > WIDTH - 20:
                x = 20
                y += TYPE_BADGE_H + 6

    def _load_pokemon_async(self, name_or_id, fuzzy=False):
        # runs the api fetch on a background thread to keep the ui responsive
        self.loading = True
        self.error = ""

        def task():
            try:
                if fuzzy:
                    matched = self.pokedex.fuzzy_search(str(name_or_id))
                    if not matched:
                        self.error = f'no pokemon found matching "{name_or_id}"'
                        self.loading = False
                        return
                    name_or_id_resolved = matched
                else:
                    name_or_id_resolved = name_or_id

                poke = self.pokedex.get_pokemon(name_or_id_resolved)
                self.pokemon = poke
                self.evo_chain = self.pokedex.get_evolution_chain(poke)
                self.show_shiny = False

                # load main sprite
                if poke.sprite_url:
                    img = self.pokedex.load_sprite(poke.sprite_url, (220, 220))
                    self.sprite_surface = pil_to_surface(img) if img else None
                else:
                    self.sprite_surface = None

                # load shiny sprite separately
                if poke.shiny_sprite_url:
                    img = self.pokedex.load_sprite(poke.shiny_sprite_url, (220, 220))
                    self.shiny_sprite_surface = pil_to_surface(img) if img else None
                else:
                    self.shiny_sprite_surface = None

                # load small sprites for each evolution stage
                self.evo_sprites = {}
                for evo_name in self.evo_chain:
                    try:
                        evo_poke = self.pokedex.get_pokemon(evo_name)
                        if evo_poke.sprite_url:
                            img = self.pokedex.load_sprite(evo_poke.sprite_url, (64, 64))
                            if img:
                                self.evo_sprites[evo_name] = pil_to_surface(img)
                    except Exception:
                        pass

                self.btn_fav.text = "Fave" if poke.id not in self.favorites else "Unfave"
                self.btn_fav.active = poke.id in self.favorites

            except Exception:
                self.error = f'couldn\'t load "{name_or_id}". try another name or number.'
                self.pokemon = None
            finally:
                self.loading = False

        threading.Thread(target=task, daemon=True).start()

    def _load_random(self):
        self.loading = True
        self.error = ""

        def task():
            try:
                poke = self.pokedex.get_random_pokemon(self.active_type_filter or None)
                self._load_pokemon_async(poke.name)
            except Exception:
                self.error = "couldn't fetch a random pokemon. try again!"
                self.loading = False

        threading.Thread(target=task, daemon=True).start()

    def draw_header(self):
        s = self.screen
        title = FONT_TITLE.render("Pokedex", True, ACCENT)
        s.blit(title, (WIDTH - title.get_width() - 20, 4))

        self.search_bar.draw(s)
        self.btn_find.draw(s)
        self.btn_random.draw(s)

        for btn, t in self.type_buttons:
            btn.active = self.active_type_filter == t
            btn.draw(s)

    def draw_loading(self):
        # spinning dot ring centered on screen
        cx, cy = WIDTH // 2, HEIGHT // 2
        t = pygame.time.get_ticks()
        angle = (t % 1000) / 1000 * 360
        for i in range(8):
            a = angle + i * 45
            rx = cx + 30 * math.cos(math.radians(a))
            ry = cy + 30 * math.sin(math.radians(a))
            alpha = int(255 * (i / 8))
            pygame.draw.circle(self.screen, (*ACCENT, alpha), (int(rx), int(ry)), 5)
        label = FONT_MED.render("Loading...", True, TEXT_MUTED)
        self.screen.blit(label, (cx - label.get_width() // 2, cy + 50))

    def draw_error(self):
        r = pygame.Rect(20, 130, WIDTH - 40, 50)
        draw_rounded_rect(self.screen, (80, 20, 20), r, 10)
        draw_rounded_rect_border(self.screen, RED, r, 1, 10)
        msg = FONT_MED.render("  " + self.error, True, RED)
        self.screen.blit(msg, (r.x + 14, r.centery - msg.get_height() // 2))

    def draw_pokemon(self):
        p = self.pokemon
        if not p:
            return

        s = self.screen
        CONTENT_TOP = 128
        type_color = p.get_type_color()

        # main card background
        card_rect = pygame.Rect(15, CONTENT_TOP, WIDTH - 30, HEIGHT - CONTENT_TOP - 60)
        draw_rounded_rect(s, BG_CARD, card_rect, 16)

        # subtle type-colored glow at the top of the card
        glow = alpha_surface(type_color, 30, pygame.Rect(0, 0, WIDTH - 30, 160))
        s.blit(glow, (15, CONTENT_TOP))

        # decorative ring in the top right corner
        ring_surf = pygame.Surface((300, 300), pygame.SRCALPHA)
        pygame.draw.circle(ring_surf, (*type_color, 18), (150, 150), 140, 40)
        s.blit(ring_surf, (WIDTH - 330, CONTENT_TOP - 30))

        # pokedex number and genus
        num_txt = FONT_SMALL.render(f"#{p.id:03d}  {p.genus}", True, (*type_color, 200))
        s.blit(num_txt, (30, CONTENT_TOP + 10))

        name_surf = FONT_NAME.render(p.name.capitalize(), True, TEXT_WHITE)
        s.blit(name_surf, (30, CONTENT_TOP + 28))

        # type badges
        tx = 30
        for t in p.types:
            tc = TYPE_COLORS.get(t, (100, 100, 100))
            badge = pygame.Rect(tx, CONTENT_TOP + 72, TYPE_BADGE_W, TYPE_BADGE_H)
            draw_rounded_rect(s, darken(tc, 0.55), badge, 20)
            draw_rounded_rect_border(s, tc, badge, 1, 20)
            tl = FONT_LABEL.render(t.upper(), True, lighten(tc, 1.6))
            s.blit(tl, (badge.centerx - tl.get_width() // 2, badge.centery - tl.get_height() // 2))
            tx += TYPE_BADGE_W + 8

        # main sprite, switching to shiny if toggled
        sprite = self.shiny_sprite_surface if self.show_shiny else self.sprite_surface
        if sprite:
            s.blit(sprite, (WIDTH - sprite.get_width() - 20, CONTENT_TOP + 10))

        gen_lbl = FONT_TINY.render(p.generation, True, TEXT_DIM)
        s.blit(gen_lbl, (WIDTH - gen_lbl.get_width() - 24, CONTENT_TOP + 238))

        # flavor text, wrapped to 3 lines max
        if p.flavor_text:
            lines = wrap_text(f'"{p.flavor_text}"', FONT_SMALL, 480)
            fy = CONTENT_TOP + 100
            for line in lines[:3]:
                fl = FONT_SMALL.render(line, True, TEXT_MUTED)
                s.blit(fl, (30, fy))
                fy += fl.get_height() + 2

        # info tiles: height, weight, ability
        INFO_Y = CONTENT_TOP + 180
        info_items = [
            ("Height",  f"{p.height} m"),
            ("Weight",  f"{p.weight} kg"),
            ("Ability", p.abilities[0].title() if p.abilities else "none"),
        ]
        if p.hidden_ability:
            info_items.append(("Hidden", p.hidden_ability.title()))

        ix = 30
        for label, val in info_items:
            box = pygame.Rect(ix, INFO_Y, 130, 48)
            draw_rounded_rect(s, BG_SURFACE, box, 8)
            lbl = FONT_TINY.render(label.upper(), True, TEXT_DIM)
            vl  = FONT_SMALL.render(val, True, TEXT_WHITE)
            s.blit(lbl, (ix + 8, INFO_Y + 6))
            s.blit(vl,  (ix + 8, INFO_Y + 22))
            ix += 140

        # base stats section
        STATS_Y = INFO_Y + 60
        s.blit(FONT_TINY.render("BASE STATS", True, TEXT_DIM), (30, STATS_Y))
        STATS_Y += 18

        stat_order = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]
        for stat_name in stat_order:
            val = p.stats.get(stat_name, 0)
            color = STAT_COLORS.get(stat_name, TEXT_MUTED)
            label_txt = STAT_LABELS.get(stat_name, stat_name)

            s.blit(FONT_TINY.render(label_txt, True, TEXT_DIM), (30, STATS_Y + 3))
            s.blit(FONT_TINY.render(str(val), True, color), (95, STATS_Y + 3))

            bar_bg = pygame.Rect(130, STATS_Y + 4, 340, 8)
            draw_rounded_rect(s, BG_SURFACE, bar_bg, 4)

            fill_w = int(340 * min(val / STAT_MAX, 1.0))
            if fill_w > 0:
                draw_rounded_rect(s, color, pygame.Rect(130, STATS_Y + 4, fill_w, 8), 4)

            STATS_Y += 20

        s.blit(FONT_TINY.render(f"TOTAL  {p.total_stats}", True, TEXT_MUTED), (30, STATS_Y + 2))

        # evolution chain on the right side, each stage is clickable
        EVO_Y = CONTENT_TOP + 176
        evo_x = WIDTH - 240
        s.blit(FONT_TINY.render("EVOLUTIONS", True, TEXT_DIM), (evo_x, EVO_Y))
        EVO_Y += 16

        self._evo_rects = {}
        for i, evo_name in enumerate(self.evo_chain[:4]):
            is_current = evo_name == p.name
            box = pygame.Rect(evo_x, EVO_Y, 200, 72)
            draw_rounded_rect(s, (50, 30, 80) if is_current else BG_SURFACE, box, 8)
            if is_current:
                draw_rounded_rect_border(s, ACCENT, box, 2, 8)

            if evo_name in self.evo_sprites:
                s.blit(self.evo_sprites[evo_name], (evo_x + 4, EVO_Y + 4))

            en = FONT_SMALL.render(evo_name.capitalize(), True, ACCENT if is_current else TEXT_MUTED)
            s.blit(en, (evo_x + 72, EVO_Y + 10))

            cached = self.pokedex._cache.get(evo_name)
            if cached:
                s.blit(FONT_TINY.render(f"#{cached.id:03d}", True, TEXT_DIM), (evo_x + 72, EVO_Y + 30))

            self._evo_rects[evo_name] = box

            if i < len(self.evo_chain) - 1:
                s.blit(FONT_MED.render("v", True, TEXT_DIM), (evo_x + 92, EVO_Y + 74))
                EVO_Y += 82
            else:
                EVO_Y += 76

        self.btn_prev.draw(s)
        self.btn_next.draw(s)
        self.btn_shiny.active = self.show_shiny
        self.btn_shiny.draw(s)
        self.btn_fav.draw(s)

    def run(self):
        while True:
            dt = self.clock.tick(FPS)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                # search bar handles its own key events and returns "submit" on enter
                result = self.search_bar.handle_event(event)
                if result == "submit" and self.search_bar.text.strip():
                    self._load_pokemon_async(self.search_bar.text.strip(), fuzzy=True)
                    self.search_bar.text = ""

                if self.btn_find.handle_event(event) and self.search_bar.text.strip():
                    self._load_pokemon_async(self.search_bar.text.strip(), fuzzy=True)
                    self.search_bar.text = ""

                if self.btn_random.handle_event(event):
                    self._load_random()

                if self.btn_prev.handle_event(event) and self.pokemon and self.pokemon.id > 1:
                    self._load_pokemon_async(self.pokemon.id - 1)

                if self.btn_next.handle_event(event) and self.pokemon and self.pokemon.id < MAX_POKEMON_ID:
                    self._load_pokemon_async(self.pokemon.id + 1)

                if self.btn_shiny.handle_event(event):
                    self.show_shiny = not self.show_shiny

                if self.btn_fav.handle_event(event) and self.pokemon:
                    pid = self.pokemon.id
                    if pid in self.favorites:
                        self.favorites.remove(pid)
                        self.btn_fav.text = "Fave"
                        self.btn_fav.active = False
                    else:
                        self.favorites.append(pid)
                        self.btn_fav.text = "Unfave"
                        self.btn_fav.active = True

                # toggle type filter on/off by clicking the same badge twice
                for btn, t in self.type_buttons:
                    if btn.handle_event(event):
                        self.active_type_filter = "" if self.active_type_filter == t else t

                # clicking an evolution box loads that pokemon
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for evo_name, rect in self._evo_rects.items():
                        if rect.collidepoint(event.pos) and self.pokemon and evo_name != self.pokemon.name:
                            self._load_pokemon_async(evo_name)
                            break

            self.search_bar.update(dt)
            self.screen.fill(BG_DEEP)
            self.draw_header()

            if self.loading:
                self.draw_loading()
            elif self.error:
                self.draw_error()
            elif self.pokemon:
                self.draw_pokemon()

            pygame.display.flip()


if __name__ == "__main__":
    app = PokedexApp()
    app.run()

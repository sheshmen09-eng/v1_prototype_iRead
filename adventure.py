from __future__ import annotations

import datetime
import math
import os
import random
import time
import pygame

try:
    from PIL import Image, ImageFilter

    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# ---------------------------------------------------------------------------
# Paths & Configuration
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

if os.path.isdir(os.path.join(SCRIPT_DIR, "bg")) and os.path.isdir(
    os.path.join(SCRIPT_DIR, "elements")
):
    PROJECT_ROOT = SCRIPT_DIR
elif os.path.isdir(os.path.join(SCRIPT_DIR, "v1_prototype_iRead")):
    PROJECT_ROOT = os.path.join(SCRIPT_DIR, "v1_prototype_iRead")
else:
    PROJECT_ROOT = SCRIPT_DIR

BG_DIR = os.path.join(PROJECT_ROOT, "bg")
ELEMENTS_DIR = os.path.join(PROJECT_ROOT, "elements")
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
FONTS_DIR = os.path.join(PROJECT_ROOT, "fonts")

BG_PATH = os.path.join(BG_DIR, "29.png")
LINE_PATH = os.path.join(ELEMENTS_DIR, "line.png")
BACK_BUTTON_PATH = os.path.join(ELEMENTS_DIR, "back_button.png")
ENGLISH_BTN_PATH = os.path.join(ELEMENTS_DIR, "english_button.png")
TAGALOG_BTN_PATH = os.path.join(ELEMENTS_DIR, "tagalog_button.png")
STORY_PLACEHOLDER_PATH = os.path.join(ELEMENTS_DIR, "story_placeholder.png")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60

INK_COLOR = (34, 31, 29)
PAPER_CREAM = (250, 246, 236)
PARCEL_BORDER = (166, 134, 102)
STAR_GOLD = (232, 202, 112)
SPARKLE_WHITE = (255, 250, 230)
EXIT_RED = (206, 54, 46)


# ---------------------------------------------------------------------------
# Watercolor-Matching Artistic Font Loader (No Plain Default Fallback)
# ---------------------------------------------------------------------------
ARTISTIC_FONT_CANDIDATES = [
    "Segoe Script",
    "Ink Free",
    "Lucida Handwriting",
    "Bradley Hand",
    "Bradley Hand ITC",
    "Gabriola",
    "Brush Script MT",
    "Freestyle Script",
    "Pristina",
    "Rage Italic",
    "Vivaldi",
    "Kunstler Script",
    "Palatino Linotype",
    "Georgia",
    "Times New Roman",
]


def load_artistic_font(size: int) -> pygame.font.Font:
    """Load a calligraphic/handwritten/artistic font matching a watercolor aesthetic."""
    if os.path.isdir(FONTS_DIR):
        for fname in sorted(os.listdir(FONTS_DIR)):
            if fname.lower().endswith((".ttf", ".otf")):
                full_font_path = os.path.join(FONTS_DIR, fname)
                try:
                    return pygame.font.Font(full_font_path, size)
                except pygame.error:
                    pass

    available_map = {name.lower(): name for name in pygame.font.get_fonts()}
    for candidate in ARTISTIC_FONT_CANDIDATES:
        normalized = candidate.lower().replace(" ", "")
        if normalized in available_map:
            matched_name = available_map[normalized]
            use_italic = (
                "script" not in normalized and "handwriting" not in normalized
            )
            font = pygame.font.SysFont(matched_name, size, italic=use_italic)
            if font is not None:
                return font

    fallback = pygame.font.SysFont("serif", size, italic=True)
    return fallback if fallback is not None else pygame.font.Font(None, size)


# ---------------------------------------------------------------------------
# HD Enhancement & Image Helpers
# ---------------------------------------------------------------------------
def enhance_hd_surface(
    surface: pygame.Surface, target_size: tuple[int, int]
) -> pygame.Surface:
    """Stretch an image to fit target_size without repeating, with optional HD sharpen."""
    tw, th = target_size
    if HAS_PIL:
        raw_bytes = pygame.image.tostring(surface.convert_alpha(), "RGBA")
        pil_img = Image.frombytes("RGBA", surface.get_size(), raw_bytes)
        resampling = getattr(Image, "Resampling", Image).LANCZOS
        hd_img = pil_img.resize((tw, th), resampling)
        hd_img = hd_img.filter(
            ImageFilter.UnsharpMask(radius=1.2, percent=45, threshold=3)
        )
        return pygame.image.frombuffer(
            hd_img.tobytes(), (tw, th), "RGBA"
        ).convert_alpha()

    return pygame.transform.smoothscale(surface, (tw, th))


def load_scaled_image(
    path: str,
    max_w: int | None = None,
    max_h: int | None = None,
    target_size: tuple[int, int] | None = None,
) -> pygame.Surface | None:
    if not os.path.isfile(path):
        return None
    img = pygame.image.load(path).convert_alpha()
    if target_size is not None:
        return enhance_hd_surface(img, target_size)
    if max_w is not None and max_h is not None:
        iw, ih = img.get_size()
        if iw == 0 or ih == 0:
            return img
        scale = min(max_w / iw, max_h / ih)
        new_size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
        return pygame.transform.smoothscale(img, new_size)
    return img


def log_adventure_event(message: str) -> None:
    os.makedirs(LOGS_DIR, exist_ok=True)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(DB_FILE_PATH, "a", encoding="utf-8") as f:
        f.write(f"[{now_str}] {message}\n")


# ---------------------------------------------------------------------------
# Hover Sparkle Particle System
# ---------------------------------------------------------------------------
class SparkleParticle:
    def __init__(self, x: float, y: float, rng: random.Random) -> None:
        self.x = x
        self.y = y
        angle = rng.uniform(0, 2.0 * math.pi)
        speed = rng.uniform(14.0, 42.0)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - rng.uniform(8.0, 20.0)
        self.life = 0.0
        self.max_life = rng.uniform(0.45, 0.95)
        self.size = rng.uniform(4.0, 9.0)
        self.color = STAR_GOLD if rng.random() < 0.65 else SPARKLE_WHITE

    @property
    def alive(self) -> bool:
        return self.life < self.max_life

    def update(self, dt: float) -> None:
        self.life += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.96
        self.vy *= 0.96

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        ratio = self.life / self.max_life
        twinkle = math.sin(ratio * math.pi)
        alpha = int(255 * twinkle)
        if alpha <= 5:
            return

        r = max(2.0, self.size * (0.45 + 0.75 * twinkle))
        box_dim = int(r * 3) + 4
        sp_surf = pygame.Surface((box_dim, box_dim), pygame.SRCALPHA)
        cx = box_dim // 2
        cy = box_dim // 2

        pts = [
            (cx, cy - r),
            (cx + r * 0.28, cy - r * 0.28),
            (cx + r, cy),
            (cx + r * 0.28, cy + r * 0.28),
            (cx, cy + r),
            (cx - r * 0.28, cy + r * 0.28),
            (cx - r, cy),
            (cx - r * 0.28, cy - r * 0.28),
        ]
        pygame.draw.polygon(sp_surf, (*self.color, alpha), pts)
        surface.blit(sp_surf, (int(self.x - cx), int(self.y - cy)))


# ---------------------------------------------------------------------------
# Adventure Screen Controller
# ---------------------------------------------------------------------------
class AdventureScreenApp:
    """
    Stages:
      - "SELECT_LANGUAGE": Always shown first when entering Adventure.
        Offers ENGLISH (english_button.png) and TAGALOG (tagalog_button.png).
      - "STORY_SELECT": Shows three story_placeholder.png items across the top,
        "(story place holder)" below each, and
        "(STORY PROGRESS IS DIFFERENT EVERY LANGUAGE)" centered below.
    """

    def __init__(
        self,
        existing_screen: pygame.Surface | None = None,
        existing_clock: pygame.time.Clock | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption("iRead — Adventure")

        if existing_screen is not None:
            self.screen = existing_screen
        else:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)

        self.screen_w, self.screen_h = self.screen.get_size()
        self.clock = (
            existing_clock if existing_clock is not None else pygame.time.Clock()
        )

        self.canvas = pygame.Surface((BASE_WIDTH, BASE_HEIGHT), pygame.SRCALPHA)
        self.scale = min(
            self.screen_w / BASE_WIDTH, self.screen_h / BASE_HEIGHT
        )
        self.scaled_w = max(1, int(BASE_WIDTH * self.scale))
        self.scaled_h = max(1, int(BASE_HEIGHT * self.scale))
        self.offset_x = (self.screen_w - self.scaled_w) // 2
        self.offset_y = (self.screen_h - self.scaled_h) // 2

        self.stage = "SELECT_LANGUAGE"
        self.selected_language: str | None = None
        self.coming_soon_banner: str | None = None

        self.rng = random.Random(108)
        self.sparkles: list[SparkleParticle] = []
        self.spawn_accum = 0.0
        self.hover_key: str | None = None
        self.hover_anim_t = 0.0

        # Fonts matching reference typography
        self.header_font = load_artistic_font(22)
        self.select_title_font = load_artistic_font(30)
        self.btn_label_font = load_artistic_font(22)
        self.caption_font = load_artistic_font(19)
        self.footer_font = load_artistic_font(21)
        self.notice_font = load_artistic_font(24)

        # Assets
        self.bg_surface = self._build_background()
        self._screen_background: pygame.Surface | None = None
        self.line_surf = load_scaled_image(LINE_PATH, max_w=240, max_h=34)
        self.back_btn_surf = load_scaled_image(
            BACK_BUTTON_PATH, max_w=54, max_h=54
        )
        self.english_btn_surf = load_scaled_image(
            ENGLISH_BTN_PATH, max_w=295, max_h=125
        )
        self.tagalog_btn_surf = load_scaled_image(
            TAGALOG_BTN_PATH, max_w=295, max_h=125
        )
        self.story_ph_surf = load_scaled_image(
            STORY_PLACEHOLDER_PATH, max_w=175, max_h=145
        )

        self.back_btn_rect = pygame.Rect(16, 16, 52, 52)

        self.language_items = [
            {
                "key": "english",
                "language": "English",
                "label": "ENGLISH",
                "surf": self.english_btn_surf,
                "rect": pygame.Rect(110, 265, 290, 118),
            },
            {
                "key": "tagalog",
                "language": "Tagalog",
                "label": "TAGALOG",
                "surf": self.tagalog_btn_surf,
                "rect": pygame.Rect(560, 265, 290, 118),
            },
        ]

        self.story_items = [
            {
                "key": "story_1",
                "title": "Story 1",
                "rect": pygame.Rect(115, 130, 185, 175),
                "icon_center": (207, 200),
                "caption_pos": (207, 305),
            },
            {
                "key": "story_2",
                "title": "Story 2",
                "rect": pygame.Rect(387, 130, 185, 175),
                "icon_center": (479, 200),
                "caption_pos": (479, 305),
            },
            {
                "key": "story_3",
                "title": "Story 3",
                "rect": pygame.Rect(659, 130, 185, 175),
                "icon_center": (751, 200),
                "caption_pos": (751, 305),
            },
        ]

    def _build_background(self) -> pygame.Surface:
        loaded = load_scaled_image(
            BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
        )
        if loaded is not None:
            return loaded
        surf = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        surf.fill((250, 246, 236))
        return surf

    def _to_canvas_pos(self, screen_pos: tuple[int, int]) -> tuple[int, int]:
        sx, sy = screen_pos
        lx = int((sx - self.offset_x) / self.scale)
        ly = int((sy - self.offset_y) / self.scale)
        return lx, ly

    def _go_back_to_home(self) -> None:
        log_adventure_event("Exited adventure.py -> returning to home.py.")
        home_path = os.path.join(PROJECT_ROOT, "home.py")
        if os.path.isfile(home_path):
            import home as home_screen

            home_app = home_screen.HomeScreenApp(
                existing_screen=self.screen,
                existing_clock=self.clock,
            )
            home_app.run()

    def _handle_back_button(self) -> bool:
        """Returns False to exit run loop."""
        if self.stage == "STORY_SELECT":
            self.stage = "SELECT_LANGUAGE"
            self.coming_soon_banner = None
            self.hover_key = None
            log_adventure_event(
                "Returned from Adventure story selection to language selection."
            )
            return True

        self._go_back_to_home()
        return False

    def _choose_language(self, language_name: str) -> None:
        self.selected_language = language_name
        self.stage = "STORY_SELECT"
        self.coming_soon_banner = None
        self.hover_key = None
        log_adventure_event(
            f"Selected {language_name} in adventure.py -> opened story selection."
        )

    def _draw_back_button(self) -> None:
        if self.back_btn_surf is not None:
            self.canvas.blit(
                self.back_btn_surf,
                self.back_btn_surf.get_rect(center=self.back_btn_rect.center),
            )
        else:
            cx, cy = self.back_btn_rect.center
            pygame.draw.circle(self.canvas, EXIT_RED, (cx, cy), 22, width=3)
            pygame.draw.line(
                self.canvas, EXIT_RED, (cx - 8, cy - 8), (cx + 8, cy + 8), width=3
            )
            pygame.draw.line(
                self.canvas, EXIT_RED, (cx + 8, cy - 8), (cx - 8, cy + 8), width=3
            )

    def _draw_header(self) -> None:
        cx = BASE_WIDTH // 2
        title_surf = self.header_font.render("ADVENTURE", True, INK_COLOR)
        self.canvas.blit(title_surf, title_surf.get_rect(center=(cx, 62)))

        fy = 88
        if self.line_surf is not None:
            scaled_line = pygame.transform.smoothscale(
                self.line_surf, (215, 24)
            )
            self.canvas.blit(
                scaled_line, scaled_line.get_rect(center=(cx, fy))
            )
        else:
            pygame.draw.line(
                self.canvas, INK_COLOR, (cx - 100, fy), (cx - 12, fy), width=2
            )
            pygame.draw.line(
                self.canvas, INK_COLOR, (cx + 12, fy), (cx + 100, fy), width=2
            )
            pygame.draw.polygon(
                self.canvas,
                INK_COLOR,
                [(cx, fy - 5), (cx + 5, fy), (cx, fy + 5), (cx - 5, fy)],
            )

    def _hover_transform(self, key: str) -> tuple[float, int]:
        if self.hover_key != key:
            return 1.0, 0
        pop_progress = min(1.0, self.hover_anim_t / 0.22)
        pop_eased = 1.0 - (1.0 - pop_progress) ** 3
        scale_boost = (
            1.0
            + 0.08 * pop_eased
            + 0.015 * math.sin(self.hover_anim_t * 6.0)
        )
        offset_y = int(-6 * math.sin(math.pi * pop_progress))
        return scale_boost, offset_y

    def _draw_select_language_stage(self) -> None:
        title = self.select_title_font.render(
            "SELECT LANGUAGE", True, INK_COLOR
        )
        self.canvas.blit(
            title, title.get_rect(center=(BASE_WIDTH // 2, 196))
        )

        for item in self.language_items:
            rect: pygame.Rect = item["rect"]
            scale_boost, offset_y = self._hover_transform(item["key"])
            cx, cy = rect.centerx, rect.centery + offset_y

            surf: pygame.Surface | None = item["surf"]
            if surf is not None:
                sw = max(1, int(surf.get_width() * scale_boost))
                sh = max(1, int(surf.get_height() * scale_boost))
                drawn = pygame.transform.smoothscale(surf, (sw, sh))
                self.canvas.blit(drawn, drawn.get_rect(center=(cx, cy)))
            else:
                btn_r = pygame.Rect(0, 0, int(rect.w * scale_boost), int(rect.h * scale_boost))
                btn_r.center = (cx, cy)
                pygame.draw.rect(
                    self.canvas, PAPER_CREAM, btn_r, border_radius=18
                )
                pygame.draw.rect(
                    self.canvas, PARCEL_BORDER, btn_r, width=3, border_radius=18
                )
                lbl = self.btn_label_font.render(
                    item["label"], True, INK_COLOR
                )
                self.canvas.blit(lbl, lbl.get_rect(center=(cx, cy)))

    def _draw_story_select_stage(self) -> None:
        for item in self.story_items:
            scale_boost, offset_y = self._hover_transform(item["key"])
            icx, icy = item["icon_center"]
            icy += offset_y

            if self.story_ph_surf is not None:
                sw = max(1, int(self.story_ph_surf.get_width() * scale_boost))
                sh = max(1, int(self.story_ph_surf.get_height() * scale_boost))
                drawn = pygame.transform.smoothscale(
                    self.story_ph_surf, (sw, sh)
                )
                self.canvas.blit(drawn, drawn.get_rect(center=(icx, icy)))
            else:
                book_r = pygame.Rect(
                    0, 0, int(110 * scale_boost), int(86 * scale_boost)
                )
                book_r.center = (icx, icy)
                pygame.draw.rect(
                    self.canvas, (242, 224, 188), book_r, border_radius=6
                )
                pygame.draw.rect(
                    self.canvas, INK_COLOR, book_r, width=2, border_radius=6
                )
                pygame.draw.line(
                    self.canvas,
                    INK_COLOR,
                    (book_r.centerx, book_r.top),
                    (book_r.centerx, book_r.bottom),
                    width=2,
                )

            cap_x, cap_y = item["caption_pos"]
            cap_surf = self.caption_font.render(
                "(story place holder)", True, INK_COLOR
            )
            self.canvas.blit(
                cap_surf, cap_surf.get_rect(center=(cap_x, cap_y + offset_y))
            )

        note_surf = self.footer_font.render(
            "(STORY PROGRESS IS DIFFERENT EVERY LANGUAGE)", True, INK_COLOR
        )
        self.canvas.blit(
            note_surf, note_surf.get_rect(center=(BASE_WIDTH // 2, 376))
        )

    def _emit_hover_sparkles(self, rect: pygame.Rect, dt: float) -> None:
        self.spawn_accum += dt
        interval = 0.045
        while self.spawn_accum >= interval:
            self.spawn_accum -= interval
            sx = self.rng.uniform(rect.left + 10, rect.right - 10)
            sy = self.rng.uniform(rect.top + 8, rect.bottom - 8)
            self.sparkles.append(SparkleParticle(sx, sy, self.rng))

    def _active_interactive_items(self) -> list[dict]:
        if self.stage == "SELECT_LANGUAGE":
            return self.language_items
        return self.story_items

    def update(self, dt: float) -> None:
        mouse_canvas = self._to_canvas_pos(pygame.mouse.get_pos())
        hovered: str | None = None
        hovered_rect: pygame.Rect | None = None

        for item in self._active_interactive_items():
            if item["rect"].collidepoint(mouse_canvas):
                hovered = item["key"]
                hovered_rect = item["rect"]
                break

        if hovered != self.hover_key:
            self.hover_anim_t = 0.0
        elif hovered is not None:
            self.hover_anim_t += dt
        self.hover_key = hovered

        if hovered_rect is not None:
            self._emit_hover_sparkles(hovered_rect, dt)
        else:
            self.spawn_accum = 0.0

        for sp in self.sparkles:
            sp.update(dt)
        self.sparkles = [sp for sp in self.sparkles if sp.alive]

    def render(self) -> None:
        screen_background = self._screen_background
        if screen_background is None:
            screen_background = enhance_hd_surface(
                self.bg_surface, (self.screen_w, self.screen_h)
            )
            self._screen_background = screen_background

        self.screen.blit(screen_background, (0, 0))
        self.canvas.fill((0, 0, 0, 0))

        self._draw_header()

        if self.stage == "SELECT_LANGUAGE":
            self._draw_select_language_stage()
        elif self.stage == "STORY_SELECT":
            self._draw_story_select_stage()

        for sp in self.sparkles:
            sp.draw(self.canvas)

        if self.coming_soon_banner:
            banner = pygame.Rect(240, 478, 480, 42)
            pygame.draw.rect(
                self.canvas, PAPER_CREAM, banner, border_radius=10
            )
            pygame.draw.rect(
                self.canvas, INK_COLOR, banner, width=2, border_radius=10
            )
            msg = self.notice_font.render(
                self.coming_soon_banner, True, INK_COLOR
            )
            self.canvas.blit(msg, msg.get_rect(center=banner.center))

        self._draw_back_button()

        scaled_canvas = pygame.transform.smoothscale(
            self.canvas, (self.scaled_w, self.scaled_h)
        )
        self.screen.blit(scaled_canvas, (self.offset_x, self.offset_y))
        pygame.display.flip()

    def run(self) -> None:
        last_time = time.perf_counter()
        running = True

        while running:
            now = time.perf_counter()
            dt = min(0.1, now - last_time)
            last_time = now

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    if self.coming_soon_banner is not None:
                        self.coming_soon_banner = None
                    else:
                        running = self._handle_back_button()

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)

                    if self.back_btn_rect.collidepoint(canvas_pos):
                        running = self._handle_back_button()
                        if not running:
                            break
                        continue

                    if self.stage == "SELECT_LANGUAGE":
                        for item in self.language_items:
                            if item["rect"].collidepoint(canvas_pos):
                                self._choose_language(item["language"])
                                break

                    elif self.stage == "STORY_SELECT":
                        clicked_story = False
                        for item in self.story_items:
                            if item["rect"].collidepoint(canvas_pos):
                                self.coming_soon_banner = "story coming soon…"
                                clicked_story = True
                                log_adventure_event(
                                    f"Clicked {item['title']} placeholder ({self.selected_language}) -> story coming soon…"
                                )
                                break
                        if not clicked_story and self.coming_soon_banner is not None:
                            self.coming_soon_banner = None

            self.update(dt)
            self.render()
            self.clock.tick(FPS)


if __name__ == "__main__":
    app = AdventureScreenApp()
    app.run()
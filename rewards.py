from __future__ import annotations

import datetime
import os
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

MAIN_BG_PATH = os.path.join(BG_DIR, "20.png")
CONTAINER_BG_PATH = os.path.join(BG_DIR, "23.png")
BACK_BUTTON_PATH = os.path.join(ELEMENTS_DIR, "back_button.png")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60

INK_COLOR = (34, 31, 29)
CONTAINER_CREAM = (250, 232, 212)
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


def log_reward_event(message: str) -> None:
    os.makedirs(LOGS_DIR, exist_ok=True)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(DB_FILE_PATH, "a", encoding="utf-8") as f:
        f.write(f"[{now_str}] {message}\n")


# ---------------------------------------------------------------------------
# Reward Screen Controller
# ---------------------------------------------------------------------------
class RewardScreenApp:
    """
    Rewards screen using bg/20.png as main background, bg/23.png as the central
    container panel, and elements/back_button.png to return to home.py.
    """

    def __init__(
        self,
        existing_screen: pygame.Surface | None = None,
        existing_clock: pygame.time.Clock | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption("iRead — Rewards")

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

        self.container_rect = pygame.Rect(16, 86, 928, 454)
        self.back_btn_rect = pygame.Rect(16, 16, 54, 54)

        self.msg_font = load_artistic_font(23)

        self.bg_surface = self._build_main_bg()
        self._screen_background: pygame.Surface | None = None
        self.container_surf = load_scaled_image(
            CONTAINER_BG_PATH,
            target_size=(self.container_rect.width, self.container_rect.height),
        )
        self.back_btn_surf = load_scaled_image(
            BACK_BUTTON_PATH, max_w=54, max_h=54
        )

    def _build_main_bg(self) -> pygame.Surface:
        loaded = load_scaled_image(
            MAIN_BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
        )
        if loaded is not None:
            return loaded
        surf = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        surf.fill((198, 214, 222))
        return surf

    def _to_canvas_pos(self, screen_pos: tuple[int, int]) -> tuple[int, int]:
        sx, sy = screen_pos
        lx = int((sx - self.offset_x) / self.scale)
        ly = int((sy - self.offset_y) / self.scale)
        return lx, ly

    def _go_back_to_home(self) -> None:
        log_reward_event("Exited reward.py -> returning to home.py.")
        home_path = os.path.join(PROJECT_ROOT, "home.py")
        if os.path.isfile(home_path):
            import home as home_screen

            home_app = home_screen.HomeScreenApp(
                existing_screen=self.screen,
                existing_clock=self.clock,
            )
            home_app.run()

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

    def _draw_container(self) -> None:
        r = self.container_rect
        if self.container_surf is not None:
            self.canvas.blit(self.container_surf, r.topleft)
        else:
            pygame.draw.rect(self.canvas, CONTAINER_CREAM, r)

        # Centered placeholder text matching the reference layout
        cx = r.centerx
        line1 = self.msg_font.render(
            "(missions and rewards will appear here)", True, INK_COLOR
        )
        line2 = self.msg_font.render(
            "(each missions are available for each language)", True, INK_COLOR
        )
        self.canvas.blit(line1, line1.get_rect(center=(cx, r.y + 132)))
        self.canvas.blit(line2, line2.get_rect(center=(cx, r.y + 168)))

    def render(self) -> None:
        screen_background = self._screen_background
        if screen_background is None:
            screen_background = enhance_hd_surface(
                self.bg_surface, (self.screen_w, self.screen_h)
            )
            self._screen_background = screen_background

        self.screen.blit(screen_background, (0, 0))
        self.canvas.fill((0, 0, 0, 0))

        self._draw_container()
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
            _ = dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._go_back_to_home()
                    running = False
                    break

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)
                    if self.back_btn_rect.collidepoint(canvas_pos):
                        self._go_back_to_home()
                        running = False
                        break

            self.render()
            self.clock.tick(FPS)


if __name__ == "__main__":
    app = RewardScreenApp()
    app.run()
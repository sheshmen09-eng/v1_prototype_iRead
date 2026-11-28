from __future__ import annotations

import datetime
import math
import os
import random
import time
import pygame

import opening as opening_screen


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

BG_PATH = os.path.join(PROJECT_ROOT, "bg", "20.png")
ELEMENTS_DIR = os.path.join(PROJECT_ROOT, "elements")
BOOK_LOADING_PATH = os.path.join(ELEMENTS_DIR, "book_loading.png")
LOGO_PATH = os.path.join(ELEMENTS_DIR, "logo.png")
BACK_BUTTON_PATH = os.path.join(ELEMENTS_DIR, "back_button.png")

LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")
FONTS_DIR = os.path.join(PROJECT_ROOT, "fonts")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60
DEFAULT_LOADING_TIME = 4.0  # seconds

INK_COLOR = (34, 31, 29)
INK_LIGHT = (70, 65, 60)
PAPER_HIGHLIGHT = (248, 244, 235)
STAR_GOLD = (224, 198, 122)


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
# First-Run Logs Inspection & Notepad Local Database
# ---------------------------------------------------------------------------
def inspect_logs_and_init_db() -> tuple[bool, list[str]]:
    """
    Initialize a fresh database unless a completed player profile exists.
    Returns (is_first_run, status_lines).
    """
    os.makedirs(LOGS_DIR, exist_ok=True)
    existing_files = [
        f
        for f in os.listdir(LOGS_DIR)
        if os.path.isfile(os.path.join(LOGS_DIR, f))
    ]
    database_exists = os.path.isfile(DB_FILE_PATH)
    is_first_run = not opening_screen.has_completed_player_profile()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if is_first_run:
        initial_content = (
            "============================================================\n"
            "iREAD LOCAL PROGRESS DATABASE (NOTEPAD FORMAT)\n"
            "============================================================\n"
            f"Created On        : {now_str}\n"
            "First Run         : YES (No prior log files detected)\n"
            "Default Character : Unselected\n"
            "Player Name       : None\n"
            "Current Stage     : OPENING_PROLOGUE\n"
            "Completed Story   : None\n"
            "Last Checkpoint   : Initialization Complete\n"
            "Notes             : Expandable fields for future progress updates.\n"
            "------------------------------------------------------------\n"
            "ACTIVITY LOG\n"
            "------------------------------------------------------------\n"
            f"[{now_str}] First launch detected. Created progress_db.txt.\n"
        )
        with open(DB_FILE_PATH, "w", encoding="utf-8") as db_file:
            db_file.write(initial_content)
        if database_exists:
            status_lines = [
                "Incomplete player profile discarded.",
                "Started a fresh profile setup.",
            ]
        else:
            status_lines = [
                "No completed player profile found.",
                "Created local Notepad database: logs/progress_db.txt",
            ]
    else:
        entry = (
            f"[{now_str}] System launched. Existing log files found: "
            f"{', '.join(existing_files)}\n"
        )
        with open(DB_FILE_PATH, "a", encoding="utf-8") as db_file:
            db_file.write(entry)
        status_lines = [
            f"Found {len(existing_files)} file(s) in /logs.",
            "Appended session entry to logs/progress_db.txt",
        ]

    return is_first_run, status_lines


# ---------------------------------------------------------------------------
# Image Helpers
# ---------------------------------------------------------------------------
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
        return pygame.transform.smoothscale(img, target_size)
    if max_w is not None and max_h is not None:
        iw, ih = img.get_size()
        if iw == 0 or ih == 0:
            return img
        scale = min(max_w / iw, max_h / ih)
        new_size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
        return pygame.transform.smoothscale(img, new_size)
    return img


def draw_star(
    surface: pygame.Surface,
    cx: float,
    cy: float,
    outer_r: float,
    inner_r: float,
    fill_color: tuple[int, int, int],
    border_color: tuple[int, int, int] = INK_COLOR,
    angle_deg: float = -18.0,
) -> None:
    points = []
    for i in range(10):
        angle = math.radians(angle_deg + i * 36.0)
        radius = outer_r if i % 2 == 0 else inner_r
        px = cx + math.cos(angle) * radius
        py = cy + math.sin(angle) * radius
        points.append((px, py))
    pygame.draw.polygon(surface, fill_color, points)
    pygame.draw.polygon(surface, border_color, points, width=2)


# ---------------------------------------------------------------------------
# Watercolor Loading Bar Renderer
# ---------------------------------------------------------------------------
class WatercolorLoadingBar:
    """
    Mimics the hand-sketched watercolor bar from the reference:
    - Thin dark-ink border
    - Diagonal hand-drawn hatch strokes inside the filled portion
    - Small 5-point star accent anchored on the right edge
    """

    def __init__(self, rect: pygame.Rect) -> None:
        self.rect = rect
        rng = random.Random(2026)
        self.hatch_offsets = [
            (rng.uniform(-1.5, 1.5), rng.uniform(-1.2, 1.2))
            for _ in range(90)
        ]

    def draw(self, surface: pygame.Surface, progress: float) -> None:
        clamped = max(0.0, min(1.0, progress))
        r = self.rect

        wash_surf = pygame.Surface((r.w + 24, r.h + 24), pygame.SRCALPHA)
        pygame.draw.rect(
            wash_surf,
            (*PAPER_HIGHLIGHT, 110),
            pygame.Rect(12, 12, r.w, r.h),
            border_radius=4,
        )
        surface.blit(wash_surf, (r.x - 12, r.y - 12))

        pygame.draw.rect(surface, INK_COLOR, r, width=2, border_radius=3)

        fill_width = int(r.w * clamped)
        if fill_width > 2:
            fill_clip = pygame.Rect(
                r.x + 2, r.y + 2, max(0, fill_width - 3), r.h - 4
            )
            prev_clip = surface.get_clip()
            surface.set_clip(fill_clip)

            step = 6
            idx = 0
            start_x = r.x - r.h
            end_x = r.x + fill_width + r.h
            for x in range(start_x, end_x, step):
                jx, jy = self.hatch_offsets[idx % len(self.hatch_offsets)]
                idx += 1
                p1 = (x + jx, r.bottom - 2 + jy)
                p2 = (x + r.h * 0.85 + jx, r.top + 2 - jy)
                pygame.draw.line(surface, INK_COLOR, p1, p2, width=2)

            surface.set_clip(prev_clip)

        draw_star(
            surface,
            cx=r.right + 2,
            cy=r.top + 1,
            outer_r=15,
            inner_r=6.5,
            fill_color=STAR_GOLD,
            border_color=INK_COLOR,
            angle_deg=-15.0,
        )


# ---------------------------------------------------------------------------
# Main Application Controller
# ---------------------------------------------------------------------------
class LoadingScreenApp:
    def __init__(self, loading_time: float = DEFAULT_LOADING_TIME) -> None:
        pygame.init()
        pygame.display.set_caption("iRead — Loading Screen")
        self.screen = pygame.display.set_mode(
            (0, 0), pygame.FULLSCREEN
        )
        self.screen_w, self.screen_h = self.screen.get_size()
        self.clock = pygame.time.Clock()

        self.canvas = pygame.Surface((BASE_WIDTH, BASE_HEIGHT), pygame.SRCALPHA)
        self.scale = min(
            self.screen_w / BASE_WIDTH, self.screen_h / BASE_HEIGHT
        )
        self.scaled_w = max(1, int(BASE_WIDTH * self.scale))
        self.scaled_h = max(1, int(BASE_HEIGHT * self.scale))
        self.offset_x = (self.screen_w - self.scaled_w) // 2
        self.offset_y = (self.screen_h - self.scaled_h) // 2

        self.loading_time = max(0.5, float(loading_time))
        self.state = "LOADING"  # "LOADING" -> "READY"
        self.elapsed = 0.0
        self.progress = 0.0
        self.db_checked = False
        self.is_first_run = True
        self.status_messages: list[str] = []
        self.tap_pulse_t = 0.0

        self.loading_font = load_artistic_font(34)
        self.status_font = load_artistic_font(17)
        self.tap_font = load_artistic_font(28)

        self.bg_surface = self._build_background()
        self.book_surface = load_scaled_image(
            BOOK_LOADING_PATH, max_w=360, max_h=240
        )
        self.logo_surface = load_scaled_image(
            LOGO_PATH, max_w=380, max_h=170
        )
        self.back_btn_surface = load_scaled_image(
            BACK_BUTTON_PATH, max_w=66, max_h=66
        )

        bar_w = 340
        bar_h = 22
        bar_x = (BASE_WIDTH - bar_w) // 2
        bar_y = 395
        self.loading_bar = WatercolorLoadingBar(
            pygame.Rect(bar_x, bar_y, bar_w, bar_h)
        )

        self.back_btn_rect = pygame.Rect(16, 16, 66, 66)

    def _to_canvas_pos(self, screen_pos: tuple[int, int]) -> tuple[int, int]:
        sx, sy = screen_pos
        lx = int((sx - self.offset_x) / self.scale)
        ly = int((sy - self.offset_y) / self.scale)
        return lx, ly

    def _build_background(self) -> pygame.Surface:
        loaded = load_scaled_image(
            BG_PATH, target_size=(self.screen_w, self.screen_h)
        )
        if loaded is not None:
            return loaded

        surf = pygame.Surface((self.screen_w, self.screen_h))
        surf.fill((198, 214, 222))
        return surf

    def _run_startup_resource_check(self) -> None:
        """Execute logs folder check and create Notepad database on first run."""
        if self.db_checked:
            return
        self.db_checked = True
        self.is_first_run, messages = inspect_logs_and_init_db()
        self.status_messages = messages

    def update(self, dt: float) -> None:
        if self.state == "LOADING":
            self.elapsed += dt
            self.progress = min(1.0, self.elapsed / self.loading_time)

            if self.progress >= 0.05 and not self.db_checked:
                self._run_startup_resource_check()

            if self.progress >= 1.0:
                if not self.db_checked:
                    self._run_startup_resource_check()
                self.state = "READY"
        elif self.state == "READY":
            self.tap_pulse_t += dt

    def _draw_book(self) -> None:
        cx = BASE_WIDTH // 2
        cy = 205
        if self.book_surface is not None:
            rect = self.book_surface.get_rect(center=(cx, cy))
            self.canvas.blit(self.book_surface, rect)
        else:
            placeholder = pygame.Rect(cx - 120, cy - 70, 240, 140)
            pygame.draw.rect(
                self.canvas, PAPER_HIGHLIGHT, placeholder, border_radius=8
            )
            pygame.draw.rect(
                self.canvas, INK_COLOR, placeholder, width=2, border_radius=8
            )
            pygame.draw.line(
                self.canvas, INK_COLOR, (cx, cy - 70), (cx, cy + 70), width=2
            )

    def _draw_logo_and_feather(self) -> None:
        cx = BASE_WIDTH // 2
        cy = 345
        if self.logo_surface is not None:
            rect = self.logo_surface.get_rect(center=(cx, cy))
            self.canvas.blit(self.logo_surface, rect)
        else:
            title_surf = self.loading_font.render("iRead", True, INK_COLOR)
            title_rect = title_surf.get_rect(center=(cx, cy))
            self.canvas.blit(title_surf, title_rect)

    def _draw_back_button(self) -> None:
        if self.back_btn_surface is not None:
            rect = self.back_btn_surface.get_rect(
                center=self.back_btn_rect.center
            )
            self.canvas.blit(self.back_btn_surface, rect)
        else:
            pygame.draw.circle(
                self.canvas,
                (195, 62, 54),
                self.back_btn_rect.center,
                27,
                width=3,
            )
            x1, y1 = self.back_btn_rect.center
            pygame.draw.line(
                self.canvas,
                (195, 62, 54),
                (x1 - 10, y1 - 10),
                (x1 + 10, y1 + 10),
                width=3,
            )
            pygame.draw.line(
                self.canvas,
                (195, 62, 54),
                (x1 + 10, y1 - 10),
                (x1 - 10, y1 + 10),
                width=3,
            )

    def _draw_loading_screen(self) -> None:
        self._draw_book()

        label_surf = self.loading_font.render("Loading...", True, INK_COLOR)
        label_rect = label_surf.get_rect(
            center=(BASE_WIDTH // 2, self.loading_bar.rect.top - 34)
        )
        self.canvas.blit(label_surf, label_rect)

        self.loading_bar.draw(self.canvas, self.progress)

    def _draw_ready_screen(self) -> None:
        self._draw_back_button()
        self._draw_book()
        self._draw_logo_and_feather()

        alpha = int(175 + 80 * math.sin(self.tap_pulse_t * 3.5))
        tap_surf = self.tap_font.render("Tap to Start", True, INK_COLOR)
        tap_surf.set_alpha(max(90, min(255, alpha)))
        tap_rect = tap_surf.get_rect(center=(BASE_WIDTH // 2, 458))
        self.canvas.blit(tap_surf, tap_rect)

    def _launch_opening_sequence(self) -> None:
        """Record transition in progress_db.txt and hand over to opening.py."""
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(DB_FILE_PATH, "a", encoding="utf-8") as db_file:
            db_file.write(
                f"[{now_str}] User tapped to start. Launching opening.py "
                f"(is_first_run={self.is_first_run}).\n"
            )

        opening_app = opening_screen.OpeningScreenApp(
            is_first_run=self.is_first_run,
            existing_screen=self.screen,
            existing_clock=self.clock,
        )
        opening_app.run()

    def render(self) -> None:
        self.screen.blit(self.bg_surface, (0, 0))
        self.canvas.fill((0, 0, 0, 0))

        if self.state == "LOADING":
            self._draw_loading_screen()
        elif self.state == "READY":
            self._draw_ready_screen()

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

                elif (
                    event.type == pygame.KEYDOWN
                    and event.key == pygame.K_ESCAPE
                ):
                    running = False

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)

                    if self.state == "READY" and self.back_btn_rect.collidepoint(
                        canvas_pos
                    ):
                        running = False

                    elif self.state == "READY":
                        self._launch_opening_sequence()
                        running = False

            self.update(dt)
            self.render()
            self.clock.tick(FPS)

        pygame.quit()


if __name__ == "__main__":
    app = LoadingScreenApp(loading_time=DEFAULT_LOADING_TIME)
    app.run()
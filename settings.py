from __future__ import annotations

import datetime
import os
import re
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

BOOK_BG_PATH = os.path.join(BG_DIR, "22.png")
LINE_PATH = os.path.join(ELEMENTS_DIR, "line.png")
BACK_BUTTON_PATH = os.path.join(ELEMENTS_DIR, "back_button.png")
PAINTBRUSH_PATH = os.path.join(ELEMENTS_DIR, "paintbrush.png")
FLOWER_BOX_PATH = os.path.join(ELEMENTS_DIR, "flower_box.png")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60

INK_COLOR = (34, 31, 29)
ACTIVE_TAB_COLOR = (206, 98, 62)
WATERCOLOR_BLUE = (152, 194, 224)
WATERCOLOR_PEACH = (244, 198, 178)
KNOB_SLATE = (74, 82, 88)
TOGGLE_TRACK_OFF = (92, 102, 112)
TOGGLE_TRACK_ON = (196, 128, 86)
PAPER_CREAM = (248, 244, 236)
HOVER_WASH = (236, 228, 214)

DEFAULT_SETTINGS: dict[str, str | int | bool] = {
    "music": 62,
    "voice": 62,
    "effects": 62,
    "reading_language": "English",
    "quiz_language": "English",
    "guidance_mode": False,
    "app_lock": "off",
    "limit_screen_time": "off",
    "screen_time_report": "off",
}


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


def load_element_image(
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


# ---------------------------------------------------------------------------
# Notepad Database Persistence for Settings
# ---------------------------------------------------------------------------
def _clamp_vol(val: str | int) -> int:
    try:
        return max(0, min(100, int(val)))
    except (ValueError, TypeError):
        return 62


def _norm_lang(val: str) -> str:
    cleaned = val.strip().lower()
    return "Tagalog" if cleaned == "tagalog" else "English"


def _norm_on_off(val: str) -> str:
    return "on" if val.strip().lower() == "on" else "off"


def load_settings_from_db() -> dict[str, str | int | bool]:
    """Load persisted settings from logs/progress_db.txt, falling back to defaults."""
    state: dict[str, str | int | bool] = dict(DEFAULT_SETTINGS)
    if not os.path.isfile(DB_FILE_PATH):
        return state

    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    patterns: dict[str, str] = {
        "music": r"^Setting Music\s*:\s*(.+)$",
        "voice": r"^Setting Voice\s*:\s*(.+)$",
        "effects": r"^Setting Effects\s*:\s*(.+)$",
        "reading_language": r"^Setting Reading Language\s*:\s*(.+)$",
        "quiz_language": r"^Setting Quiz Language\s*:\s*(.+)$",
        "guidance_mode": r"^Setting Guidance Mode\s*:\s*(.+)$",
        "app_lock": r"^Setting App Lock\s*:\s*(.+)$",
        "limit_screen_time": r"^Setting Limit Screen Time\s*:\s*(.+)$",
        "screen_time_report": r"^Setting Screen Time Report\s*:\s*(.+)$",
    }

    for key, pat in patterns.items():
        m = re.search(pat, content, re.M)
        if not m:
            continue
        raw = m.group(1).strip()
        if key in ("music", "voice", "effects"):
            state[key] = _clamp_vol(raw)
        elif key in ("reading_language", "quiz_language"):
            state[key] = _norm_lang(raw)
        elif key == "guidance_mode":
            state[key] = raw.lower() in ("on", "true", "yes", "1")
        else:
            state[key] = _norm_on_off(raw)

    return state


def save_settings_to_db(
    settings_state: dict[str, str | int | bool],
    log_note: str | None = None,
) -> None:
    """Automatically save all settings into logs/progress_db.txt."""
    os.makedirs(LOGS_DIR, exist_ok=True)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(DB_FILE_PATH):
        header = (
            "============================================================\n"
            "iREAD LOCAL PROGRESS DATABASE (NOTEPAD FORMAT)\n"
            "============================================================\n"
            f"Created On        : {now_str}\n"
            "First Run         : NO\n"
            "Default Character : Unselected\n"
            "Player Name       : None\n"
            "Current Stage     : SETTINGS\n"
            "Completed Story   : None\n"
            "Last Checkpoint   : Settings Updated\n"
            "Notes             : Expandable fields for future progress updates.\n"
            "------------------------------------------------------------\n"
            "ACTIVITY LOG\n"
            "------------------------------------------------------------\n"
        )
        with open(DB_FILE_PATH, "w", encoding="utf-8") as f:
            f.write(header)

    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    guidance_str = "on" if bool(settings_state.get("guidance_mode")) else "off"
    kv_updates: list[tuple[str, str]] = [
        ("Setting Music", f"{_clamp_vol(settings_state.get('music', 62))}"),
        ("Setting Voice", f"{_clamp_vol(settings_state.get('voice', 62))}"),
        ("Setting Effects", f"{_clamp_vol(settings_state.get('effects', 62))}"),
        (
            "Setting Reading Language",
            _norm_lang(str(settings_state.get("reading_language", "English"))),
        ),
        (
            "Setting Quiz Language",
            _norm_lang(str(settings_state.get("quiz_language", "English"))),
        ),
        ("Setting Guidance Mode", guidance_str),
        (
            "Setting App Lock",
            _norm_on_off(str(settings_state.get("app_lock", "off"))),
        ),
        (
            "Setting Limit Screen Time",
            _norm_on_off(str(settings_state.get("limit_screen_time", "off"))),
        ),
        (
            "Setting Screen Time Report",
            _norm_on_off(str(settings_state.get("screen_time_report", "off"))),
        ),
    ]

    for label, val in kv_updates:
        line_pat = rf"^{re.escape(label)}\s*:\s*.*$"
        replacement = f"{label} : {val}"
        if re.search(line_pat, content, re.M):
            content = re.sub(line_pat, replacement, content, flags=re.M)
        else:
            if "ACTIVITY LOG" in content:
                content = content.replace(
                    "ACTIVITY LOG\n",
                    f"{replacement}\n------------------------------------------------------------\nACTIVITY LOG\n",
                    1,
                )
            else:
                content += f"\n{replacement}\n"

    if log_note:
        if "ACTIVITY LOG" not in content:
            content += "\nACTIVITY LOG\n------------------------------------------------------------\n"
        if not content.endswith("\n"):
            content += "\n"
        content += f"[{now_str}] {log_note}\n"

    with open(DB_FILE_PATH, "w", encoding="utf-8") as f:
        f.write(content)


# ---------------------------------------------------------------------------
# Watercolor Volume Knob / Slider Control
# ---------------------------------------------------------------------------
class WatercolorVolumeSlider:
    """
    Matches the reference volume bar:
    - Sky-blue left watercolor wash & peach/coral right watercolor wash
    - Dark-ink circular knob dragged along the horizontal bar
    """

    def __init__(
        self,
        key: str,
        label: str,
        label_pos: tuple[int, int],
        track_rect: pygame.Rect,
        value: int = 62,
    ) -> None:
        self.key = key
        self.label = label
        self.label_pos = label_pos
        self.track_rect = track_rect
        self.value = _clamp_vol(value)
        self.dragging = False

    @property
    def knob_x(self) -> int:
        ratio = self.value / 100.0
        return int(self.track_rect.left + ratio * self.track_rect.width)

    @property
    def knob_y(self) -> int:
        return self.track_rect.centery

    def set_from_x(self, x: int) -> None:
        clamped_x = max(self.track_rect.left, min(self.track_rect.right, x))
        ratio = (clamped_x - self.track_rect.left) / max(
            1, self.track_rect.width
        )
        self.value = int(round(ratio * 100))

    def hit_test(self, pos: tuple[int, int]) -> bool:
        knob_rect = pygame.Rect(self.knob_x - 18, self.knob_y - 18, 36, 36)
        return self.track_rect.inflate(0, 24).collidepoint(pos) or knob_rect.collidepoint(
            pos
        )

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        line_surf: pygame.Surface | None,
    ) -> None:
        lbl_surf = font.render(self.label, True, INK_COLOR)
        surface.blit(lbl_surf, self.label_pos)

        tr = self.track_rect
        kx = self.knob_x
        ky = self.knob_y

        # Left watercolor wash (blue)
        left_w = max(0, kx - tr.left)
        if left_w > 0:
            left_rect = pygame.Rect(tr.left, tr.y, left_w, tr.height)
            pygame.draw.rect(
                surface, WATERCOLOR_BLUE, left_rect, border_radius=5
            )
            if line_surf is not None:
                tinted_line = pygame.transform.smoothscale(
                    line_surf, (max(8, left_w), max(4, tr.height))
                )
                tinted_line.set_alpha(90)
                surface.blit(tinted_line, (tr.left, tr.y))

        # Right watercolor wash (peach/coral)
        right_w = max(0, tr.right - kx)
        if right_w > 0:
            right_rect = pygame.Rect(kx, tr.y, right_w, tr.height)
            pygame.draw.rect(
                surface, WATERCOLOR_PEACH, right_rect, border_radius=5
            )

        # Dark-ink circular knob with soft highlight
        pygame.draw.circle(surface, KNOB_SLATE, (kx, ky), 11)
        pygame.draw.circle(surface, INK_COLOR, (kx, ky), 11, width=2)
        pygame.draw.circle(surface, (165, 175, 182), (kx - 3, ky - 3), 3)


# ---------------------------------------------------------------------------
# Styled Dropdown Box Built Around flower_box.png
# ---------------------------------------------------------------------------
class FlowerDropdownBox:
    """
    Uses flower_box.png as a theme-matched dropdown box containing
    "English" (default) and "Tagalog".
    """

    OPTIONS = ("English", "Tagalog")

    def __init__(
        self,
        key: str,
        box_rect: pygame.Rect,
        flower_surf: pygame.Surface | None,
        selected: str = "English",
    ) -> None:
        self.key = key
        self.box_rect = box_rect
        self.flower_surf = flower_surf
        self.selected = _norm_lang(selected)
        self.is_open = False

    def option_rects(self) -> list[tuple[str, pygame.Rect]]:
        rects: list[tuple[str, pygame.Rect]] = []
        drop_x = self.box_rect.x + 86
        drop_w = max(130, self.box_rect.width - 96)
        item_h = 34
        start_y = self.box_rect.bottom + 2
        for idx, opt in enumerate(self.OPTIONS):
            r = pygame.Rect(drop_x, start_y + idx * item_h, drop_w, item_h)
            rects.append((opt, r))
        return rects

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        hover_pos: tuple[int, int] | None = None,
    ) -> None:
        if self.flower_surf is not None:
            f_surf = pygame.transform.smoothscale(
                self.flower_surf, (self.box_rect.width, self.box_rect.height)
            )
            surface.blit(f_surf, self.box_rect.topleft)
        else:
            pygame.draw.rect(
                surface, PAPER_CREAM, self.box_rect, border_radius=6
            )
            pygame.draw.rect(
                surface, INK_COLOR, self.box_rect, width=2, border_radius=6
            )

        # Selected value centered in the right portion of flower_box
        val_area = pygame.Rect(
            self.box_rect.x + 92,
            self.box_rect.y,
            max(80, self.box_rect.width - 118),
            self.box_rect.height,
        )
        val_surf = font.render(self.selected, True, INK_COLOR)
        surface.blit(val_surf, val_surf.get_rect(center=val_area.center))

        # Small hand-inked dropdown chevron on the right edge
        chev_x = self.box_rect.right - 16
        chev_y = self.box_rect.centery
        if self.is_open:
            pts = [
                (chev_x - 5, chev_y + 3),
                (chev_x + 5, chev_y + 3),
                (chev_x, chev_y - 4),
            ]
        else:
            pts = [
                (chev_x - 5, chev_y - 3),
                (chev_x + 5, chev_y - 3),
                (chev_x, chev_y + 4),
            ]
        pygame.draw.polygon(surface, INK_COLOR, pts)

        if self.is_open:
            for opt, r in self.option_rects():
                is_hov = hover_pos is not None and r.collidepoint(hover_pos)
                bg_col = HOVER_WASH if is_hov else PAPER_CREAM
                pygame.draw.rect(surface, bg_col, r, border_radius=4)
                pygame.draw.rect(surface, INK_COLOR, r, width=2, border_radius=4)
                opt_surf = font.render(opt, True, INK_COLOR)
                surface.blit(opt_surf, opt_surf.get_rect(center=r.center))


# ---------------------------------------------------------------------------
# Main Settings Screen Controller
# ---------------------------------------------------------------------------
class SettingScreenApp:
    """
    Settings book screen matching bg/22.png, line.png, back_button.png,
    paintbrush.png, and flower_box.png.
    - Opens on 'General' tab by default.
    - All options act as visual/state placeholders and auto-save to progress_db.txt.
    """

    TABS = ("General", "Language", "Guidance Mode")

    def __init__(
        self,
        existing_screen: pygame.Surface | None = None,
        existing_clock: pygame.time.Clock | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption("iRead — Settings")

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

        self.settings_state = load_settings_from_db()
        self.active_tab = "General"

        # Fonts matching watercolor/ink aesthetic
        self.title_font = load_artistic_font(22)
        self.tab_font = load_artistic_font(27)
        self.section_font = load_artistic_font(27)
        self.label_font = load_artistic_font(25)
        self.value_font = load_artistic_font(24)

        # Assets
        self.book_bg = self._load_book_bg()
        self._screen_background: pygame.Surface | None = None
        self.line_surf = load_element_image(LINE_PATH, max_w=240, max_h=36)
        self.back_btn_surf = load_element_image(
            BACK_BUTTON_PATH, max_w=66, max_h=66
        )
        brush_surf = load_element_image(
            PAINTBRUSH_PATH, max_w=135, max_h=135
        )
        self.brush_surf = (
            pygame.transform.rotozoom(brush_surf, -9, 1.0)
            if brush_surf is not None
            else None
        )
        self.flower_box_surf = load_element_image(
            FLOWER_BOX_PATH, max_w=265, max_h=92
        )

        # Top-left back button
        self.back_btn_rect = pygame.Rect(16, 16, 66, 66)

        # Left-page tab hitboxes
        self.tab_rects: dict[str, pygame.Rect] = {
            "General": pygame.Rect(150, 152, 160, 48),
            "Language": pygame.Rect(145, 242, 175, 48),
            "Guidance Mode": pygame.Rect(112, 332, 235, 48),
        }

        # General tab volume sliders
        self.sliders: list[WatercolorVolumeSlider] = [
            WatercolorVolumeSlider(
                "music",
                "Music",
                (565, 118),
                pygame.Rect(565, 172, 310, 10),
                value=_clamp_vol(self.settings_state["music"]),
            ),
            WatercolorVolumeSlider(
                "voice",
                "Voice",
                (565, 232),
                pygame.Rect(565, 286, 310, 10),
                value=_clamp_vol(self.settings_state["voice"]),
            ),
            WatercolorVolumeSlider(
                "effects",
                "Effects",
                (565, 348),
                pygame.Rect(565, 402, 310, 10),
                value=_clamp_vol(self.settings_state["effects"]),
            ),
        ]

        # Language tab dropdowns (using flower_box.png)
        self.reading_dropdown = FlowerDropdownBox(
            "reading_language",
            pygame.Rect(645, 185, 240, 82),
            self.flower_box_surf,
            selected=str(self.settings_state["reading_language"]),
        )
        self.quiz_dropdown = FlowerDropdownBox(
            "quiz_language",
            pygame.Rect(645, 338, 240, 82),
            self.flower_box_surf,
            selected=str(self.settings_state["quiz_language"]),
        )

        # Guidance Mode toggle switch & sub-setting boxes
        self.guidance_toggle_rect = pygame.Rect(835, 68, 56, 28)
        self.guidance_sub_rects: dict[str, pygame.Rect] = {
            "app_lock": pygame.Rect(645, 198, 235, 76),
            "limit_screen_time": pygame.Rect(645, 312, 235, 76),
            "screen_time_report": pygame.Rect(645, 426, 235, 76),
        }

        # Persist initial default/loaded values so DB always stays in sync
        save_settings_to_db(self.settings_state)

    def _load_book_bg(self) -> pygame.Surface:
        loaded = load_element_image(
            BOOK_BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
        )
        if loaded is not None:
            return loaded
        surf = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        surf.fill((242, 237, 227))
        return surf

    def _to_canvas_pos(self, screen_pos: tuple[int, int]) -> tuple[int, int]:
        sx, sy = screen_pos
        lx = int((sx - self.offset_x) / self.scale)
        ly = int((sy - self.offset_y) / self.scale)
        return lx, ly

    def _go_back_to_home(self) -> None:
        save_settings_to_db(
            self.settings_state,
            log_note="Exited settings back to home.py.",
        )
        home_path = os.path.join(PROJECT_ROOT, "home.py")
        if os.path.isfile(home_path):
            import home as home_screen

            home_app = home_screen.HomeScreenApp(
                existing_screen=self.screen,
                existing_clock=self.clock,
            )
            home_app.run()

    def _draw_flourish_divider(self, center_pos: tuple[int, int], width: int = 210) -> None:
        cx, cy = center_pos
        if self.line_surf is not None:
            scaled_line = pygame.transform.smoothscale(
                self.line_surf, (width, 26)
            )
            self.canvas.blit(
                scaled_line, scaled_line.get_rect(center=(cx, cy))
            )
            return

        half = width // 2
        pygame.draw.line(
            self.canvas, INK_COLOR, (cx - half, cy), (cx - 14, cy), width=2
        )
        pygame.draw.line(
            self.canvas, INK_COLOR, (cx + 14, cy), (cx + half, cy), width=2
        )
        pygame.draw.circle(self.canvas, INK_COLOR, (cx - half - 4, cy), 3)
        pygame.draw.circle(self.canvas, INK_COLOR, (cx + half + 4, cy), 3)
        diamond = [(cx, cy - 6), (cx + 6, cy), (cx, cy + 6), (cx - 6, cy)]
        pygame.draw.polygon(self.canvas, INK_COLOR, diamond)

    def _draw_left_page(self) -> None:
        # Back button top-left
        if self.back_btn_surf is not None:
            self.canvas.blit(
                self.back_btn_surf,
                self.back_btn_surf.get_rect(center=self.back_btn_rect.center),
            )
        else:
            pygame.draw.circle(
                self.canvas, (206, 54, 46), self.back_btn_rect.center, 27, width=3
            )

        # SETTINGS title + flourish
        title_surf = self.title_font.render("SETTINGS", True, INK_COLOR)
        self.canvas.blit(title_surf, title_surf.get_rect(center=(232, 62)))
        self._draw_flourish_divider((232, 92), width=205)

        # Tab labels + paintbrush on active tab
        for tab_name in self.TABS:
            t_rect = self.tab_rects[tab_name]
            is_active = self.active_tab == tab_name
            color = ACTIVE_TAB_COLOR if is_active else INK_COLOR
            lbl = self.tab_font.render(tab_name, True, color)
            lbl_pos = lbl.get_rect(center=t_rect.center)
            self.canvas.blit(lbl, lbl_pos)

            if is_active:
                brush_anchor = (lbl_pos.right + 38, lbl_pos.centery + 8)
                if self.brush_surf is not None:
                    self.canvas.blit(
                        self.brush_surf,
                        self.brush_surf.get_rect(center=brush_anchor),
                    )
                else:
                    bx, by = brush_anchor
                    pygame.draw.line(
                        self.canvas,
                        (214, 152, 74),
                        (bx - 65, by + 65),
                        (bx + 65, by - 65),
                        width=12,
                    )
                    pygame.draw.circle(
                        self.canvas, (132, 68, 52), (bx + 69, by - 69), 16
                    )

    def _draw_general_tab(self) -> None:
        for sl in self.sliders:
            sl.draw(self.canvas, self.section_font, self.line_surf)

    def _draw_language_tab(
        self, hover_pos: tuple[int, int] | None = None
    ) -> None:
        hdr = self.section_font.render("Default language", True, INK_COLOR)
        self.canvas.blit(hdr, (545, 82))

        read_lbl = self.label_font.render("For reading", True, INK_COLOR)
        self.canvas.blit(read_lbl, (585, 145))

        quiz_lbl = self.label_font.render("For quizzes", True, INK_COLOR)
        self.canvas.blit(quiz_lbl, (585, 298))

        # Draw closed boxes first, then any open dropdown menu on top
        closed_first = (
            [self.reading_dropdown, self.quiz_dropdown]
            if not self.reading_dropdown.is_open and not self.quiz_dropdown.is_open
            else [
                d for d in (self.reading_dropdown, self.quiz_dropdown) if not d.is_open
            ]
        )
        for dd in closed_first:
            dd.draw(self.canvas, self.value_font, hover_pos=hover_pos)

        for dd in (self.reading_dropdown, self.quiz_dropdown):
            if dd.is_open:
                dd.draw(self.canvas, self.value_font, hover_pos=hover_pos)

    def _draw_guidance_tab(self) -> None:
        is_on = bool(self.settings_state.get("guidance_mode", False))

        q_surf = self.section_font.render(
            "Enable Guidance Mode?", True, INK_COLOR
        )
        self.canvas.blit(q_surf, (525, 66))

        # Pill toggle switch matching reference
        tr = self.guidance_toggle_rect
        track_col = TOGGLE_TRACK_ON if is_on else TOGGLE_TRACK_OFF
        pygame.draw.rect(self.canvas, track_col, tr, border_radius=tr.height // 2)
        pygame.draw.rect(
            self.canvas, INK_COLOR, tr, width=2, border_radius=tr.height // 2
        )
        thumb_r = (tr.height // 2) - 3
        thumb_x = (tr.right - tr.height // 2) if is_on else (tr.left + tr.height // 2)
        pygame.draw.circle(self.canvas, PAPER_CREAM, (thumb_x, tr.centery), thumb_r)
        pygame.draw.circle(
            self.canvas, INK_COLOR, (thumb_x, tr.centery), thumb_r, width=2
        )

        # Only show guidance sub-settings when Guidance Mode is ON
        if not is_on:
            return

        self._draw_flourish_divider((705, 128), width=230)

        items = [
            ("App lock", "app_lock", 156),
            ("Limit screen time", "limit_screen_time", 270),
            ("Screen Time Report", "screen_time_report", 384),
        ]

        for title_text, state_key, lbl_y in items:
            lbl = self.label_font.render(title_text, True, INK_COLOR)
            self.canvas.blit(lbl, (530, lbl_y))

            box_rect = self.guidance_sub_rects[state_key]
            if self.flower_box_surf is not None:
                f_surf = pygame.transform.smoothscale(
                    self.flower_box_surf, (box_rect.width, box_rect.height)
                )
                self.canvas.blit(f_surf, box_rect.topleft)
            else:
                pygame.draw.rect(
                    self.canvas, PAPER_CREAM, box_rect, border_radius=6
                )
                pygame.draw.rect(
                    self.canvas, INK_COLOR, box_rect, width=2, border_radius=6
                )

            val_text = _norm_on_off(str(self.settings_state.get(state_key, "off")))
            val_area = pygame.Rect(
                box_rect.x + 88,
                box_rect.y,
                max(70, box_rect.width - 102),
                box_rect.height,
            )
            val_surf = self.value_font.render(val_text, True, INK_COLOR)
            self.canvas.blit(val_surf, val_surf.get_rect(center=val_area.center))

    def update(self, dt: float) -> None:
        _ = dt
        mouse_pos = pygame.mouse.get_pos()
        canvas_pos = self._to_canvas_pos(mouse_pos)

        if self.active_tab == "General":
            for sl in self.sliders:
                if sl.dragging:
                    old_val = sl.value
                    sl.set_from_x(canvas_pos[0])
                    if sl.value != old_val:
                        self.settings_state[sl.key] = sl.value
                        save_settings_to_db(self.settings_state)

    def render(self) -> None:
        screen_background = self._screen_background
        if screen_background is None:
            screen_background = enhance_hd_surface(
                self.book_bg, (self.screen_w, self.screen_h)
            )
            self._screen_background = screen_background

        self.screen.blit(screen_background, (0, 0))
        self.canvas.fill((0, 0, 0, 0))

        self._draw_left_page()

        hover_pos = self._to_canvas_pos(pygame.mouse.get_pos())
        if self.active_tab == "General":
            self._draw_general_tab()
        elif self.active_tab == "Language":
            self._draw_language_tab(hover_pos=hover_pos)
        elif self.active_tab == "Guidance Mode":
            self._draw_guidance_tab()

        scaled_canvas = pygame.transform.smoothscale(
            self.canvas, (self.scaled_w, self.scaled_h)
        )
        self.screen.blit(scaled_canvas, (self.offset_x, self.offset_y))
        pygame.display.flip()

    def _handle_mouse_down(self, canvas_pos: tuple[int, int]) -> bool:
        """Returns False if the loop should exit."""
        if self.back_btn_rect.collidepoint(canvas_pos):
            self._go_back_to_home()
            return False

        # Switch tabs on left page
        for tab_name, t_rect in self.tab_rects.items():
            if t_rect.collidepoint(canvas_pos):
                self.active_tab = tab_name
                self.reading_dropdown.is_open = False
                self.quiz_dropdown.is_open = False
                save_settings_to_db(
                    self.settings_state,
                    log_note=f"Switched Settings tab to {tab_name}.",
                )
                return True

        if self.active_tab == "General":
            for sl in self.sliders:
                if sl.hit_test(canvas_pos):
                    sl.dragging = True
                    sl.set_from_x(canvas_pos[0])
                    self.settings_state[sl.key] = sl.value
                    save_settings_to_db(
                        self.settings_state,
                        log_note=f"Updated {sl.label} placeholder volume to {sl.value}%.",
                    )
                    break

        elif self.active_tab == "Language":
            # Check open dropdown options first
            for dd in (self.reading_dropdown, self.quiz_dropdown):
                if dd.is_open:
                    for opt, r in dd.option_rects():
                        if r.collidepoint(canvas_pos):
                            dd.selected = opt
                            dd.is_open = False
                            self.settings_state[dd.key] = opt
                            save_settings_to_db(
                                self.settings_state,
                                log_note=f"Updated {dd.key} to {opt}.",
                            )
                            return True

            if self.reading_dropdown.box_rect.collidepoint(canvas_pos):
                self.reading_dropdown.is_open = not self.reading_dropdown.is_open
                self.quiz_dropdown.is_open = False
            elif self.quiz_dropdown.box_rect.collidepoint(canvas_pos):
                self.quiz_dropdown.is_open = not self.quiz_dropdown.is_open
                self.reading_dropdown.is_open = False
            else:
                self.reading_dropdown.is_open = False
                self.quiz_dropdown.is_open = False

        elif self.active_tab == "Guidance Mode":
            if self.guidance_toggle_rect.inflate(16, 16).collidepoint(
                canvas_pos
            ):
                new_state = not bool(self.settings_state.get("guidance_mode", False))
                self.settings_state["guidance_mode"] = new_state
                save_settings_to_db(
                    self.settings_state,
                    log_note=f"Toggled Guidance Mode {'on' if new_state else 'off'}.",
                )
                return True

            if bool(self.settings_state.get("guidance_mode", False)):
                for state_key, box_rect in self.guidance_sub_rects.items():
                    if box_rect.collidepoint(canvas_pos):
                        current_val = _norm_on_off(
                            str(self.settings_state.get(state_key, "off"))
                        )
                        next_val = "on" if current_val == "off" else "off"
                        self.settings_state[state_key] = next_val
                        save_settings_to_db(
                            self.settings_state,
                            log_note=f"Toggled {state_key} placeholder to {next_val}.",
                        )
                        break

        return True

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
                    running = False

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)
                    running = self._handle_mouse_down(canvas_pos)

                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    for sl in self.sliders:
                        sl.dragging = False

            self.update(dt)
            self.render()
            self.clock.tick(FPS)


if __name__ == "__main__":
    app = SettingScreenApp()
    app.run()
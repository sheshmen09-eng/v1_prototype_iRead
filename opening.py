from __future__ import annotations

import datetime
import math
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
CHARACTERS_DIR = os.path.join(PROJECT_ROOT, "characters")
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
FONTS_DIR = os.path.join(PROJECT_ROOT, "fonts")

BOOK_BG_PATH = os.path.join(BG_DIR, "22.png")
BROWN_BG_PATH = os.path.join(BG_DIR, "21.png")
ARROW_PATH = os.path.join(ELEMENTS_DIR, "arrow.png")
FLOWER_BOX_PATH = os.path.join(ELEMENTS_DIR, "flower_box.png")
FRAME_GIRL_PATH = os.path.join(CHARACTERS_DIR, "frame_girl.png")
FRAME_BOY_PATH = os.path.join(CHARACTERS_DIR, "frame_boy.png")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60

INK_COLOR = (34, 31, 29)
INK_MUTED = (95, 88, 82)
CREAM_TEXT = (246, 238, 224)
STAR_GOLD = (224, 198, 122)
GLOW_GOLD = (242, 206, 102)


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
# HD Enhancement & Stretch-to-Fit Helpers
# ---------------------------------------------------------------------------
def enhance_hd_surface(
    surface: pygame.Surface, target_size: tuple[int, int]
) -> pygame.Surface:
    """
    Stretch an image to fit target_size without repeating/tiling, and apply
    a subtle detail-sharpening pass when Pillow is available.
    """
    tw, th = target_size
    if HAS_PIL:
        raw_bytes = pygame.image.tostring(surface.convert_alpha(), "RGBA")
        pil_img = Image.frombytes("RGBA", surface.get_size(), raw_bytes)
        resampling = getattr(Image, "Resampling", Image).LANCZOS
        hd_img = pil_img.resize((tw, th), resampling)
        # Mild unsharp mask to sharpen ink/watercolor edges without harsh artifacts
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
# Notepad Database Read/Update Helpers
# ---------------------------------------------------------------------------
def read_player_profile() -> dict[str, str]:
    """Return a profile only after setup has been fully completed."""
    profile = {
        "character": "Unselected",
        "name": "",
    }
    if not os.path.isfile(DB_FILE_PATH):
        return profile

    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    char_match = re.search(r"^Default Character\s*:\s*(.+)$", content, re.M)
    name_match = re.search(r"^Player Name\s*:\s*(.+)$", content, re.M)
    stage_match = re.search(r"^Current Stage\s*:\s*(.+)$", content, re.M)

    character = char_match.group(1).strip() if char_match else ""
    name = name_match.group(1).strip() if name_match else ""
    stage = stage_match.group(1).strip() if stage_match else ""

    if (
        character in ("Girl", "Boy")
        and name
        and name.lower() != "none"
        and stage == "READY_FOR_MAIN_APP"
    ):
        return {"character": character, "name": name}
    return profile


def has_completed_player_profile() -> bool:
    profile = read_player_profile()
    return profile["character"] in ("Girl", "Boy") and bool(profile["name"])


def save_player_profile(
    character: str | None = None,
    player_name: str | None = None,
    stage: str | None = None,
    log_note: str | None = None,
) -> None:
    """Update fields inside logs/progress_db.txt and append an activity log line."""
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
            "Current Stage     : OPENING_PROLOGUE\n"
            "Completed Story   : None\n"
            "Last Checkpoint   : Initialized\n"
            "Notes             : Expandable fields for future progress updates.\n"
            "------------------------------------------------------------\n"
            "ACTIVITY LOG\n"
            "------------------------------------------------------------\n"
        )
        with open(DB_FILE_PATH, "w", encoding="utf-8") as f:
            f.write(header)

    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    if character is not None:
        content = re.sub(
            r"(^Default Character\s*:\s*).*$",
            rf"\g<1>{character}",
            content,
            flags=re.M,
        )
    if player_name is not None:
        clean_name = player_name.strip() if player_name.strip() else "None"
        content = re.sub(
            r"(^Player Name\s*:\s*).*$",
            rf"\g<1>{clean_name}",
            content,
            flags=re.M,
        )
    if stage is not None:
        content = re.sub(
            r"(^Current Stage\s*:\s*).*$",
            rf"\g<1>{stage}",
            content,
            flags=re.M,
        )

    if log_note:
        if "ACTIVITY LOG" not in content:
            content += "\nACTIVITY LOG\n------------------------------------------------------------\n"
        if not content.endswith("\n"):
            content += "\n"
        content += f"[{now_str}] {log_note}\n"

    with open(DB_FILE_PATH, "w", encoding="utf-8") as f:
        f.write(content)


# ---------------------------------------------------------------------------
# Dramatic Paragraph Entry Animation Helper
# ---------------------------------------------------------------------------
class AnimatedParagraph:
    """
    Each paragraph enters one after another with a dramatic fade,
    upward float, and subtle scale settle.
    """

    def __init__(
        self,
        lines: list[str],
        font: pygame.font.Font,
        color: tuple[int, int, int],
        anchor_pos: tuple[int, int],
        align: str = "left",  # "left" or "center"
        enter_delay: float = 0.0,
        anim_duration: float = 0.84,
        drift_px: float = 18.0,
        line_spacing: int = 24,
    ) -> None:
        self.lines = lines
        self.font = font
        self.color = color
        self.anchor_pos = anchor_pos
        self.align = align
        self.enter_delay = enter_delay
        self.anim_duration = max(0.15, anim_duration)
        self.drift_px = drift_px
        self.line_spacing = line_spacing
        self.age = 0.0

    def reset(self, enter_delay: float | None = None) -> None:
        self.age = 0.0
        if enter_delay is not None:
            self.enter_delay = enter_delay

    def finish_immediately(self) -> None:
        self.age = self.enter_delay + self.anim_duration

    @property
    def is_done(self) -> bool:
        return self.age >= (self.enter_delay + self.anim_duration)

    def update(self, dt: float) -> None:
        self.age += dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.age < self.enter_delay:
            return

        raw_t = min(1.0, (self.age - self.enter_delay) / self.anim_duration)
        # Smooth cubic ease-out
        eased = 1.0 - ((1.0 - raw_t) ** 3)

        alpha = int(255 * eased)
        y_offset = self.drift_px * (1.0 - eased)
        scale = 0.96 + 0.04 * eased

        rendered_lines = [
            self.font.render(line, True, self.color) for line in self.lines
        ]
        total_h = (
            sum(s.get_height() for s in rendered_lines)
            + max(0, len(rendered_lines) - 1)
            * (self.line_spacing - rendered_lines[0].get_height())
            if rendered_lines
            else 0
        )

        ax, ay = self.anchor_pos
        cur_y = ay + y_offset

        for line_surf in rendered_lines:
            lw, lh = line_surf.get_size()
            if abs(scale - 1.0) > 0.002:
                sw = max(1, int(lw * scale))
                sh = max(1, int(lh * scale))
                line_surf = pygame.transform.smoothscale(line_surf, (sw, sh))
                lw, lh = sw, sh

            line_copy = line_surf.copy()
            line_copy.set_alpha(max(0, min(255, alpha)))

            if self.align == "center":
                lx = ax - lw // 2
            else:
                lx = ax

            surface.blit(line_copy, (lx, int(cur_y)))
            cur_y += self.line_spacing

        _ = total_h


# ---------------------------------------------------------------------------
# Animated Next Arrow Helper
# ---------------------------------------------------------------------------
class AnimatedArrow:
    """Gentle floating/gliding motion on arrow.png in the bottom-right corner."""

    def __init__(
        self,
        arrow_surf: pygame.Surface | None,
        base_pos: tuple[int, int] = (845, 472),
    ) -> None:
        self.surf = arrow_surf
        self.base_x, self.base_y = base_pos
        self.t = 0.0

    def update(self, dt: float) -> None:
        self.t += dt

    def draw(self, surface: pygame.Surface, visible: bool = True) -> None:
        if not visible:
            return

        bob_x = math.sin(self.t * 3.4) * 6.0
        bob_y = math.cos(self.t * 2.2) * 2.5
        pulse_alpha = int(205 + 50 * math.sin(self.t * 3.4))

        cx = int(self.base_x + bob_x)
        cy = int(self.base_y + bob_y)

        if self.surf is not None:
            copy_surf = self.surf.copy()
            copy_surf.set_alpha(max(120, min(255, pulse_alpha)))
            rect = copy_surf.get_rect(center=(cx, cy))
            surface.blit(copy_surf, rect)
        else:
            # Hand-drawn parchment/ink arrow fallback if arrow.png is missing
            pill = pygame.Rect(cx - 28, cy - 14, 56, 28)
            pygame.draw.rect(surface, (238, 224, 198), pill, border_radius=8)
            pygame.draw.line(
                surface, INK_COLOR, (cx - 16, cy), (cx + 14, cy), width=3
            )
            pygame.draw.line(
                surface, INK_COLOR, (cx + 5, cy - 8), (cx + 15, cy), width=3
            )
            pygame.draw.line(
                surface, INK_COLOR, (cx + 5, cy + 8), (cx + 15, cy), width=3
            )


# ---------------------------------------------------------------------------
# Opening Screen Controller
# ---------------------------------------------------------------------------
class OpeningScreenApp:
    """
    Sequences:
      - "PROLOGUE": Two-page watercolor book on bg/22.png with staggered
        dramatic paragraph entrances.
      - "CHARACTER_SELECT": Choose Girl or Boy from the characters folder with
        animated selection & starburst pulse.
      - "NAME_INPUT": Selected character stays on left page; right page shows
        "Now, Will you tell me your name?" + flower_box.png text input with
        "enter name" placeholder.
      - "WELCOME_NEW" or "WELCOME_BACK": Full-bleed brown bg/21.png with
        dramatic paragraph entrances and personalized name.
      - "FINISHED": Transition hand-off point to home.py.
    """

    PARAGRAPH_STEP_GAP = 1.15

    def __init__(
        self,
        is_first_run: bool = True,
        existing_screen: pygame.Surface | None = None,
        existing_clock: pygame.time.Clock | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption("iRead — Opening")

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

        self.is_first_run = is_first_run
        profile = read_player_profile()
        profile_is_complete = (
            profile["character"] in ("Girl", "Boy") and bool(profile["name"])
        )
        self.is_first_run = self.is_first_run or not profile_is_complete
        self.player_name = profile["name"]
        self.selected_character = (
            profile["character"]
            if profile["character"] in ("Girl", "Boy")
            else None
        )

        # Fonts
        self.body_font = load_artistic_font(23)
        self.bold_font = load_artistic_font(25)
        self.heading_font = load_artistic_font(26)
        self.input_font = load_artistic_font(24)
        self.placeholder_font = load_artistic_font(21)
        self.welcome_top_font = load_artistic_font(24)
        self.welcome_main_font = load_artistic_font(30)

        # Backgrounds & elements (stretched to fit without tiling + HD pass)
        self.book_bg = self._load_book_bg()
        self.brown_bg = self._load_brown_bg()
        self._background_source: pygame.Surface | None = None
        self._screen_background: pygame.Surface | None = None
        arrow_img = load_element_image(ARROW_PATH, max_w=78, max_h=48)
        self.arrow = AnimatedArrow(arrow_img, base_pos=(848, 474))

        self.flower_box_surf = load_element_image(
            FLOWER_BOX_PATH, max_w=410, max_h=225
        )
        self.girl_surf = load_element_image(
            FRAME_GIRL_PATH, max_w=275, max_h=275
        )
        self.boy_surf = load_element_image(
            FRAME_BOY_PATH, max_w=275, max_h=275
        )

        # Character selection rects (left and right book pages)
        self.girl_rect = pygame.Rect(110, 125, 270, 270)
        self.boy_rect = pygame.Rect(580, 125, 270, 270)
        self.selected_left_rect = pygame.Rect(110, 132, 260, 260)

        # Name input box area (inside right-page flower_box.png)
        self.flower_box_center = (690, 295)
        self.name_input_rect = pygame.Rect(555, 255, 270, 72)
        self.input_active = False
        self.cursor_blink_t = 0.0

        # Character selection animation state
        self.char_anim_t = 0.0
        self.char_pulse_t = 0.0

        # Decide starting sequence based on whether database was newly made
        if self.is_first_run:
            self.sequence = "PROLOGUE"
        else:
            self.sequence = "WELCOME_BACK"

        self.paragraphs: list[AnimatedParagraph] = []
        self._setup_sequence_paragraphs(self.sequence)

    def _load_book_bg(self) -> pygame.Surface:
        loaded = load_element_image(
            BOOK_BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
        )
        if loaded is not None:
            return loaded
        surf = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        surf.fill((242, 237, 227))
        return surf

    def _load_brown_bg(self) -> pygame.Surface:
        loaded = load_element_image(
            BROWN_BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
        )
        if loaded is not None:
            return loaded
        surf = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        surf.fill((118, 76, 42))
        return surf

    def _build_paragraphs_for(self, seq_name: str) -> list[AnimatedParagraph]:
        gap = self.PARAGRAPH_STEP_GAP
        display_name = (
            self.player_name.strip() if self.player_name.strip() else "Traveler"
        )

        if seq_name == "PROLOGUE":
            return [
                AnimatedParagraph(
                    ["...Once upon a time,"],
                    self.body_font,
                    INK_COLOR,
                    (66, 62),
                    align="left",
                    enter_delay=0.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "a little traveler discovered",
                        "that every book held a world",
                        "of its own.",
                    ],
                    self.body_font,
                    INK_COLOR,
                    (66, 172),
                    align="left",
                    enter_delay=1.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "One page led to a magical",
                        "adventure, another brought",
                        "new friends, and every story",
                        "had something new to teach.",
                    ],
                    self.body_font,
                    INK_COLOR,
                    (66, 315),
                    align="left",
                    enter_delay=2.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "From meeting brave heroes to",
                        "solving little mysteries,",
                    ],
                    self.body_font,
                    INK_COLOR,
                    (524, 62),
                    align="left",
                    enter_delay=3.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "there was always something",
                        "wonderful waiting beyond the",
                        "next page.",
                    ],
                    self.body_font,
                    INK_COLOR,
                    (524, 196),
                    align="left",
                    enter_delay=4.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "So, shall we open a book and see where",
                        "our next adventure takes us?",
                    ],
                    self.bold_font,
                    INK_COLOR,
                    (524, 344),
                    align="left",
                    enter_delay=5.0 * gap,
                ),
            ]

        if seq_name == "CHARACTER_SELECT":
            return [
                AnimatedParagraph(
                    ["First, tell me who you are..."],
                    self.heading_font,
                    INK_COLOR,
                    (66, 60),
                    align="left",
                    enter_delay=0.0,
                ),
            ]

        if seq_name == "NAME_INPUT":
            return [
                AnimatedParagraph(
                    ["First, tell me who you are..."],
                    self.heading_font,
                    INK_COLOR,
                    (66, 60),
                    align="left",
                    enter_delay=0.0 * gap,
                ),
                AnimatedParagraph(
                    ["What a beautiful child, you", "are!"],
                    self.heading_font,
                    INK_COLOR,
                    (66, 422),
                    align="left",
                    enter_delay=0.85 * gap,
                ),
                AnimatedParagraph(
                    ["Now, Will you tell me your", "name?"],
                    self.heading_font,
                    INK_COLOR,
                    (530, 96),
                    align="left",
                    enter_delay=1.7 * gap,
                ),
            ]

        if seq_name == "WELCOME_NEW":
            return [
                AnimatedParagraph(
                    [f"Now, little {display_name},"],
                    self.welcome_top_font,
                    CREAM_TEXT,
                    (68, 56),
                    align="left",
                    enter_delay=0.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "I shall welcome you to the kingdom of books",
                        "Where You And iRead!",
                    ],
                    self.welcome_main_font,
                    CREAM_TEXT,
                    (BASE_WIDTH // 2, 228),
                    align="center",
                    enter_delay=1.15 * gap,
                ),
            ]

        if seq_name == "WELCOME_BACK":
            return [
                AnimatedParagraph(
                    [f"Welcome back, little {display_name},"],
                    self.welcome_top_font,
                    CREAM_TEXT,
                    (68, 56),
                    align="left",
                    enter_delay=0.0 * gap,
                ),
                AnimatedParagraph(
                    [
                        "Lets continue your journey through the kingdom of",
                        "books",
                        "Where You And iRead!",
                    ],
                    self.welcome_main_font,
                    CREAM_TEXT,
                    (BASE_WIDTH // 2, 214),
                    align="center",
                    enter_delay=1.15 * gap,
                ),
            ]

        return []

    def _setup_sequence_paragraphs(self, seq_name: str) -> None:
        self.paragraphs = self._build_paragraphs_for(seq_name)

    def _all_paragraphs_settled(self) -> bool:
        return all(p.is_done for p in self.paragraphs)

    def _skip_current_text_animations(self) -> None:
        for p in self.paragraphs:
            p.finish_immediately()

    def _choose_character(self, choice: str) -> None:
        self.selected_character = choice
        self.char_anim_t = 0.0
        save_player_profile(
            character=choice,
            stage="CHARACTER_SELECTED",
            log_note=f"Default character selected: {choice}.",
        )

    def _submit_name_and_advance(self) -> None:
        cleaned = self.player_name.strip()
        if not cleaned or self.selected_character not in ("Girl", "Boy"):
            return

        final_name = cleaned
        self.player_name = final_name
        save_player_profile(
            character=self.selected_character or "Unselected",
            player_name=final_name,
            stage="WELCOME_NEW",
            log_note=f"Player name saved: {final_name}.",
        )
        self.sequence = "WELCOME_NEW"
        self._setup_sequence_paragraphs("WELCOME_NEW")

    def _launch_home_screen(self) -> None:
        """Transition from finished opening into home.py."""
        home_path = os.path.join(PROJECT_ROOT, "home.py")
        if os.path.isfile(home_path):
            import home as home_screen

            home_app = home_screen.HomeScreenApp(
                existing_screen=self.screen,
                existing_clock=self.clock,
            )
            home_app.run()

    def advance_sequence_or_settle(self) -> None:
        """
        If paragraphs are still animating in, settle them first; otherwise
        advance to the next sequence/page.
        """
        if not self._all_paragraphs_settled():
            self._skip_current_text_animations()
            return

        if self.sequence == "PROLOGUE":
            self.sequence = "CHARACTER_SELECT"
            self._setup_sequence_paragraphs("CHARACTER_SELECT")
            save_player_profile(
                stage="CHARACTER_SELECT",
                log_note="Completed prologue book pages.",
            )

        elif self.sequence == "CHARACTER_SELECT":
            if self.selected_character is not None:
                self.sequence = "NAME_INPUT"
                self.input_active = False
                self._setup_sequence_paragraphs("NAME_INPUT")
                save_player_profile(
                    stage="NAME_INPUT",
                    log_note="Proceeded to name entry.",
                )

        elif self.sequence == "NAME_INPUT":
            self._submit_name_and_advance()

        elif self.sequence in ("WELCOME_NEW", "WELCOME_BACK"):
            self.sequence = "FINISHED"
            save_player_profile(
                stage="READY_FOR_MAIN_APP",
                log_note=f"Opening finished for '{self.player_name}' ({self.selected_character}).",
            )
            self._launch_home_screen()

    def _to_canvas_pos(self, screen_pos: tuple[int, int]) -> tuple[int, int]:
        sx, sy = screen_pos
        lx = int((sx - self.offset_x) / self.scale)
        ly = int((sy - self.offset_y) / self.scale)
        return lx, ly

    def _draw_character_portrait(
        self,
        char_key: str,
        center_pos: tuple[int, int],
        target_box: tuple[int, int],
        is_selected: bool,
    ) -> None:
        cx, cy = center_pos
        bw, bh = target_box

        # Pop & pulse animation when chosen
        pop_scale = 1.0
        if is_selected:
            t = min(1.0, self.char_anim_t / 0.38)
            overshoot = math.sin(t * math.pi) * 0.08
            pop_scale = 1.05 + overshoot + 0.02 * math.sin(self.char_pulse_t * 4.0)

            # Animated golden sun-ray / sparkle ring behind chosen character
            ray_surf = pygame.Surface((bw + 90, bh + 90), pygame.SRCALPHA)
            rcx, rcy = (bw + 90) // 2, (bh + 90) // 2
            base_r = min(bw, bh) * 0.48
            num_rays = 28
            rot_offset = self.char_pulse_t * 0.35
            for i in range(num_rays):
                ang = rot_offset + (2.0 * math.pi * i / num_rays)
                pulse_len = 8.0 + 5.0 * math.sin(self.char_pulse_t * 5.0 + i)
                inner_pt = (
                    rcx + math.cos(ang) * (base_r + 2),
                    rcy + math.sin(ang) * (base_r + 2),
                )
                tip_pt = (
                    rcx + math.cos(ang) * (base_r + 14 + pulse_len),
                    rcy + math.sin(ang) * (base_r + 14 + pulse_len),
                )
                pygame.draw.line(
                    ray_surf, (*GLOW_GOLD, 210), inner_pt, tip_pt, width=3
                )
                dot_pt = (
                    rcx + math.cos(ang) * (base_r + 24 + pulse_len),
                    rcy + math.sin(ang) * (base_r + 24 + pulse_len),
                )
                pygame.draw.circle(
                    ray_surf,
                    (*STAR_GOLD, 235),
                    (int(dot_pt[0]), int(dot_pt[1])),
                    3,
                )

            ray_rect = ray_surf.get_rect(center=(cx, cy))
            self.canvas.blit(ray_surf, ray_rect)

        src_surf = self.girl_surf if char_key == "Girl" else self.boy_surf
        if src_surf is not None:
            sw = max(1, int(bw * pop_scale))
            sh = max(1, int(bh * pop_scale))
            scaled = pygame.transform.smoothscale(src_surf, (sw, sh))
            rect = scaled.get_rect(center=(cx, cy))
            self.canvas.blit(scaled, rect)
        else:
            # Clean fallback circle frame if portrait file is missing
            r = int(min(bw, bh) * 0.42 * pop_scale)
            pygame.draw.circle(self.canvas, (250, 246, 238), (cx, cy), r)
            pygame.draw.circle(self.canvas, INK_COLOR, (cx, cy), r, width=2)
            lbl = self.body_font.render(char_key, True, INK_COLOR)
            self.canvas.blit(lbl, lbl.get_rect(center=(cx, cy)))

    def _draw_flower_box_and_input(self) -> None:
        if self.flower_box_surf is not None:
            fb_rect = self.flower_box_surf.get_rect(
                center=self.flower_box_center
            )
            self.canvas.blit(self.flower_box_surf, fb_rect)
        else:
            pygame.draw.rect(
                self.canvas,
                INK_COLOR,
                self.name_input_rect.inflate(40, 24),
                width=2,
                border_radius=6,
            )

        # Draw text or "enter name" placeholder inside the flower box
        raw_text = self.player_name
        if raw_text:
            txt_surf = self.input_font.render(raw_text, True, INK_COLOR)
        else:
            txt_surf = self.placeholder_font.render(
                "enter name", True, INK_MUTED
            )

        txt_rect = txt_surf.get_rect(center=self.name_input_rect.center)
        # Clip inside input box so long names don't spill outside the frame
        prev_clip = self.canvas.get_clip()
        self.canvas.set_clip(self.name_input_rect)
        self.canvas.blit(txt_surf, txt_rect)

        if self.input_active and (int(self.cursor_blink_t * 2.2) % 2 == 0):
            cursor_x = (
                txt_rect.right + 4 if raw_text else txt_rect.left - 4
            )
            cursor_x = max(
                self.name_input_rect.left + 8,
                min(self.name_input_rect.right - 8, cursor_x),
            )
            pygame.draw.line(
                self.canvas,
                INK_COLOR,
                (cursor_x, self.name_input_rect.centery - 14),
                (cursor_x, self.name_input_rect.centery + 14),
                width=2,
            )

        self.canvas.set_clip(prev_clip)

    def _draw_finished_screen(self) -> None:
        msg = self.welcome_main_font.render(
            f"Entering iRead — {self.player_name or 'Traveler'}",
            True,
            CREAM_TEXT,
        )
        self.canvas.blit(
            msg, msg.get_rect(center=(BASE_WIDTH // 2, BASE_HEIGHT // 2))
        )

    def update(self, dt: float) -> None:
        self.arrow.update(dt)
        self.cursor_blink_t += dt
        if self.selected_character is not None:
            self.char_anim_t += dt
            self.char_pulse_t += dt

        for p in self.paragraphs:
            p.update(dt)

    def render(self) -> None:
        if self.sequence in ("PROLOGUE", "CHARACTER_SELECT", "NAME_INPUT"):
            full_bg = self.book_bg
        else:
            full_bg = self.brown_bg

        screen_background = self._screen_background
        if self._background_source is not full_bg or screen_background is None:
            self._background_source = full_bg
            screen_background = enhance_hd_surface(
                full_bg, (self.screen_w, self.screen_h)
            )
            self._screen_background = screen_background
        self.screen.blit(screen_background, (0, 0))
        self.canvas.fill((0, 0, 0, 0))

        if self.sequence == "CHARACTER_SELECT":
            self._draw_character_portrait(
                "Girl",
                center_pos=self.girl_rect.center,
                target_box=(250, 250),
                is_selected=(self.selected_character == "Girl"),
            )
            self._draw_character_portrait(
                "Boy",
                center_pos=self.boy_rect.center,
                target_box=(250, 250),
                is_selected=(self.selected_character == "Boy"),
            )

        elif self.sequence == "NAME_INPUT":
            chosen_key = self.selected_character or "Boy"
            self._draw_character_portrait(
                chosen_key,
                center_pos=self.selected_left_rect.center,
                target_box=(245, 245),
                is_selected=True,
            )
            if self._all_paragraphs_settled():
                self._draw_flower_box_and_input()

        elif self.sequence == "FINISHED":
            self._draw_finished_screen()

        # Draw animated paragraphs in order
        for p in self.paragraphs:
            p.draw(self.canvas)

        # Show animated arrow on story/welcome sequences (and character select once chosen)
        show_arrow = (
            self.sequence
            in ("PROLOGUE", "NAME_INPUT", "WELCOME_NEW", "WELCOME_BACK")
        ) or (
            self.sequence == "CHARACTER_SELECT"
            and self.selected_character is not None
        )
        self.arrow.draw(self.canvas, visible=show_arrow)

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

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False

                    elif self.sequence == "NAME_INPUT":
                        if self.input_active:
                            if event.key == pygame.K_RETURN:
                                self._submit_name_and_advance()
                            elif event.key == pygame.K_BACKSPACE:
                                self.player_name = self.player_name[:-1]
                            elif (
                                event.unicode and event.unicode.isprintable()
                            ):
                                if len(self.player_name) < 28:
                                    self.player_name += event.unicode

                    elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self.advance_sequence_or_settle()

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)

                    if self.sequence == "CHARACTER_SELECT":
                        if self.girl_rect.collidepoint(canvas_pos):
                            self._choose_character("Girl")
                        elif self.boy_rect.collidepoint(canvas_pos):
                            self._choose_character("Boy")
                        else:
                            self.advance_sequence_or_settle()

                    elif self.sequence == "NAME_INPUT":
                        if not self._all_paragraphs_settled():
                            self.input_active = False
                            self.advance_sequence_or_settle()
                        else:
                            self.input_active = (
                                self.name_input_rect.collidepoint(canvas_pos)
                            )
                            if not self.input_active:
                                self.advance_sequence_or_settle()

                    else:
                        self.advance_sequence_or_settle()

            self.update(dt)
            self.render()
            self.clock.tick(FPS)


if __name__ == "__main__":
    has_db = os.path.isfile(DB_FILE_PATH)
    app = OpeningScreenApp(is_first_run=not has_db)
    app.run()
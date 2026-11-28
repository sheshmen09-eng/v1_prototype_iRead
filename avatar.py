from __future__ import annotations

import datetime
import importlib
import math
import os
import random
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

BG_PATH = os.path.join(BG_DIR, "30.png")
CHAR_GIRL_PATH = os.path.join(CHARACTERS_DIR, "character_girl.png")
CHAR_BOY_PATH = os.path.join(CHARACTERS_DIR, "character_boy.png")
FRAME_GIRL_PATH = os.path.join(CHARACTERS_DIR, "frame_girl.png")
FRAME_BOY_PATH = os.path.join(CHARACTERS_DIR, "frame_boy.png")
GENDER_BTN_PATH = os.path.join(ELEMENTS_DIR, "gender_button.png")
SHOP_BTN_PATH = os.path.join(ELEMENTS_DIR, "shop_button.png")
BACK_BUTTON_PATH = os.path.join(ELEMENTS_DIR, "back_button.png")
BLUE_CLOUD_PATH = os.path.join(ELEMENTS_DIR, "bluecloud.png")
PINK_CLOUD_PATH = os.path.join(ELEMENTS_DIR, "pinkcloud.png")
ARROW_PATH = os.path.join(ELEMENTS_DIR, "arrow.png")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60

INK_COLOR = (34, 31, 29)
CARD_FILL = (232, 237, 248)
CARD_BORDER = (232, 174, 182)
STAR_GOLD = (224, 198, 122)
GLOW_GOLD = (242, 206, 102)
EXIT_RED = (206, 54, 46)
SPARKLE_GOLD = (232, 202, 112)
SPARKLE_WHITE = (255, 250, 230)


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


# ---------------------------------------------------------------------------
# Notepad Database Helpers
# ---------------------------------------------------------------------------
def read_player_profile() -> dict[str, str]:
    """Fetch saved player name and chosen character from logs/progress_db.txt."""
    profile = {
        "character": "Boy",
        "name": "Traveler",
    }
    if not os.path.isfile(DB_FILE_PATH):
        return profile

    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    char_match = re.search(r"^Default Character\s*:\s*(.+)$", content, re.M)
    name_match = re.search(r"^Player Name\s*:\s*(.+)$", content, re.M)

    if char_match:
        raw_char = char_match.group(1).strip()
        if raw_char in ("Girl", "Boy"):
            profile["character"] = raw_char

    if name_match:
        raw_name = name_match.group(1).strip()
        if raw_name and raw_name.lower() != "none":
            profile["name"] = raw_name

    return profile


def save_character_choice(character: str, log_note: str | None = None) -> None:
    """Update Default Character in logs/progress_db.txt."""
    if character not in ("Girl", "Boy"):
        raise ValueError(f"Unsupported character choice: {character}")

    os.makedirs(LOGS_DIR, exist_ok=True)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(DB_FILE_PATH):
        header = (
            "============================================================\n"
            "iREAD LOCAL PROGRESS DATABASE (NOTEPAD FORMAT)\n"
            "============================================================\n"
            f"Created On        : {now_str}\n"
            "First Run         : NO\n"
            f"Default Character : {character}\n"
            "Player Name       : Traveler\n"
            "Current Stage     : AVATAR_CUSTOMIZATION\n"
            "Completed Story   : None\n"
            "Last Checkpoint   : Avatar Updated\n"
            "Notes             : Expandable fields for future progress updates.\n"
            "------------------------------------------------------------\n"
            "ACTIVITY LOG\n"
            "------------------------------------------------------------\n"
        )
        with open(DB_FILE_PATH, "w", encoding="utf-8") as f:
            f.write(header)

    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    if re.search(r"^Default Character\s*:\s*.*$", content, re.M):
        content = re.sub(
            r"(^Default Character\s*:\s*).*$",
            rf"\g<1>{character}",
            content,
            flags=re.M,
        )
    else:
        content += f"\nDefault Character : {character}\n"

    if log_note:
        if "ACTIVITY LOG" not in content:
            content += "\nACTIVITY LOG\n------------------------------------------------------------\n"
        if not content.endswith("\n"):
            content += "\n"
        content += f"[{now_str}] {log_note}\n"

    with open(DB_FILE_PATH, "w", encoding="utf-8") as f:
        f.write(content)

    saved_character = read_player_profile()["character"]
    if saved_character != character:
        raise OSError(
            f"Could not persist character choice: expected {character}, "
            f"found {saved_character}."
        )


def log_avatar_event(message: str) -> None:
    os.makedirs(LOGS_DIR, exist_ok=True)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(DB_FILE_PATH, "a", encoding="utf-8") as f:
        f.write(f"[{now_str}] {message}\n")


# ---------------------------------------------------------------------------
# Animated Arrow Helper (Below Character Selection)
# ---------------------------------------------------------------------------
class AnimatedArrow:
    def __init__(
        self,
        arrow_surf: pygame.Surface | None,
        base_pos: tuple[int, int] = (480, 468),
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
        alpha = int(205 + 50 * math.sin(self.t * 3.4))
        cx = int(self.base_x + bob_x)
        cy = int(self.base_y + bob_y)

        if self.surf is not None:
            copy_surf = self.surf.copy()
            copy_surf.set_alpha(max(120, min(255, alpha)))
            surface.blit(copy_surf, copy_surf.get_rect(center=(cx, cy)))
        else:
            pygame.draw.line(
                surface, INK_COLOR, (cx - 18, cy), (cx + 16, cy), width=3
            )
            pygame.draw.line(
                surface, INK_COLOR, (cx + 7, cy - 8), (cx + 17, cy), width=3
            )
            pygame.draw.line(
                surface, INK_COLOR, (cx + 7, cy + 8), (cx + 17, cy), width=3
            )


class HoverSparkleParticle:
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
        self.color = SPARKLE_GOLD if rng.random() < 0.65 else SPARKLE_WHITE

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

        radius = max(2.0, self.size * (0.45 + 0.75 * twinkle))
        box_dim = int(radius * 3) + 4
        sparkle_surface = pygame.Surface((box_dim, box_dim), pygame.SRCALPHA)
        center = box_dim // 2
        points = [
            (center, center - radius),
            (center + radius * 0.28, center - radius * 0.28),
            (center + radius, center),
            (center + radius * 0.28, center + radius * 0.28),
            (center, center + radius),
            (center - radius * 0.28, center + radius * 0.28),
            (center - radius, center),
            (center - radius * 0.28, center - radius * 0.28),
        ]
        pygame.draw.polygon(sparkle_surface, (*self.color, alpha), points)
        surface.blit(
            sparkle_surface,
            (int(self.x - center), int(self.y - center)),
        )


# ---------------------------------------------------------------------------
# Avatar Customization & Gender Change Controller
# ---------------------------------------------------------------------------
class AvatarScreenApp:
    """
    Modes:
      - "CUSTOMIZE": Shows player name + chosen character on the left,
        Gender & Shop buttons at the bottom-left, and the right-side
        "AVATAR CUSTOMIZATION" card ("Costumes not yet available").
      - "CHANGE_GENDER": Shows frame_girl.png and frame_boy.png with
        animated frame selection; updates database on pick and shows the
        animated arrow below so clicking anywhere on the page returns to
        CUSTOMIZE with the updated character.
    """

    def __init__(
        self,
        existing_screen: pygame.Surface | None = None,
        existing_clock: pygame.time.Clock | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption("iRead — Avatar Customization")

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

        profile = read_player_profile()
        self.player_name = profile["name"]
        self.selected_character = profile["character"]  # "Girl" or "Boy"
        self.mode = "CUSTOMIZE"  # "CUSTOMIZE" or "CHANGE_GENDER"

        # Fonts
        self.name_font = load_artistic_font(28)
        self.card_title_font = load_artistic_font(20)
        self.card_msg_font = load_artistic_font(24)
        self.btn_label_font = load_artistic_font(22)

        # Assets
        self.bg_surface = self._build_background()
        self._screen_background: pygame.Surface | None = None
        self.back_btn_surf = load_scaled_image(
            BACK_BUTTON_PATH, max_w=66, max_h=66
        )
        self.blue_cloud_surf = load_scaled_image(
            BLUE_CLOUD_PATH, max_w=350, max_h=175
        )
        self.pink_cloud_surf = load_scaled_image(
            PINK_CLOUD_PATH, max_w=250, max_h=150
        )
        self.char_girl_surf = load_scaled_image(
            CHAR_GIRL_PATH, max_w=245, max_h=265
        )
        self.char_boy_surf = load_scaled_image(
            CHAR_BOY_PATH, max_w=245, max_h=265
        )
        self.frame_girl_surf = load_scaled_image(
            FRAME_GIRL_PATH, max_w=275, max_h=275
        )
        self.frame_boy_surf = load_scaled_image(
            FRAME_BOY_PATH, max_w=275, max_h=275
        )
        self.gender_btn_surf = load_scaled_image(
            GENDER_BTN_PATH, max_w=175, max_h=85
        )
        self.shop_btn_surf = load_scaled_image(
            SHOP_BTN_PATH, max_w=175, max_h=85
        )
        arrow_img = load_scaled_image(ARROW_PATH, max_w=82, max_h=50)
        self.arrow = AnimatedArrow(arrow_img, base_pos=(480, 474))

        # Hitboxes
        self.back_btn_rect = pygame.Rect(16, 16, 66, 66)
        self.gender_btn_rect = pygame.Rect(34, 428, 165, 76)
        self.shop_btn_rect = pygame.Rect(218, 428, 165, 76)

        self.girl_frame_rect = pygame.Rect(110, 125, 270, 270)
        self.boy_frame_rect = pygame.Rect(580, 125, 270, 270)

        # Frame animation timers
        self.char_anim_t = 0.0
        self.char_pulse_t = 0.0
        self.hover_button: str | None = None
        self.hover_anim_t = 0.0
        self.sparkle_rng = random.Random(42)
        self.sparkles: list[HoverSparkleParticle] = []
        self.sparkle_spawn_accum = 0.0

    def _build_background(self) -> pygame.Surface:
        loaded = load_scaled_image(
            BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
        )
        if loaded is not None:
            return loaded
        surf = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        surf.fill((218, 224, 236))
        return surf

    def _to_canvas_pos(self, screen_pos: tuple[int, int]) -> tuple[int, int]:
        sx, sy = screen_pos
        lx = int((sx - self.offset_x) / self.scale)
        ly = int((sy - self.offset_y) / self.scale)
        return lx, ly

    def _go_back_to_home(self) -> None:
        log_avatar_event("Exited avatar.py -> returning to home.py.")
        home_path = os.path.join(PROJECT_ROOT, "home.py")
        if os.path.isfile(home_path):
            import home as home_screen

            home_app = home_screen.HomeScreenApp(
                existing_screen=self.screen,
                existing_clock=self.clock,
            )
            home_app.run()

    def _open_shop(self) -> None:
        log_avatar_event("Clicked Shop in avatar.py -> opening buy.py.")
        for candidate in ("buy", "shop"):
            mod_path = os.path.join(PROJECT_ROOT, f"{candidate}.py")
            if os.path.isfile(mod_path):
                mod = importlib.import_module(candidate)
                for cls_name in (
                    "BuyScreenApp",
                    "ShopScreenApp",
                    "BuyApp",
                    "ShopApp",
                ):
                    cls = getattr(mod, cls_name, None)
                    if callable(cls):
                        try:
                            inst = cls(
                                existing_screen=self.screen,
                                existing_clock=self.clock,
                            )
                        except TypeError:
                            inst = cls()
                        if hasattr(inst, "run"):
                            inst.run()
                            return

    def _select_new_gender(self, choice: str) -> None:
        save_character_choice(
            choice,
            log_note=f"Updated Default Character in avatar.py to {choice}.",
        )
        self.selected_character = read_player_profile()["character"]
        self.char_anim_t = 0.0

    def _confirm_gender_and_return(self) -> None:
        profile = read_player_profile()
        self.player_name = profile["name"]
        self.selected_character = profile["character"]
        self.mode = "CUSTOMIZE"
        log_avatar_event(
            f"Confirmed character '{self.selected_character}' and returned to Avatar Customization."
        )

    def _draw_back_button(self) -> None:
        if self.back_btn_surf is not None:
            self.canvas.blit(
                self.back_btn_surf,
                self.back_btn_surf.get_rect(center=self.back_btn_rect.center),
            )
        else:
            cx, cy = self.back_btn_rect.center
            pygame.draw.circle(self.canvas, EXIT_RED, (cx, cy), 27, width=3)
            pygame.draw.line(
                self.canvas, EXIT_RED, (cx - 10, cy - 10), (cx + 10, cy + 10), width=3
            )
            pygame.draw.line(
                self.canvas, EXIT_RED, (cx + 10, cy - 10), (cx - 10, cy + 10), width=3
            )

    def _button_hover_transform(self, button: str) -> tuple[float, int]:
        if self.hover_button != button:
            return 1.0, 0

        progress = min(1.0, self.hover_anim_t / 0.22)
        eased = 1.0 - (1.0 - progress) ** 3
        scale_boost = (
            1.0 + 0.10 * eased + 0.015 * math.sin(self.hover_anim_t * 6.0)
        )
        offset_y = int(-7 * math.sin(math.pi * progress))
        return scale_boost, offset_y

    def _emit_hover_sparkles(self, rect: pygame.Rect, dt: float) -> None:
        self.sparkle_spawn_accum += dt
        interval = 0.045
        while self.sparkle_spawn_accum >= interval:
            self.sparkle_spawn_accum -= interval
            x = self.sparkle_rng.uniform(rect.left + 12, rect.right - 12)
            y = self.sparkle_rng.uniform(rect.top + 8, rect.bottom - 8)
            self.sparkles.append(HoverSparkleParticle(x, y, self.sparkle_rng))

    def _draw_button(
        self,
        key: str,
        surface: pygame.Surface | None,
        rect: pygame.Rect,
        label: str,
    ) -> None:
        scale_boost, offset_y = self._button_hover_transform(key)
        if surface is not None:
            width = max(1, int(surface.get_width() * scale_boost))
            height = max(1, int(surface.get_height() * scale_boost))
            drawn = pygame.transform.smoothscale(surface, (width, height))
            self.canvas.blit(
                drawn,
                drawn.get_rect(
                    center=(rect.centerx, rect.centery + offset_y)
                ),
            )
            return

        draw_rect = rect.inflate(
            int(rect.width * (scale_boost - 1.0)),
            int(rect.height * (scale_boost - 1.0)),
        )
        draw_rect.centery += offset_y
        pygame.draw.rect(
            self.canvas, (236, 244, 250), draw_rect, border_radius=22
        )
        button_label = self.btn_label_font.render(label, True, INK_COLOR)
        self.canvas.blit(
            button_label, button_label.get_rect(center=draw_rect.center)
        )

    def _draw_right_card(self) -> None:
        card_rect = pygame.Rect(404, 42, 556, 498)
        pygame.draw.rect(
            self.canvas,
            CARD_FILL,
            card_rect,
            border_top_left_radius=34,
            border_bottom_left_radius=34,
        )
        pygame.draw.rect(
            self.canvas,
            CARD_BORDER,
            card_rect,
            width=3,
            border_top_left_radius=34,
            border_bottom_left_radius=34,
        )

        # Header + flourish matching reference
        header_cx = card_rect.centerx + 16
        title_surf = self.card_title_font.render(
            "AVATAR CUSTOMIZATION", True, INK_COLOR
        )
        self.canvas.blit(
            title_surf, title_surf.get_rect(center=(header_cx, 96))
        )

        fy = 124
        pygame.draw.line(
            self.canvas,
            INK_COLOR,
            (header_cx - 95, fy),
            (header_cx - 12, fy),
            width=2,
        )
        pygame.draw.line(
            self.canvas,
            INK_COLOR,
            (header_cx + 12, fy),
            (header_cx + 95, fy),
            width=2,
        )
        pygame.draw.polygon(
            self.canvas,
            INK_COLOR,
            [(header_cx, fy - 5), (header_cx + 5, fy), (header_cx, fy + 5), (header_cx - 5, fy)],
        )

        msg_surf = self.card_msg_font.render(
            "Costumes not yet available", True, INK_COLOR
        )
        self.canvas.blit(
            msg_surf, msg_surf.get_rect(center=(header_cx, 282))
        )

    def _draw_customize_mode(self) -> None:
        self._draw_right_card()

        # Player name above character on the left side
        name_surf = self.name_font.render(self.player_name, True, INK_COLOR)
        self.canvas.blit(name_surf, name_surf.get_rect(center=(205, 118)))

        # Selected default character on the left side
        char_surf = (
            self.char_girl_surf
            if self.selected_character == "Girl"
            else self.char_boy_surf
        )
        if char_surf is not None:
            self.canvas.blit(
                char_surf, char_surf.get_rect(center=(205, 268))
            )
        else:
            fallback_rect = pygame.Rect(130, 155, 150, 210)
            pygame.draw.rect(
                self.canvas, (250, 246, 238), fallback_rect, border_radius=12
            )
            pygame.draw.rect(
                self.canvas, INK_COLOR, fallback_rect, width=2, border_radius=12
            )
            lbl = self.btn_label_font.render(
                self.selected_character, True, INK_COLOR
            )
            self.canvas.blit(lbl, lbl.get_rect(center=fallback_rect.center))

        if self.pink_cloud_surf is not None:
            self.canvas.blit(
                self.pink_cloud_surf,
                self.pink_cloud_surf.get_rect(center=(72, 460)),
            )
        if self.blue_cloud_surf is not None:
            self.canvas.blit(
                self.blue_cloud_surf,
                self.blue_cloud_surf.get_rect(center=(242, 459)),
            )

        self._draw_button(
            "gender", self.gender_btn_surf, self.gender_btn_rect, "Gender"
        )
        self._draw_button("shop", self.shop_btn_surf, self.shop_btn_rect, "Shop")

    def _draw_frame_portrait(
        self,
        char_key: str,
        center_pos: tuple[int, int],
        target_box: tuple[int, int],
        is_selected: bool,
    ) -> None:
        cx, cy = center_pos
        bw, bh = target_box

        pop_scale = 1.0
        if is_selected:
            t = min(1.0, self.char_anim_t / 0.38)
            overshoot = math.sin(t * math.pi) * 0.08
            pop_scale = (
                1.05 + overshoot + 0.02 * math.sin(self.char_pulse_t * 4.0)
            )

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

            self.canvas.blit(ray_surf, ray_surf.get_rect(center=(cx, cy)))

        src_surf = (
            self.frame_girl_surf if char_key == "Girl" else self.frame_boy_surf
        )
        if src_surf is not None:
            sw = max(1, int(bw * pop_scale))
            sh = max(1, int(bh * pop_scale))
            scaled = pygame.transform.smoothscale(src_surf, (sw, sh))
            self.canvas.blit(scaled, scaled.get_rect(center=(cx, cy)))
        else:
            r = int(min(bw, bh) * 0.42 * pop_scale)
            pygame.draw.circle(self.canvas, (250, 246, 238), (cx, cy), r)
            pygame.draw.circle(self.canvas, INK_COLOR, (cx, cy), r, width=2)
            lbl = self.btn_label_font.render(char_key, True, INK_COLOR)
            self.canvas.blit(lbl, lbl.get_rect(center=(cx, cy)))

    def _draw_change_gender_mode(self) -> None:
        self._draw_frame_portrait(
            "Girl",
            center_pos=self.girl_frame_rect.center,
            target_box=(250, 250),
            is_selected=(self.selected_character == "Girl"),
        )
        self._draw_frame_portrait(
            "Boy",
            center_pos=self.boy_frame_rect.center,
            target_box=(250, 250),
            is_selected=(self.selected_character == "Boy"),
        )
        self.arrow.draw(
            self.canvas, visible=(self.selected_character is not None)
        )

    def update(self, dt: float) -> None:
        self.char_anim_t += dt
        self.char_pulse_t += dt

        mouse_canvas = self._to_canvas_pos(pygame.mouse.get_pos())
        hovered_button: str | None = None
        hovered_rect: pygame.Rect | None = None
        if self.mode == "CUSTOMIZE":
            if self.gender_btn_rect.collidepoint(mouse_canvas):
                hovered_button = "gender"
                hovered_rect = self.gender_btn_rect
            elif self.shop_btn_rect.collidepoint(mouse_canvas):
                hovered_button = "shop"
                hovered_rect = self.shop_btn_rect

        if hovered_button != self.hover_button:
            self.hover_anim_t = 0.0
        elif hovered_button is not None:
            self.hover_anim_t += dt
        self.hover_button = hovered_button
        if hovered_rect is not None:
            self._emit_hover_sparkles(hovered_rect, dt)
        else:
            self.sparkle_spawn_accum = 0.0

        for sparkle in self.sparkles:
            sparkle.update(dt)
        self.sparkles = [sparkle for sparkle in self.sparkles if sparkle.alive]

        if self.mode == "CHANGE_GENDER":
            self.arrow.update(dt)

    def render(self) -> None:
        screen_background = self._screen_background
        if screen_background is None:
            screen_background = enhance_hd_surface(
                self.bg_surface, (self.screen_w, self.screen_h)
            )
            self._screen_background = screen_background

        self.screen.blit(screen_background, (0, 0))
        self.canvas.fill((0, 0, 0, 0))

        self._draw_back_button()

        if self.mode == "CUSTOMIZE":
            self._draw_customize_mode()
        elif self.mode == "CHANGE_GENDER":
            self._draw_change_gender_mode()

        for sparkle in self.sparkles:
            sparkle.draw(self.canvas)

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
                    if self.mode == "CHANGE_GENDER":
                        self._confirm_gender_and_return()
                    else:
                        running = False

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)

                    if self.back_btn_rect.collidepoint(canvas_pos):
                        if self.mode == "CHANGE_GENDER":
                            self._confirm_gender_and_return()
                        else:
                            self._go_back_to_home()
                            running = False
                            break

                    elif self.mode == "CUSTOMIZE":
                        if self.gender_btn_rect.collidepoint(canvas_pos):
                            self.mode = "CHANGE_GENDER"
                            self.char_anim_t = 0.0
                            log_avatar_event("Opened Change Gender page from avatar.py.")
                        elif self.shop_btn_rect.collidepoint(canvas_pos):
                            self._open_shop()
                            running = False
                            break

                    elif self.mode == "CHANGE_GENDER":
                        if self.girl_frame_rect.collidepoint(canvas_pos):
                            self._select_new_gender("Girl")
                        elif self.boy_frame_rect.collidepoint(canvas_pos):
                            self._select_new_gender("Boy")
                        elif self.selected_character is not None:
                            # Clicking anywhere on the page after choosing proceeds back
                            self._confirm_gender_and_return()

            self.update(dt)
            self.render()
            self.clock.tick(FPS)


if __name__ == "__main__":
    app = AvatarScreenApp()
    app.run()
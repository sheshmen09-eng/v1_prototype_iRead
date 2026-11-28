from __future__ import annotations

import datetime
import importlib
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

BG_PATH = os.path.join(BG_DIR, "20.png")
ADVENTURE_PATH = os.path.join(ELEMENTS_DIR, "adventure.png")
AVATAR_PATH = os.path.join(ELEMENTS_DIR, "avatar.png")
QUIZ_PATH = os.path.join(ELEMENTS_DIR, "quiz.png")
REWARDS_PATH = os.path.join(ELEMENTS_DIR, "rewards.png")
SETTINGS_PATH = os.path.join(ELEMENTS_DIR, "settings.png")
BACK_BUTTON_PATH = os.path.join(ELEMENTS_DIR, "back_button.png")
DB_FILE_PATH = os.path.join(LOGS_DIR, "progress_db.txt")

BASE_WIDTH = 960
BASE_HEIGHT = 540
FPS = 60

INK_COLOR = (34, 31, 29)
INK_MUTED = (78, 73, 68)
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
        self.spin_phase = rng.uniform(0, math.pi)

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
# Home Screen Controller
# ---------------------------------------------------------------------------
class HomeScreenApp:
    def __init__(
        self,
        existing_screen: pygame.Surface | None = None,
        existing_clock: pygame.time.Clock | None = None,
    ) -> None:
        if not pygame.get_init():
            pygame.init()
        pygame.display.set_caption("iRead — Home")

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

        self.rng = random.Random(42)
        self.sparkles: list[SparkleParticle] = []
        self.spawn_accum = 0.0
        self.hover_key: str | None = None
        self.hover_anim_t = 0.0
        self.pending_module_label: str | None = None

        self.label_font = load_artistic_font(22)
        self.center_label_font = load_artistic_font(26)
        self.notice_font = load_artistic_font(24)

        self.bg_surface = self._build_background()
        self._screen_background: pygame.Surface | None = None
        self.back_button_surface = load_scaled_image(
            BACK_BUTTON_PATH, max_w=60, max_h=60
        )

        self.exit_rect = pygame.Rect(16, 16, 60, 60)

        self.nodes = [
            {
                "key": "settings",
                "label": "SETTINGS",
                "module": "setting",
                "path": SETTINGS_PATH,
                "max_size": (175, 115),
                "rect": pygame.Rect(42, 72, 195, 125),
                "font": self.label_font,
            },
            {
                "key": "rewards",
                "label": "REWARDS",
                "module": "reward",
                "path": REWARDS_PATH,
                "max_size": (200, 125),
                "rect": pygame.Rect(710, 42, 215, 135),
                "font": self.label_font,
            },
            {
                "key": "adventure",
                "label": "ADVENTURE",
                "module": "adventure",
                "path": ADVENTURE_PATH,
                "max_size": (430, 260),
                "rect": pygame.Rect(275, 85, 410, 285),
                "font": self.center_label_font,
            },
            {
                "key": "avatar",
                "label": "AVATAR",
                "module": "avatar",
                "path": AVATAR_PATH,
                "max_size": (225, 145),
                "rect": pygame.Rect(72, 342, 235, 155),
                "font": self.label_font,
            },
            {
                "key": "quiz",
                "label": "QUIZ MODE",
                "module": "quiz",
                "path": QUIZ_PATH,
                "max_size": (250, 155),
                "rect": pygame.Rect(610, 345, 275, 165),
                "font": self.label_font,
            },
        ]

        for node in self.nodes:
            mw, mh = node["max_size"]
            node["surf"] = load_scaled_image(node["path"], max_w=mw, max_h=mh)

    def _build_background(self) -> pygame.Surface:
        loaded = load_scaled_image(
            BG_PATH, target_size=(BASE_WIDTH, BASE_HEIGHT)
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

    def _log_event(self, message: str) -> None:
        os.makedirs(LOGS_DIR, exist_ok=True)
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(DB_FILE_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{now_str}] {message}\n")

    def _go_to_loading_screen(self) -> None:
        self._log_event("Clicked X on home.py -> returning to loading_screen.py.")
        import loading_screen

        loader = loading_screen.LoadingScreenApp()
        loader.run()

    def _open_target_module(self, module_name: str, label: str) -> None:
        if module_name in ("setting", "settings"):
            candidates = ["setting", "settings"]
        elif module_name in ("buy", "shop"):
            candidates = ["buy", "shop"]
        elif module_name in ("reward", "rewards"):
            candidates = ["reward", "rewards"]
        else:
            candidates = [module_name]

        for candidate in candidates:
            module_file = os.path.join(PROJECT_ROOT, f"{candidate}.py")
            if os.path.isfile(module_file):
                self._log_event(
                    f"Selected {label} on home.py -> opening {candidate}.py."
                )
                mod = importlib.import_module(candidate)
                for app_cls_name in (
                    "RewardScreenApp",
                    "RewardsScreenApp",
                    "AdventureScreenApp",
                    "QuizScreenApp",
                    "SettingScreenApp",
                    "SettingsScreenApp",
                    "AvatarScreenApp",
                    "BuyScreenApp",
                    "ShopScreenApp",
                    f"{candidate.capitalize()}ScreenApp",
                    f"{candidate.capitalize()}App",
                ):
                    app_cls = getattr(mod, app_cls_name, None)
                    if callable(app_cls):
                        try:
                            instance = app_cls(
                                existing_screen=self.screen,
                                existing_clock=self.clock,
                            )
                        except TypeError:
                            instance = app_cls()
                        if hasattr(instance, "run"):
                            instance.run()
                            return
                if hasattr(mod, "main") and callable(mod.main):
                    mod.main()
                    return

        self._log_event(f"Selected {label} on home.py -> opening {module_name}.py.")
        self.pending_module_label = f"{module_name}.py (not yet added)"

    def _draw_exit_button(self) -> None:
        if self.back_button_surface is not None:
            button_rect = self.back_button_surface.get_rect(
                center=self.exit_rect.center
            )
            self.canvas.blit(self.back_button_surface, button_rect)
            return

        cx, cy = self.exit_rect.center
        pygame.draw.circle(self.canvas, EXIT_RED, (cx, cy), 25, width=3)
        pygame.draw.line(
            self.canvas, EXIT_RED, (cx - 9, cy - 9), (cx + 9, cy + 9), width=3
        )
        pygame.draw.line(
            self.canvas, EXIT_RED, (cx + 9, cy - 9), (cx - 9, cy + 9), width=3
        )

    def _draw_node(self, node: dict) -> None:
        rect: pygame.Rect = node["rect"]
        is_hovered = self.hover_key == node["key"]
        scale_boost = 1.0
        offset_y = 0
        if is_hovered:
            pop_progress = min(1.0, self.hover_anim_t / 0.22)
            pop_eased = 1.0 - (1.0 - pop_progress) ** 3
            scale_boost = (
                1.0
                + 0.10 * pop_eased
                + 0.015 * math.sin(self.hover_anim_t * 6.0)
            )
            offset_y = int(-7 * math.sin(math.pi * pop_progress))

        surf: pygame.Surface | None = node["surf"]
        if surf is not None:
            sw = max(1, int(surf.get_width() * scale_boost))
            sh = max(1, int(surf.get_height() * scale_boost))
            drawn = pygame.transform.smoothscale(surf, (sw, sh))
            draw_rect = drawn.get_rect(
                center=(rect.centerx, rect.centery + offset_y)
            )
            self.canvas.blit(drawn, draw_rect)
        else:
            cloud_rect = rect.inflate(-24, -44)
            pygame.draw.rect(
                self.canvas, (235, 243, 248), cloud_rect, border_radius=24
            )
            pygame.draw.rect(
                self.canvas, INK_COLOR, cloud_rect, width=2, border_radius=24
            )
            txt = node["font"].render(node["label"], True, INK_COLOR)
            self.canvas.blit(txt, txt.get_rect(center=cloud_rect.center))

    def _emit_hover_sparkles(self, rect: pygame.Rect, dt: float) -> None:
        self.spawn_accum += dt
        interval = 0.045
        while self.spawn_accum >= interval:
            self.spawn_accum -= interval
            sx = self.rng.uniform(rect.left + 12, rect.right - 12)
            sy = self.rng.uniform(rect.top + 8, rect.bottom - 8)
            self.sparkles.append(SparkleParticle(sx, sy, self.rng))

    def update(self, dt: float) -> None:
        mouse_canvas = self._to_canvas_pos(pygame.mouse.get_pos())
        hovered: str | None = None
        hovered_rect: pygame.Rect | None = None

        for node in self.nodes:
            if node["rect"].collidepoint(mouse_canvas):
                hovered = node["key"]
                hovered_rect = node["rect"]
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

        self._draw_exit_button()

        for node in self.nodes:
            self._draw_node(node)

        for sp in self.sparkles:
            sp.draw(self.canvas)

        if self.pending_module_label:
            banner = pygame.Rect(240, 478, 480, 42)
            pygame.draw.rect(
                self.canvas, (250, 246, 236), banner, border_radius=10
            )
            pygame.draw.rect(
                self.canvas, INK_COLOR, banner, width=2, border_radius=10
            )
            msg = self.notice_font.render(
                f"Opening {self.pending_module_label}...", True, INK_COLOR
            )
            self.canvas.blit(msg, msg.get_rect(center=banner.center))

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
                    if self.pending_module_label is not None:
                        self.pending_module_label = None
                    else:
                        running = False

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    canvas_pos = self._to_canvas_pos(event.pos)

                    if self.exit_rect.collidepoint(canvas_pos):
                        self._go_to_loading_screen()
                        running = False
                        break

                    for node in self.nodes:
                        if node["rect"].collidepoint(canvas_pos):
                            self._open_target_module(
                                node["module"], node["label"]
                            )
                            break

            self.update(dt)
            self.render()
            self.clock.tick(FPS)


if __name__ == "__main__":
    app = HomeScreenApp()
    app.run()
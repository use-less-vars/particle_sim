#!/usr/bin/env python3
"""
Satellite Charging Animation — Physics Simulation
==================================================
A 2D scientific animation showing how spacecraft develop negative charge
in orbit due to differential collection of electrons vs ions.

Physics: Hot electrons (T_e = 5 eV) and cold protons (T_i = 0.5 eV) follow
2D Maxwell-Boltzmann velocity distributions in a collisionless plasma.
The satellite charges negative because more electrons hit it. A repulsive
Coulomb field (F = k·Q·q/r²) builds up around the negatively charged
satellite, deflecting slow electrons and attracting slow protons until a
self-regulating equilibrium is reached ("floating potential").

Controls:
  ESC / Q  — Quit
  Space    — Pause/Resume
  R        — Reset (clear everything)
  D        — Discharge (satellite charge → 0, keep particles)
  S        — Toggle settings panel
"""

import math
import pygame
import random
import sys
from collections import deque

# ============================================================
# CONFIGURATION
# ============================================================
# Scale factor — multiply all visual sizes by this
SCALE = 2.0

# Display
SCREEN_WIDTH = int(1400 * SCALE)   # 2800
SCREEN_HEIGHT = int(800 * SCALE)   # 1600
BACKGROUND_COLOR = (245, 245, 245)  # #f5f5f5 near-white
FPS = 60

# Satellite (square, light gray)
SATELLITE_W = int(53 * SCALE)       # ~106 — 2/3 of original 160
SATELLITE_H = int(53 * SCALE)       # ~106 — 2/3 of original 160
SATELLITE_COLOR = (180, 180, 190)   # light gray body, glow shows charge
SATELLITE_SPEED_X = 1.2             # tripled from 0.4 — slow drift (physical, not scaled)

# Particles
ELECTRON_RADIUS = int(3 * SCALE)    # 6
PROTON_RADIUS = int(4 * SCALE)      # 8
ELECTRON_COLOR = (50, 50, 255)      # blue
PROTON_COLOR = (255, 50, 50)        # red

# Charging (defaults — adjustable via settings panel)
CHARGE_PER_HIT = 0.035               # fractional charge per absorption (physical) — default 0.035
MAX_CHARGE = 400                     # visual range (physical)

# Rolling charge graph (lower-left corner)
GRAPH_W = int(600 * SCALE)           # 1200 px wide — twice original
GRAPH_H = int(240 * SCALE)           # 480 px tall — twice original
GRAPH_SAMPLE_INTERVAL = 30           # every 30 frames = 0.5 sec at 60 FPS
GRAPH_TIME_WINDOW = 60               # 60 seconds of history
GRAPH_MAX_SAMPLES = GRAPH_TIME_WINDOW * 60 // GRAPH_SAMPLE_INTERVAL  # 120 data points

# Maxwell-Boltzmann parameters (defaults — adjustable via settings panel)
ELECTRON_V_MP = 15.0                  # most probable speed (px/frame) — default 15.0
PROTON_V_MP = 1.3                     # most probable speed (px/frame) — default 1.3
COULOMB_K = 5000                     # Coulomb constant (simulation units)
EPSILON = int(20 * SCALE)            # softening length (px)  — 40

# Particle counts
TARGET_ELECTRONS = int(150 * SCALE)  # 300
TARGET_PROTONS = int(150 * SCALE)    # 300
MAX_PARTICLES = TARGET_ELECTRONS + TARGET_PROTONS
SPAWN_RATE = 12                      # spawns per frame (shared between types)

# Colors
WHITE = (200, 200, 210)
GRAY = (120, 120, 130)
DARK_GRAY = (40, 40, 45)
BLACK = (0, 0, 0)

# Derived font sizes (scaled)
FONT_SIZE = int(22 * SCALE)          # 44
FONT_SMALL_SIZE = int(19 * SCALE)    # 38
FONT_MONO_SIZE = int(20 * SCALE)     # 40
FONT_TITLE_SIZE = int(26 * SCALE)    # 52


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def clamp(val, lo, hi):
    return max(lo, min(hi, val))


def maxwellian_velocity(v_mp):
    """Sample velocity components from a 2D Maxwell-Boltzmann distribution.

    In 2D, the speed follows a Rayleigh distribution with scale parameter
    σ = v_mp (most probable speed). Velocity components are independent
    normal deviates: vx, vy ~ N(0, σ²).
    """
    sigma = v_mp
    vx = random.gauss(0, sigma)
    vy = random.gauss(0, sigma)
    return vx, vy


# ============================================================
# SLIDER WIDGET
# ============================================================

class Slider:
    """A simple horizontal slider for the settings panel."""

    def __init__(self, x, y, w, label, min_val, max_val, default, step=0.1, fmt=".2f"):
        self.rect = pygame.Rect(x, y, w, int(20 * SCALE))
        self.label = label
        self.min_val = min_val
        self.max_val = max_val
        self._value = default
        self.step = step
        self.fmt = fmt
        self.dragging = False
        self.hover = False

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, v):
        self._value = clamp(v, self.min_val, self.max_val)

    @property
    def fraction(self):
        return (self._value - self.min_val) / (self.max_val - self.min_val)

    def set_from_mouse(self, mx):
        """Set value from mouse x-position within the slider track."""
        inset = int(6 * SCALE)
        t = clamp((mx - self.rect.x - inset) / (self.rect.w - 2 * inset), 0, 1)
        raw = self.min_val + t * (self.max_val - self.min_val)
        if self.step:
            raw = round(raw / self.step) * self.step
        self._value = clamp(raw, self.min_val, self.max_val)

    def contains(self, mx, my):
        return self.rect.collidepoint(mx, my)

    def track_rect(self):
        """The draggable track area (slightly inset)."""
        inset = int(6 * SCALE)
        track_h = int(10 * SCALE)
        track_y_off = int(10 * SCALE)
        return pygame.Rect(self.rect.x + inset, self.rect.y + track_y_off,
                           self.rect.w - 2 * inset, track_h)

    def handle_x(self):
        """X position of the handle centre."""
        inset = int(6 * SCALE)
        return int(self.rect.x + inset + self.fraction * (self.rect.w - 2 * inset))

    def draw(self, surface, font):
        x, y = self.rect.x, self.rect.y
        w = self.rect.w

        # Label + value
        txt = f"{self.label}: {self._value:{self.fmt}}"
        label_surf = font.render(txt, True, WHITE)
        surface.blit(label_surf, (x, y - int(26 * SCALE / 2)))

        # Track background
        tr = self.track_rect()
        pygame.draw.rect(surface, DARK_GRAY, tr)
        pygame.draw.rect(surface, GRAY, tr, 1)

        # Fill
        fill_w = int((tr.w - 2) * self.fraction)
        if fill_w > 0:
            fill_rect = pygame.Rect(tr.x + 1, tr.y + 1, fill_w, tr.h - 2)
            pygame.draw.rect(surface, (60, 140, 255), fill_rect)

        # Handle
        hx = self.handle_x()
        hy = tr.centery
        color = (255, 255, 255) if self.dragging else (200, 200, 220)
        handle_r = int(10 * SCALE)
        pygame.draw.circle(surface, color, (hx, hy), handle_r)
        pygame.draw.circle(surface, (100, 160, 255), (hx, hy), handle_r, 1)


# ============================================================
# BUTTON WIDGET
# ============================================================

class Button:
    """A simple clickable button for the settings panel."""

    def __init__(self, x, y, w, h, label, color=(60, 140, 255), hover_color=(100, 180, 255)):
        self.rect = pygame.Rect(x, y, w, h)
        self.label = label
        self.color = color
        self.hover_color = hover_color
        self.hover = False

    def contains(self, mx, my):
        return self.rect.collidepoint(mx, my)

    def draw(self, surface, font):
        color = self.hover_color if self.hover else self.color
        # Button background with rounded look
        pygame.draw.rect(surface, color, self.rect, border_radius=int(6 * SCALE / 2))
        pygame.draw.rect(surface, (255, 255, 255, 80), self.rect, 2, border_radius=int(6 * SCALE / 2))

        # Label centred
        label_surf = font.render(self.label, True, (255, 255, 255))
        lr = label_surf.get_rect(center=self.rect.center)
        surface.blit(label_surf, lr)



# ============================================================
# PARTICLE CLASS
# ============================================================

class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'particle_type', 'radius',
                 'color', 'mass', 'charge', 'alive')

    def __init__(self, x, y, particle_type, vx, vy):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.particle_type = particle_type
        self.alive = True

        if particle_type == 'electron':
            self.radius = ELECTRON_RADIUS
            self.color = ELECTRON_COLOR
            self.mass = 1.0
            self.charge = -1
        else:
            self.radius = PROTON_RADIUS
            self.color = PROTON_COLOR
            self.mass = 160.0   # m_p/m_e from v_mp ratio
            self.charge = +1

    def update(self, ax=0.0, ay=0.0):
        """Semi-implicit Euler integration."""
        if not self.alive:
            return
        self.vx += ax
        self.vy += ay
        self.x += self.vx
        self.y += self.vy

    def off_screen(self, width, height, margin=None):
        if margin is None:
            margin = int(150 * SCALE)
        return (self.x < -margin or self.x > width + margin or
                self.y < -margin or self.y > height + margin)

    def draw(self, surface):
        if not self.alive:
            return
        pygame.draw.circle(surface, self.color,
                           (int(self.x), int(self.y)), self.radius)


# ============================================================
# SATELLITE CLASS
# ============================================================

class Satellite:
    def __init__(self, screen_width, screen_height):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.x = screen_width * 0.3
        self.y = screen_height * 0.5
        self.vx = SATELLITE_SPEED_X
        self.direction = 1
        self.charge = 0
        self.width = SATELLITE_W
        self.height = SATELLITE_H

        # Pre-compute a smooth radial glow gradient (256×256)
        self._build_glow_gradient()

    def _build_glow_gradient(self):
        """Create a smooth ringless radial gradient for the glow aura."""
        gs = pygame.Surface((256, 256), pygame.SRCALPHA)
        gc = (128, 128)
        # Draw filled circles from outside in with increasing alpha
        # to produce a smooth, ringless radial fall-off
        for r in range(128, 0, -2):  # step of 2 for performance
            t = r / 128.0           # 1 at centre, 0 at edge
            alpha = int((1.0 - t) * 160)  # higher alpha = brighter glow
            if alpha > 0:
                pygame.draw.circle(gs, (30, 80, 255, alpha), gc, r)
        # Brighter inner core
        pygame.draw.circle(gs, (50, 120, 255, 200), gc, 20)
        pygame.draw.circle(gs, (70, 160, 255, 240), gc, 10)
        self.glow_gradient = gs

    @property
    def rect(self):
        return pygame.Rect(
            self.x - self.width // 2,
            self.y - self.height // 2,
            self.width,
            self.height
        )

    @property
    def charge_ratio(self):
        """Normalized charge: 0=neutral, 1=fully negative."""
        return clamp(abs(self.charge) / MAX_CHARGE, 0, 1)

    def potential_at(self, x, y):
        """Return Coulomb potential V = k·Q / (r + ε) at a point (x, y).

        Positive potential means repulsive for electrons (Q·q > 0 means
        potential energy is positive for like charges). Negative means
        attractive.
        """
        if self.charge == 0:
            return 0.0
        dx = x - self.x
        dy = y - self.y
        r = (dx*dx + dy*dy) ** 0.5
        return COULOMB_K * self.charge / (r + EPSILON) if r > 0 else 0.0

    def move(self):
        self.x += self.vx * self.direction
        if self.x > self.screen_width - self.width // 2:
            self.direction = -1
        elif self.x < self.width // 2:
            self.direction = 1

    def draw_potential_glow(self, surface, radius_mult=1.0):
        """Draw a smooth blue glow aura — intensity scales with charge.

        Uses the pre-computed radial gradient, scaled to current charge.
        Drawn behind particles but on top of the background, giving a
        subtle atmospheric effect without overshadowing simulation objects.

        Parameters:
            radius_mult: multiplier for glow size (0.2 — 3.0, default 1.0)
        """
        # Normalise charge: 0 at neutral, 1 at ~ -1.5 e (well past equilibrium)
        charge_t = clamp(abs(self.charge) / 1.5, 0, 1)
        if charge_t < 0.01:
            return

        # Size: starts at 30px, grows up to ~140px at full charge (scaled)
        base_size = int(30 * SCALE * radius_mult)
        max_extra = int(110 * SCALE * radius_mult)
        size = max(8, base_size + int(charge_t * max_extra))

        # Scale gradient to desired size
        scaled = pygame.transform.smoothscale(self.glow_gradient, (size, size))

        # Alpha: grows with charge, stays visible but not blinding
        alpha = int((0.15 + charge_t * 0.85) * 255)
        scaled.set_alpha(clamp(alpha, 0, 200))

        # Blit the per-pixel alpha gradient using proper alpha blending
        surface.blit(scaled, (int(self.x) - size // 2, int(self.y) - size // 2),
                     special_flags=pygame.BLEND_ALPHA_SDL2)

    def draw(self, surface):
        cx, cy = int(self.x), int(self.y)
        hw, hh = self.width // 2, self.height // 2

        # Satellite body (light gray rectangle)
        rect = (cx - hw, cy - hh, self.width, self.height)
        pygame.draw.rect(surface, SATELLITE_COLOR, rect)
        border = max(180, 200 - int(self.charge_ratio * 80))
        pygame.draw.rect(surface, (border, border, border), rect, 1)


# ============================================================
# MAIN SIMULATION
# ============================================================

class Simulation:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Satellite Charging — Floating Potential")
        self.clock = pygame.time.Clock()

        self.absorption = {'electron': 0, 'proton': 0}
        self.outflow = []  # statistical electron outflow particles

        # Rolling charge graph data
        self.charge_history = deque(maxlen=GRAPH_MAX_SAMPLES)
        self.graph_sample_counter = 0
        self.running = True
        self.paused = False
        self.show_settings = False
        self.font = pygame.font.Font(None, FONT_SIZE)
        self.font_small = pygame.font.Font(None, FONT_SMALL_SIZE)
        self.font_mono = pygame.font.Font(None, FONT_MONO_SIZE)
        self.font_title = pygame.font.Font(None, FONT_TITLE_SIZE)
        self.font_potential = pygame.font.Font(None, int(48 * SCALE))  # 96pt — big number display

        self.satellite = Satellite(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.particles = []
        self.spawn_rate = SPAWN_RATE
        self.frame = 0

        # Info panel surface
        self.panel_w = int(300 * SCALE)   # 600
        self.panel = pygame.Surface((self.panel_w, int(210 * SCALE)), pygame.SRCALPHA)  # 420px — half of original 840
        self.panel.fill((10, 10, 10, 210))

        # Settings panel surface (larger, for sliders)
        self.settings_w = int(360 * SCALE)   # 720
        self.settings_h = int(400 * SCALE)   # 800
        self.settings_panel = pygame.Surface((self.settings_w, self.settings_h),
                                             pygame.SRCALPHA)
        self.settings_panel.fill((15, 15, 20, 235))

        # --- Build sliders ---
        sx = int(24 * SCALE)   # slider x-offset within panel
        sw = self.settings_w - int(80 * SCALE)  # slider width
        sy_start = int(48 * SCALE)  # y-offset of first slider
        slider_spacing = int(60 * SCALE)

        self.sliders = [
            Slider(sx, sy_start, sw, "Electron speed (v_mp)",
                   0.5, 20.0, ELECTRON_V_MP, step=0.5, fmt=".1f"),
            Slider(sx, sy_start + slider_spacing, sw, "Proton speed (v_mp)",
                   0.05, 5.0, PROTON_V_MP, step=0.05, fmt=".2f"),
            Slider(sx, sy_start + 2 * slider_spacing, sw, "Coulomb constant (k)",
                   100, 20000, COULOMB_K, step=100, fmt=".0f"),
            Slider(sx, sy_start + 3 * slider_spacing, sw, "Glow radius",
                   0.2, 3.0, 2.4, step=0.1, fmt=".1f"),
            Slider(sx, sy_start + 4 * slider_spacing, sw, "Charge per hit",
                   0.005, 0.5, CHARGE_PER_HIT, step=0.005, fmt=".3f"),
            Slider(sx, sy_start + 5 * slider_spacing, sw, "Max charge",
                   50, 800, MAX_CHARGE, step=10, fmt=".0f"),
        ]

        # Track which slider is being dragged
        self.active_slider = None

        # Discharge button (position updated in draw_settings_panel)
        btn_w = int(180 * SCALE / 2)
        btn_h = int(40 * SCALE / 2)
        self.discharge_btn = Button(0, 0, btn_w, btn_h,
                                    "⚡ DISCHARGE",
                                    color=(40, 120, 200),
                                    hover_color=(60, 160, 255))

    def slider_value_by_label(self, label_prefix):
        """Get current value of a slider by label prefix."""
        for s in self.sliders:
            if s.label.startswith(label_prefix):
                return s.value
        return None

    def spawn_particle(self):
        """Spawn one particle — biases toward whichever species is below target count."""
        if len(self.particles) >= MAX_PARTICLES:
            return

        # Count current visible particles of each type
        e_count = sum(1 for p in self.particles if p.particle_type == 'electron')
        p_count = sum(1 for p in self.particles if p.particle_type == 'proton')

        # Choose type: whoever is more below target
        if e_count < TARGET_ELECTRONS and p_count < TARGET_PROTONS:
            particle_type = 'electron' if random.random() < 0.5 else 'proton'
        elif e_count < TARGET_ELECTRONS:
            particle_type = 'electron'
        elif p_count < TARGET_PROTONS:
            particle_type = 'proton'
        else:
            return  # both at target

        # Spawn from random edge (with scaled margin)
        margin = int(30 * SCALE)
        edge = random.choice(['left', 'right', 'top', 'bottom'])
        if edge == 'left':
            x, y = -margin, random.randint(0, SCREEN_HEIGHT)
        elif edge == 'right':
            x, y = SCREEN_WIDTH + margin, random.randint(0, SCREEN_HEIGHT)
        elif edge == 'top':
            x, y = random.randint(0, SCREEN_WIDTH), -margin
        else:
            x, y = random.randint(0, SCREEN_WIDTH), SCREEN_HEIGHT + margin

        # Sample velocity from 2D Maxwell-Boltzmann distribution
        if particle_type == 'electron':
            v_mp = self.slider_value_by_label("Electron speed") or ELECTRON_V_MP
        else:
            v_mp = self.slider_value_by_label("Proton speed") or PROTON_V_MP
        vx, vy = maxwellian_velocity(v_mp)

        self.particles.append(Particle(x, y, particle_type, vx, vy))

    def handle_absorption(self, particle):
        charge_per_hit = self.slider_value_by_label("Charge per hit") or CHARGE_PER_HIT
        max_charge = self.slider_value_by_label("Max charge") or MAX_CHARGE

        if particle.particle_type == 'electron':
            self.satellite.charge -= charge_per_hit
            self.absorption['electron'] += 1
        else:
            self.satellite.charge += charge_per_hit
            self.absorption['proton'] += 1
        self.satellite.charge = clamp(self.satellite.charge, -max_charge, max_charge)

    def update(self):
        if self.paused:
            return

        self.frame += 1
        self.satellite.move()

        # Spawn
        for _ in range(self.spawn_rate):
            self.spawn_particle()

        # Get current Coulomb constant from slider
        coulomb_k = self.slider_value_by_label("Coulomb constant") or COULOMB_K

        # Update particles
        sat_rect = self.satellite.rect

        new_particles = []
        for p in self.particles:
            if not p.alive:
                continue

            # Coulomb force: F = k·Q·q / (r²+ε²)^(3/2)
            dx = p.x - self.satellite.x
            dy = p.y - self.satellite.y
            r2 = dx*dx + dy*dy
            denom = (r2 + EPSILON*EPSILON) ** 1.5
            if denom > 0:
                factor = coulomb_k * self.satellite.charge * p.charge / (p.mass * denom)
                ax = factor * dx
                ay = factor * dy
            else:
                ax = ay = 0.0
            p.update(ax, ay)

            # Absorption check
            if sat_rect.collidepoint(p.x, p.y):
                self.handle_absorption(p)
                continue

            if p.off_screen(SCREEN_WIDTH, SCREEN_HEIGHT):
                continue

            new_particles.append(p)

        self.particles = new_particles

        # --- Statistical outflow ---
        max_charge = self.slider_value_by_label("Max charge") or MAX_CHARGE
        charge_ratio = clamp(abs(self.satellite.charge) / max_charge, 0, 1)

        if self.satellite.charge < 0 and charge_ratio > 0.02:
            n = max(1, int(charge_ratio * charge_ratio * 20))
            for _ in range(n):
                angle = random.uniform(0, 2 * math.pi)
                hw, hh = SATELLITE_W // 2, SATELLITE_H // 2
                ex = self.satellite.x + math.cos(angle) * max(hw, hh) * 0.6
                ey = self.satellite.y + math.sin(angle) * max(hw, hh) * 0.6
                speed = random.uniform(2.0, 5.0 + charge_ratio * 5)
                vx = math.cos(angle) * speed + random.gauss(0, 0.5)
                vy = math.sin(angle) * speed + random.gauss(0, 0.5)
                self.outflow.append({
                    'x': ex, 'y': ey,
                    'vx': vx, 'vy': vy,
                    'life': random.randint(15, 35),
                    'max_life': 35,
                    'radius': random.uniform(1.0, 2.5),
                })

        # Update outflow particles
        alive = []
        for o in self.outflow:
            o['x'] += o['vx']
            o['y'] += o['vy']
            o['life'] -= 1
            if o['life'] > 0 and 0 < o['x'] < SCREEN_WIDTH and 0 < o['y'] < SCREEN_HEIGHT:
                alive.append(o)
        self.outflow = alive

        # --- Sample charge for rolling graph (every 30 frames = 0.5 sec) ---
        self.graph_sample_counter += 1
        if self.graph_sample_counter >= GRAPH_SAMPLE_INTERVAL:
            self.graph_sample_counter = 0
            self.charge_history.append(self.satellite.charge)

    def draw_info_panel(self):
        """Draw the information panel (top-left)."""
        margin = int(25 * SCALE / 2)  # ~25
        self.screen.blit(self.panel, (margin, margin))

        x = margin + int(20 * SCALE / 2)  # ~20
        y = margin + int(18 * SCALE / 2)  # ~18

        line_h = int(30 * SCALE / 2)   # line height ~30
        small_gap = int(14 * SCALE / 2)
        med_gap = int(18 * SCALE / 2)

        # Title
        title = self.font_title.render("SATELLITE CHARGING", True, WHITE)
        self.screen.blit(title, (x, y))
        y += int(38 * SCALE / 2)

        # Separator
        pygame.draw.line(self.screen, GRAY, (x, y), (x + self.panel_w - int(30 * SCALE), y), 1)
        y += small_gap

        # Charge
        charge_val = self.satellite.charge
        max_charge = self.slider_value_by_label("Max charge") or MAX_CHARGE
        charge_color = (100, 180, 255) if charge_val < 0 else WHITE
        charge_text = self.font.render(f"Charge on satellite:  {charge_val:+.1f} e", True, charge_color)
        self.screen.blit(charge_text, (x, y))
        y += line_h

        # Absorption counts
        e_text = self.font.render(
            f"Electrons absorbed: {self.absorption['electron']}", True, ELECTRON_COLOR)
        p_text = self.font.render(
            f"Protons absorbed:   {self.absorption['proton']}", True, PROTON_COLOR)
        self.screen.blit(e_text, (x, y))
        self.screen.blit(p_text, (x + int(220 * SCALE / 2), y))
        y += line_h

        # Particle counts
        e_count = sum(1 for p in self.particles if p.alive and p.particle_type == 'electron')
        p_count = sum(1 for p in self.particles if p.alive and p.particle_type == 'proton')
        count_text = self.font.render(
            f"Particles in view:   e\u207b {e_count}   p\u207a {p_count}", True, GRAY)
        self.screen.blit(count_text, (x, y))
        y += line_h

        # Net charge transferred
        net = self.absorption['electron'] - self.absorption['proton']
        net_text = self.font.render(f"Net charge transferred: {net:+d} e\u207b", True, WHITE)
        self.screen.blit(net_text, (x, y))

        # Equilibrium indicator
        if self.frame > 120:  # wait 2 seconds before showing
            charge_t = clamp(abs(self.satellite.charge) / max_charge, 0, 1) if max_charge > 0 else 0
            if charge_t > 0.05:
                if charge_t > 0.8:
                    eq_text = self.font.render("Status:  EQUILIBRIUM", True, (100, 220, 100))
                else:
                    eq_text = self.font.render("Status:  charging \u2193", True, (220, 180, 80))
                self.screen.blit(eq_text, (x, y))
                y += line_h

        y += int(10 * SCALE / 2)

        # Legend
        pygame.draw.line(self.screen, GRAY, (x, y), (x + self.panel_w - int(30 * SCALE), y), 1)
        y += med_gap

        legend_r = int(6 * SCALE / 2)
        pygame.draw.circle(self.screen, ELECTRON_COLOR, (x + legend_r + 2, y + legend_r + 2), legend_r)
        self.screen.blit(self.font.render("Electron (hot, fast)", True, ELECTRON_COLOR), (x + int(22 * SCALE / 2), y))
        y += int(26 * SCALE / 2)

        pygame.draw.circle(self.screen, PROTON_COLOR, (x + legend_r + 2, y + legend_r + 2), legend_r)
        self.screen.blit(self.font.render("Proton (cold, slow)", True, PROTON_COLOR), (x + int(22 * SCALE / 2), y))
        y += int(26 * SCALE / 2)

        glow_r = int(8 * SCALE / 2)
        pygame.draw.circle(self.screen, (60, 120, 255), (x + glow_r + 1, y + glow_r + 1), glow_r, 2)
        self.screen.blit(self.font.render("Repulsive glow (V ∝ q/r)", True, (130, 180, 255)), (x + int(26 * SCALE / 2), y))
        y += int(26 * SCALE / 2)

        # Controls & credit box (bottom-right)
        ctrl_text = self.font.render("SPC:Pause  R:Reset  D:Discharge  S:Settings  ESC:Quit", True, WHITE)
        credit_text = self.font_small.render("built by Jojo with ThoughtMachine", True, (180, 180, 190))
        pad = int(10 * SCALE / 2)
        gap = int(4 * SCALE / 2)
        bw = max(ctrl_text.get_width(), credit_text.get_width()) + pad * 2
        bh = ctrl_text.get_height() + gap + credit_text.get_height() + pad * 2
        bx = SCREEN_WIDTH - bw - int(20 * SCALE)
        by = SCREEN_HEIGHT - bh - int(10 * SCALE / 2)
        pygame.draw.rect(self.screen, (60, 60, 72), (bx, by, bw, bh))
        pygame.draw.rect(self.screen, (140, 140, 150), (bx, by, bw, bh), 1)
        self.screen.blit(ctrl_text, (bx + pad, by + pad))
        self.screen.blit(credit_text, (bx + pad, by + pad + ctrl_text.get_height() + gap))

    def draw_charge_meter(self):
        """Vertical charge bar with voltage labels."""
        bar_x = SCREEN_WIDTH - int(60 * SCALE / 2)
        bar_y = int(40 * SCALE / 2)
        bar_w = int(30 * SCALE / 2)
        bar_h = int(220 * SCALE / 2)

        # Title
        title = self.font.render("CHARGE", True, GRAY)
        tr = title.get_rect(centerx=bar_x + bar_w // 2, top=int(20 * SCALE / 2))
        self.screen.blit(title, tr)

        # Background
        pygame.draw.rect(self.screen, DARK_GRAY, (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(self.screen, GRAY, (bar_x, bar_y, bar_w, bar_h), 1)

        # Fill
        max_charge = self.slider_value_by_label("Max charge") or MAX_CHARGE
        charge_t = clamp(abs(self.satellite.charge) / max_charge, 0, 1) if max_charge > 0 else 0
        if self.satellite.charge < 0 and charge_t > 0:
            fill_h = int(charge_t * (bar_h - 2))
            for i in range(fill_h):
                y_pos = bar_y + bar_h - 1 - i
                t = i / bar_h
                r = int(30 + 70 * t)
                g = int(60 + 100 * t)
                b = int(120 + 135 * t)
                pygame.draw.line(self.screen, (r, g, b),
                                 (bar_x + 1, y_pos), (bar_x + bar_w - 2, y_pos))

        # Ticks at 25%, 50%, 75%
        for frac, lbl in [(0.25, '25'), (0.50, '50'), (0.75, '75')]:
            y_tick = bar_y + bar_h - int(frac * bar_h)
            pygame.draw.line(self.screen, GRAY,
                             (bar_x + bar_w, y_tick), (bar_x + bar_w + int(8 * SCALE / 2), y_tick), 1)
            t_text = self.font.render(lbl, True, GRAY)
            self.screen.blit(t_text, (bar_x + bar_w + int(12 * SCALE / 2), y_tick - int(10 * SCALE / 2)))

        # Labels
        lbl0 = self.font.render("0", True, GRAY)
        lbl_neg = self.font.render("-", True, (100, 180, 255))
        self.screen.blit(lbl0, (bar_x + bar_w // 2 - int(8 * SCALE / 2), bar_y - int(4 * SCALE / 2)))


    def draw_charge_graph(self):
        """Draw a rolling 60-second graph of satellite charge, sampled every 0.5s.

        The graph sits in the lower-left corner, showing charge over time.
        Y-axis is fixed at 0–5 so the charging curve has visible vertical amplitude.
        """
        margin = int(25 * SCALE / 2)

        # Graph position — lower-left corner
        gx = margin
        gy = SCREEN_HEIGHT - margin - GRAPH_H
        gw = GRAPH_W
        gh = GRAPH_H

        # Background
        graph_bg = pygame.Surface((gw, gh), pygame.SRCALPHA)
        graph_bg.fill((10, 10, 12, 210))
        self.screen.blit(graph_bg, (gx, gy))
        pygame.draw.rect(self.screen, GRAY, (gx, gy, gw, gh), 1)

        # Title
        title = self.font_small.render("CHARGE HISTORY (last 60 s)", True, GRAY)
        self.screen.blit(title, (gx + int(8 * SCALE / 2), gy + int(6 * SCALE / 2)))

        if len(self.charge_history) < 2:
            # Not enough data yet
            hint = self.font_small.render("Collecting data...", True, DARK_GRAY)
            hr = hint.get_rect(center=(gx + gw // 2, gy + gh // 2))
            self.screen.blit(hint, hr)
            return

        # Plot area (inset from panel edges)
        plot_x = gx + int(40 * SCALE / 2)
        plot_y = gy + int(32 * SCALE / 2)
        plot_w = gw - int(50 * SCALE / 2)
        plot_h = gh - int(44 * SCALE / 2)

        # Fixed y-range: 0–5 for visible vertical action
        y_range = 5.0

        # Horizontal grid lines at 0, 1, 2, 3, 4, 5
        for val in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0):
            frac = val / y_range
            grid_y = plot_y + plot_h - int(frac * plot_h)
            pygame.draw.line(self.screen, DARK_GRAY, (plot_x, grid_y), (plot_x + plot_w, grid_y), 1)
            lbl = self.font_small.render(f"{val:.0f}", True, DARK_GRAY)
            self.screen.blit(lbl, (plot_x - lbl.get_width() - int(4 * SCALE / 2),
                                   grid_y - lbl.get_height() // 2))

        # Draw the charge curve (absolute value, since charge is negative)
        n = len(self.charge_history)
        points = []
        for i, val in enumerate(self.charge_history):
            x = plot_x + (i / (GRAPH_MAX_SAMPLES - 1)) * plot_w
            fraction = clamp(abs(val) / y_range, 0, 1)
            y = plot_y + plot_h - int(fraction * plot_h)
            points.append((x, y))

        # Draw the curve (blue line, 2px wide)
        if len(points) >= 2:
            pygame.draw.lines(self.screen, (80, 160, 255), False, points, 2)

        # Zero reference line
        zero_y = plot_y + plot_h
        pygame.draw.line(self.screen, (60, 60, 70), (plot_x, zero_y), (plot_x + plot_w, zero_y), 1)

        # Time labels on x-axis (every 10 seconds)
        for sec in range(0, GRAPH_TIME_WINDOW + 1, 10):
            i = int(sec * 60 / GRAPH_SAMPLE_INTERVAL)
            if i < GRAPH_MAX_SAMPLES:
                tx = plot_x + (i / (GRAPH_MAX_SAMPLES - 1)) * plot_w
                t_label = self.font_small.render(f"-{GRAPH_TIME_WINDOW - sec}s", True, DARK_GRAY)
                self.screen.blit(t_label, (tx - t_label.get_width() // 2,
                                           plot_y + plot_h + int(4 * SCALE / 2)))

        # Current value marker on the right edge
        if self.charge_history:
            last_val = self.charge_history[-1]
            frac = clamp(abs(last_val) / y_range, 0, 1)
            marker_y = plot_y + plot_h - int(frac * plot_h)
            # Small circle at the latest point
            if points:
                pygame.draw.circle(self.screen, (150, 200, 255),
                                   (int(points[-1][0]), int(points[-1][1])), 4)


    def draw_settings_panel(self):
        """Draw the interactive settings panel (right side)."""
        if not self.show_settings:
            return

        # Position: right side, vertically centred
        px = SCREEN_WIDTH - self.settings_w - int(30 * SCALE / 2)
        py = (SCREEN_HEIGHT - self.settings_h) // 2

        # Draw panel background
        self.settings_panel.fill((15, 15, 20, 235))
        self.screen.blit(self.settings_panel, (px, py))

        # Title
        title = self.font_title.render("SETTINGS", True, WHITE)
        self.screen.blit(title, (px + int(18 * SCALE / 2), py + int(18 * SCALE / 2)))
        pygame.draw.line(self.screen, GRAY,
                         (px + int(18 * SCALE / 2), py + int(42 * SCALE / 2)),
                         (px + self.settings_w - int(18 * SCALE / 2), py + int(42 * SCALE / 2)), 1)

        # Draw sliders
        slider_spacing = int(60 * SCALE)
        for i, slider in enumerate(self.sliders):
            # Adjust slider screen position based on panel position
            slider.rect.x = px + int(18 * SCALE / 2)
            slider.rect.y = py + int(52 * SCALE / 2) + i * slider_spacing
            slider.draw(self.screen, self.font_small)

        # Discharge button — below sliders, centred horizontally
        self.discharge_btn.rect.x = px + (self.settings_w - self.discharge_btn.rect.w) // 2
        self.discharge_btn.rect.y = py + int(52 * SCALE / 2) + 6 * slider_spacing + int(20 * SCALE / 2)
        self.discharge_btn.draw(self.screen, self.font)


        # Hint
        hint = self.font_small.render("Press S to close", True, DARK_GRAY)
        self.screen.blit(hint, (px + int(18 * SCALE / 2), py + self.settings_h - int(30 * SCALE / 2)))

    def run(self):
        settings_panel_rect = None

        while self.running:
            # Events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        self.running = False
                    elif event.key == pygame.K_SPACE:
                        self.paused = not self.paused
                    elif event.key == pygame.K_r:
                        self.reset()
                    elif event.key == pygame.K_d:
                        self.discharge()
                    elif event.key == pygame.K_s:
                        self.show_settings = not self.show_settings
                        if not self.show_settings:
                            self.active_slider = None

                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1 and self.show_settings:
                        mx, my = event.pos
                        # Check if click is on the discharge button
                        if self.discharge_btn.contains(mx, my):
                            self.discharge()
                        else:
                            # Check if click is on any slider
                            for slider in self.sliders:
                                if slider.contains(mx, my):
                                    slider.dragging = True
                                    slider.set_from_mouse(mx)
                                    self.active_slider = slider
                                    break

                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1:
                        for slider in self.sliders:
                            slider.dragging = False
                        self.active_slider = None

                elif event.type == pygame.MOUSEMOTION:
                    if self.active_slider is not None and self.active_slider.dragging:
                        mx, _ = event.pos
                        self.active_slider.set_from_mouse(mx)
                    # Button hover tracking
                    if self.show_settings:
                        self.discharge_btn.hover = self.discharge_btn.contains(*event.pos)

            self.update()

            # --- Draw ---
            self.screen.fill(BACKGROUND_COLOR)

            # 1. Glow aura BEHIND the satellite and particles
            glow_rad = self.slider_value_by_label("Glow radius") or 1.0
            self.satellite.draw_potential_glow(self.screen, radius_mult=glow_rad)

            # 2. Satellite body (solid rectangle)
            self.satellite.draw(self.screen)

            # 3. Particles — on top of the glow so they remain clearly visible
            for p in self.particles:
                p.draw(self.screen)

            # 4. Statistical outflow electrons
            for o in self.outflow:
                t = o['life'] / o['max_life']
                alpha = int(t * 200)
                r = int(o['radius'] * t)
                color = (50, 100 + int(t * 155), 255, alpha)
                surf = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
                pygame.draw.circle(surf, color, (r, r), r)
                self.screen.blit(surf, (int(o['x'] - r), int(o['y'] - r)))

            self.draw_info_panel()
            self.draw_charge_meter()
            self.draw_charge_graph()
            self.draw_settings_panel()

            # Pause overlay
            if self.paused:
                s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                s.fill((0, 0, 0, 120))
                self.screen.blit(s, (0, 0))
                txt = self.font_title.render("PAUSED", True, WHITE)
                r = txt.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
                self.screen.blit(txt, r)

            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit()

    def discharge(self):
        """Discharge the satellite — set charge to zero without resetting particles."""
        self.satellite.charge = 0
        self.outflow.clear()
        # Also reset absorption counters so the charge display is consistent
        self.absorption = {'electron': 0, 'proton': 0}

    def reset(self):
        self.particles.clear()
        self.satellite.charge = 0
        self.absorption = {'electron': 0, 'proton': 0}
        self.outflow.clear()
        self.frame = 0
        self.charge_history.clear()
        self.graph_sample_counter = 0


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == '__main__':
    sim = Simulation()
    sim.run()

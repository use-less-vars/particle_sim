# Satellite Charging Simulation — Engineering Report

**Date:** 2026-05-16
**File:** `satellite_charging.py` (889 lines)
**Author:** Simulation Engineering Team

---

## 1. Executive Summary

This is a 2D scientific animation built with **Pygame** that simulates how spacecraft
develop a negative electrical charge in orbit (the "floating potential" phenomenon).
Hot electrons from the plasma preferentially strike the satellite, building up a
negative charge that repels further electrons until a dynamic equilibrium is reached.

The simulation supports real-time parameter adjustment via a settings panel with
6 sliders, a discharge button, keyboard controls, and a charge meter. A clean-up
pass was performed to remove duplicate code and fix structural issues.

---

## 2. Architecture Overview

### 2.1 Visual Scaling

```
SCALE = 2.0   — applied as multiplier to all sizes, margins, and positions
```

All dimensions use `SCALE` consistently so the simulation can be resized by changing
this single constant. Half-scale (`SCALE / 2`) is used for post-multiply fine-tuning.

### 2.2 Class Hierarchy

```
clamp()                          — helper: constrain value to [lo, hi]
maxwellian_velocity(v_mp)        — helper: sample 2D Maxwell-Boltzmann velocities

Slider                           — UI widget (horizontal track + handle)
  ├── __init__(x, y, w, label, min, max, default, step, fmt)
  ├── value (property)
  ├── fraction (property)
  ├── set_from_mouse(mx)
  ├── contains(mx, my)
  ├── track_rect()
  ├── handle_x()
  └── draw(surface, font)

Button                           — UI widget (clickable rectangle)
  ├── __init__(x, y, w, h, label, color, hover_color)
  ├── contains(mx, my)
  └── draw(surface, font)

Particle                         — simulation particle (electron or proton)
  ├── __init__(x, y, type, vx, vy)
  ├── update(ax, ay)              — semi-implicit Euler integration
  ├── off_screen(w, h, margin)
  └── draw(surface)

Satellite                        — the spacecraft body
  ├── __init__(screen_w, screen_h)
  ├── _build_glow_gradient()      — pre-computed radial gradient surface
  ├── rect (property)
  ├── charge_ratio (property)
  ├── potential_at(x, y)         — Coulomb potential V = k·Q/(r+ε)
  ├── move()
  ├── draw_potential_glow(surface, radius_mult)
  └── draw(surface)

Simulation                       — main simulation controller
  ├── __init__()
  ├── slider_value_by_label()
  ├── spawn_particle()
  ├── handle_absorption()
  ├── update()                   — physics tick
  ├── draw_info_panel()
  ├── draw_charge_meter()
  ├── draw_settings_panel()
  ├── run()                      — main game loop
  ├── discharge()                — NEW: zero the charge, keep particles
  └── reset()                    — clear everything
```

### 2.3 Render Order (back to front)

```
1. Background fill (near-white #f5f5f5)
2. Potential glow aura (blue radial gradient, behind everything)
3. Satellite body (light gray rectangle)
4. Particles (electrons blue, protons red)
5. Statistical outflow electrons (fading blue circles)
6. UI panels:
   a. Info panel (top-left: charge, counts, rates)
   b. Charge meter (vertical bar, right edge)
   c. Settings panel (right side, toggle with S)
7. Pause overlay (semi-transparent black, if paused)
```

---

## 3. Physics Model

### 3.1 Particle Velocities

Each particle gets initial velocity from a **2D Maxwell-Boltzmann distribution**:

```python
def maxwellian_velocity(v_mp):
    sigma = v_mp
    vx = random.gauss(0, sigma)
    vy = random.gauss(0, sigma)
    return vx, vy
```

- **Electrons**: v_mp = 8.0 px/frame (hot, fast)
- **Protons**: v_mp = 0.2 px/frame (cold, slow)

The mass ratio is derived from the velocity ratio:
- Electron mass = 1.0
- Proton mass = 160.0  (approx 8.0 / 0.2 x mass_ratio_factor)

### 3.2 Coulomb Force

```
F = k * Q_satellite * q_particle / (r^2 + epsilon^2)^(3/2)

Where:
  k  = Coulomb constant (default 5000, adjustable 100-20000)
  Q  = satellite charge (negative as simulation runs)
  q  = particle charge (-1 for electron, +1 for proton)
  epsilon  = softening length (40 px, prevents singularity)
```

The force is repulsive for like charges (electron + negative satellite -> repelled)
and attractive for opposite charges (proton + negative satellite -> attracted),
which is the key physics driving the floating potential equilibrium.

### 3.3 Absorption

When a particle's (x, y) collides with the satellite's rect, it is absorbed:
- **Electron** adds `charge_per_hit` (default 0.05) to satellite charge
- **Proton** subtracts `charge_per_hit` (adds positive charge)
- Charge is clamped to [-max_charge, max_charge]

### 3.4 Statistical Outflow

When the satellite is negatively charged, a visual "outflow" of electrons is
rendered -- these are purely cosmetic particles that fly outward from the
satellite surface. They represent electrons being repelled by the Coulomb field.

- Number per frame scales with charge_ratio^2 x 20
- Each has a random direction, speed, lifetime, and radius
- Fade out as their life decreases

---

## 4. UI / Interaction

### 4.1 Keyboard Controls

| Key      | Action                         |
|----------|--------------------------------|
| ESC / Q  | Quit                           |
| Space    | Pause / Resume                 |
| R        | Reset (clear all particles)    |
| **D**    | **Discharge (charge -> 0)**    |
| S        | Toggle settings panel          |

### 4.2 Settings Panel (6 sliders)

| Slider            | Range         | Default | Description                       |
|-------------------|---------------|---------|-----------------------------------|
| Electron speed    | 0.5 - 20.0    | 8.0     | Most probable speed for electrons |
| Proton speed      | 0.05 - 5.0    | 0.2     | Most probable speed for protons   |
| Coulomb constant  | 100 - 20000   | 5000    | Strength of Coulomb repulsion     |
| Glow radius       | 0.2 - 3.0     | 1.0     | Multiplier for glow aura size     |
| Charge per hit    | 0.005 - 0.5   | 0.05    | Charge increment per absorption   |
| Max charge        | 50 - 800      | 400     | Visual range for charge           |

### 4.3 Discharge Button

- Located below the sliders in the settings panel
- Label: **DISCHARGE**
- Color: Blue (40, 120, 200), hover: lighter blue (60, 160, 255)
- Click or press **D** to discharge

---

## 5. Discharge Feature Details

### 5.1 Behaviour

```python
def discharge(self):
    self.satellite.charge = 0
    self.outflow.clear()
    self.absorption = {'electron': 0, 'proton': 0}
```

- Sets satellite charge to **0**
- Clears the cosmetic outflow particles
- Resets absorption counters (for display consistency)
- **Does NOT** clear simulation particles -- they continue orbiting/deflecting
- The Coulomb repulsion immediately drops to zero, so particles move ballistically

### 5.2 Use Cases

- **Reset experiment**: Discharge the satellite without losing particle population
- **Compare behaviour**: See how charge builds up from zero with existing particles
- **Visual feedback**: The glow aura vanishes instantly, outflow stops, charge meter drops

### 5.3 Trigger Points

| Trigger      | Code Location                      |
|--------------|------------------------------------|
| **D** key    | run() -- KEYDOWN handler           |
| Button click | run() -- MOUSEBUTTONDOWN handler   |

---

## 6. Code Cleanup Summary

The following issues were found and fixed during maintenance:

| Issue | Location | Fix |
|-------|----------|-----|
| Triple self.discharge_btn creation | __init__ lines 437-470 | Removed 2 redundant blocks |
| Duplicate slider array | __init__ lines 418-431 | Removed old slider array |
| discharge() inside run() while-loop | ~line 864 | Moved to class-level method |
| Duplicate elif event.key == K_r | ~line 781 | Removed empty elif |
| Duplicate slider MOUSEBUTTONDOWN handler | ~line 807 | Removed redundant block |
| Duplicate slider MOUSEMOTION handler | ~line 821 | Removed redundant block |
| ctrl_rect used before assignment | draw_info_panel ~line 683 | Added ctrl_rect = ctrl.get_rect() |
| Duplicate controls hint line | draw_info_panel ~line 680 | Removed outdated hint |
| Duplicate docstring lines | Module header | Removed duplicates |

---

## 7. File Summary

```
File:     satellite_charging.py
Lines:    889
Classes:  5 (Slider, Button, Particle, Satellite, Simulation)
Methods:  35
Functions: 2 (clamp, maxwellian_velocity)
Imports:  4 (math, pygame, random, sys)
```

---

*End of Engineering Report*

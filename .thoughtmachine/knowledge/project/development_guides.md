# Development Guides

Coding conventions, setup instructions, and development workflows.

## Current Status
- No guides recorded yet.

## Setup
(To be populated)

## Conventions
(To be populated)

## Workflows
(To be populated)

## 2026-05-13 — The satellite charging simulation was converted from absorpt...

The satellite charging simulation was converted from absorption sparks to statistical outflow emission. All 5 remaining edits applied successfully: (1) self.sparks → self.outflow in __init__, (2) removed _spawn_outflow_sparks calls from handle_absorption(), (3) replaced spark update with statistical outflow + update in update(), (4) draw_potential_hill → draw_potential_glow + outflow particles in draw(), (5) legend updated to "Repulsive glow". File compiles without errors.

## 2026-05-13 — Enhanced `draw_potential_glow()` — lightbulb effect now has ...

Enhanced `draw_potential_glow()` — lightbulb effect now has quadratic falloff (sharper centre peak), higher alpha (up to 220 vs 100), and richer centre colours ((150, 220, 255) at max vs (20, 200, 255)). At low charge: faint diffuse halo. At high charge: large intense glow with deep bright core fading outward.

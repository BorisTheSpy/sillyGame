"""Super Brainrot Box — a Super Crate Box tribute.

Player: Tralalero Tralala (blue shark on three legs).
Enemies: Clash Royale Mega Knights in three flavors.
Grab crates, get a random weapon, survive.
"""

from __future__ import annotations

import json
import math
import os
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pygame

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCREEN_W, SCREEN_H = 960, 640
FPS = 60

GRAVITY = 0.6
FAST_FALL_MULT = 1.4  # gravity multiplier when falling or after releasing jump
JUMP_V = -12.0  # initial impulse
JUMP_HOLD_ACCEL = 0.35  # upward boost each frame while holding
JUMP_HOLD_MAX_FRAMES = 12  # max frames to apply hold boost
JETBOOTS_ACCEL = 0.85
JETBOOTS_MAX_VY = -8.0
MAX_FALL = 14.0
MOVE_SPEED = 5.6
GROUND_ACCEL = 0.9
AIR_ACCEL = 0.45
GROUND_FRICTION = 0.65
COYOTE_FRAMES = 6
JUMP_BUFFER_FRAMES = 6

DOUBLE_JUMP_KILLS = 7
AVATAR_KILLS = 15
AVATAR_DURATION = 600  # 10 seconds at 60 FPS
AVATAR_RANGE = 220
DOUBLE_JUMP_CHARGES = 10
JETBOOTS_KILLS = 20
SAHUR_KILLS = 50

# colors — sky / mountains / clouds / waterfall
SKY_TOP = (120, 185, 235)
SKY_BOTTOM = (215, 235, 250)
CLOUD = (252, 252, 255)
CLOUD_SHADE = (220, 226, 238)
MOUNTAIN_BACK = (118, 132, 152)
MOUNTAIN_MID = (92, 128, 108)
MOUNTAIN_FRONT = (64, 98, 76)
MOUNTAIN_SNOW = (245, 248, 252)
WATERFALL_TOP = (185, 220, 240)
WATERFALL_MID = (130, 190, 230)
WATERFALL_FOAM = (250, 252, 255)

PLATFORM_FILL = (92, 66, 42)
PLATFORM_EDGE = (58, 40, 24)
PIT_COLOR = (12, 8, 20)
TEXT_COLOR = (240, 236, 255)
ACCENT = (255, 210, 90)
DANGER = (240, 84, 84)

# tralalero shark palette (grey shark on blue-white sneakers)
SHARK_BACK = (72, 82, 92)
SHARK_MID = (112, 122, 132)
SHARK_BELLY = (200, 208, 214)
SHARK_DARK = (48, 56, 66)
SNEAKER_BLUE = (58, 110, 200)
SNEAKER_WHITE = (244, 248, 252)
SNEAKER_SOLE = (230, 234, 240)
SHARK_TOOTH = (250, 250, 250)
EYE_WHITE = (250, 250, 250)
EYE_BLACK = (20, 20, 20)

# mega knight palette (grey plate, mace, blue gem)
MK_PLATE_LIGHT = (165, 170, 178)
MK_PLATE = (138, 144, 152)
MK_PLATE_DARK = (80, 86, 94)
MK_FLESH = (230, 178, 170)
MK_GOLD = (232, 198, 82)
MK_MACE = (140, 142, 150)
MK_MACE_DARK = (60, 62, 70)
MK_GEM = (80, 160, 235)
MK_GEM_LIGHT = (170, 220, 250)
MK_GEM_DARK = (38, 92, 160)
MK_DARK = (30, 32, 40)  # kept for wings

# tung-tung-tung sahur palette (wooden log with bat)
WOOD_LIGHT = (178, 124, 72)
WOOD_MID = (142, 92, 48)
WOOD_DARK = (96, 60, 28)
WOOD_RING = (62, 38, 16)
BAT_WOOD = (196, 150, 96)
BAT_SHADE = (140, 96, 56)

# bombardillo palette
BOMB_BODY = (58, 72, 45)
BOMB_BELLY = (94, 108, 72)
BOMB_CROC = (76, 120, 60)
BOMB_CROC_DARK = (40, 76, 38)
BOMB_TAIL = (232, 198, 82)
BOMB_STRIPE = (210, 180, 70)
BOMB_ROUNDEL = (30, 60, 140)
BOMB_WHITE = (245, 248, 252)
BOMB_CANOPY = (30, 34, 40)

# crate palette
CRATE_FILL = (205, 150, 60)
CRATE_EDGE = (120, 75, 20)
CRATE_STRAP = (70, 45, 14)
CRATE_Q = (255, 255, 255)

SAVE_PATH = Path.home() / ".super_brainrot_box_highscore"
UNLOCKS_PATH = Path.home() / ".super_brainrot_box_unlocks"


# ---------------------------------------------------------------------------
# Level geometry
# ---------------------------------------------------------------------------

# A platform: (x, y, width, height, solid_side)
# solid_side is 'all' for floor (player can't drop through) or 'top' for one-way

MAPS: dict[str, dict] = {
    "original": {
        "name": "Original Hilltop",
        "description": "The classic stage: one pit, seven platforms.",
        "platforms": [
            # floor with pit in the middle (pit x: 400..560)
            (0, 600, 400, 40, "all"),
            (560, 600, 400, 40, "all"),
            # mid platforms
            (80, 490, 220, 16, "top"),
            (660, 490, 220, 16, "top"),
            # center-high platform
            (340, 380, 280, 16, "top"),
            # top-corner platforms
            (80, 250, 200, 16, "top"),
            (680, 250, 200, 16, "top"),
        ],
        "pit": (400, 600, 160, 40),
        "enemy_spawn": (SCREEN_W // 2, 40),
    },
}


MODES: dict[str, dict] = {
    "classic": {
        "name": "Classic",
        "description": "Endless waves. One life. Grab crates.",
        "enemy_spawn_rate": 1.0,
        "starting_weapon": "Pistol",
    },
}


def make_platform_rects(map_id: str):
    return [
        (pygame.Rect(x, y, w, h), side)
        for (x, y, w, h, side) in MAPS[map_id]["platforms"]
    ]


# ---------------------------------------------------------------------------
# Sprite generation (procedural pixel art)
# ---------------------------------------------------------------------------


def make_tralalero(facing_right: bool = True, frame: int = 0) -> pygame.Surface:
    """Tralalero Tralala: grey shark on three chunky blue-and-white sneakers."""
    w, h = 44, 48
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    # per-leg vertical bob cycles (4-frame walk)
    leg_cycle = [
        [0, -1, 0, 1],
        [0, 1, 0, -1],
        [0, -1, 0, 1],
    ]
    tail_off = [0, -1, 0, 1][frame % 4]

    # body ellipse (elongated horizontally), side-to-side spans x=4..40
    body = pygame.Rect(4, 8, 36, 22)
    pygame.draw.ellipse(surf, SHARK_MID, body)
    # back shading (upper half)
    back = pygame.Rect(4, 8, 36, 11)
    pygame.draw.ellipse(surf, SHARK_BACK, back)
    # belly highlight
    belly = pygame.Rect(7, 18, 30, 11)
    pygame.draw.ellipse(surf, SHARK_BELLY, belly)

    # dorsal fin (top)
    pygame.draw.polygon(surf, SHARK_BACK, [(20, 10), (24, 2), (28, 10)])
    pygame.draw.polygon(surf, SHARK_DARK, [(23, 8), (24, 4), (26, 8)])

    # tail fin (opposite facing) — bobs with frame
    t = tail_off
    if facing_right:
        pygame.draw.polygon(surf, SHARK_BACK, [(4, 14), (-2, 6 + t), (0, 20 + t), (4, 22)])
        pygame.draw.polygon(surf, SHARK_MID, [(4, 14), (1, 10 + t), (2, 20 + t), (4, 22)])
    else:
        pygame.draw.polygon(surf, SHARK_BACK, [(40, 14), (46, 6 + t), (44, 20 + t), (40, 22)])
        pygame.draw.polygon(surf, SHARK_MID, [(40, 14), (43, 10 + t), (42, 20 + t), (40, 22)])

    # side fin underneath
    if facing_right:
        pygame.draw.polygon(surf, SHARK_BACK, [(20, 26), (28, 25), (24, 32)])
    else:
        pygame.draw.polygon(surf, SHARK_BACK, [(24, 26), (16, 25), (20, 32)])

    # mouth — open jaw with teeth
    if facing_right:
        jaw_pts = [(32, 20), (39, 20), (38, 25), (32, 24)]
        teeth_xs = (33, 35, 37)
    else:
        jaw_pts = [(12, 20), (5, 20), (6, 25), (12, 24)]
        teeth_xs = (7, 9, 11)
    pygame.draw.polygon(surf, SHARK_DARK, jaw_pts)
    for tx in teeth_xs:
        pygame.draw.polygon(
            surf, SHARK_TOOTH, [(tx - 1, 20), (tx + 1, 20), (tx, 23)]
        )

    # eye
    eye_x = 30 if facing_right else 14
    pygame.draw.circle(surf, EYE_WHITE, (eye_x, 15), 3)
    pygame.draw.circle(surf, EYE_BLACK, (eye_x + (1 if facing_right else -1), 15), 2)

    # gill lines
    gill_base_x = 24 if facing_right else 20
    for i in range(2):
        gx = gill_base_x + (i * 2 if facing_right else -i * 2)
        pygame.draw.line(surf, SHARK_DARK, (gx, 17), (gx, 22), 1)

    # three legs + chunky blue/white sneakers — each leg/sneaker bobs per frame
    leg_top_base = 28
    leg_xs = (12, 22, 32)
    for i, lx in enumerate(leg_xs):
        off = leg_cycle[i][frame % 4]
        leg_top = leg_top_base + off
        pygame.draw.rect(surf, SHARK_MID, (lx - 2, leg_top, 4, 8))
        pygame.draw.rect(surf, SHARK_BACK, (lx - 2, leg_top, 1, 8))
    for i, sx in enumerate(leg_xs):
        off = leg_cycle[i][frame % 4]
        pygame.draw.rect(surf, SNEAKER_BLUE, (sx - 5, 37 + off, 10, 5), border_radius=2)
        pygame.draw.rect(surf, SNEAKER_WHITE, (sx - 5, 41 + off, 10, 4), border_radius=1)
        pygame.draw.rect(surf, SNEAKER_SOLE, (sx - 5, 44 + off, 10, 2))
        pygame.draw.line(surf, SNEAKER_WHITE, (sx - 4, 39 + off), (sx + 3, 39 + off), 1)

    return surf


def make_mega_knight(kind: str, frame: int = 0) -> pygame.Surface:
    """Kind: 'small', 'big', or 'flying'. Grey-plate knight with mace + blue gem."""
    if kind == "small":
        w, h = 34, 36
        scale = 1.0
    elif kind == "big":
        w, h = 52, 58
        scale = 1.6
    else:  # flying
        w, h = 40, 36
        scale = 1.0

    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    # frame cadence: alternate legs; wings spread/tuck; mace bob
    f = frame % 4
    leg_left_off = [0, 1, 0, -1][f]
    leg_right_off = [0, -1, 0, 1][f]
    mace_off = [0, -1, 0, 1][f]
    wings_spread = f % 2 == 0

    def s(n):
        return int(n * scale)

    cx = w // 2

    # bat wings for flying variant (behind body) — flap between spread/tucked
    if kind == "flying":
        if wings_spread:
            pygame.draw.polygon(
                surf, MK_DARK, [(8, 14), (0, 6), (2, 18), (8, 22)]
            )
            pygame.draw.polygon(
                surf, MK_PLATE_DARK, [(8, 14), (3, 10), (5, 18), (8, 22)]
            )
            pygame.draw.polygon(
                surf, MK_DARK, [(w - 8, 14), (w, 6), (w - 2, 18), (w - 8, 22)]
            )
            pygame.draw.polygon(
                surf, MK_PLATE_DARK, [(w - 8, 14), (w - 3, 10), (w - 5, 18), (w - 8, 22)]
            )
        else:
            # tucked wings — smaller, higher
            pygame.draw.polygon(
                surf, MK_DARK, [(8, 14), (3, 10), (5, 18), (8, 20)]
            )
            pygame.draw.polygon(
                surf, MK_PLATE_DARK, [(8, 14), (5, 12), (6, 17), (8, 20)]
            )
            pygame.draw.polygon(
                surf, MK_DARK, [(w - 8, 14), (w - 3, 10), (w - 5, 18), (w - 8, 20)]
            )
            pygame.draw.polygon(
                surf, MK_PLATE_DARK, [(w - 8, 14), (w - 5, 12), (w - 6, 17), (w - 8, 20)]
            )

    # helmet (bucket helm)
    helm_w = s(14)
    helm_h = s(12)
    helm_rect = pygame.Rect(cx - helm_w // 2, s(2), helm_w, helm_h)
    pygame.draw.rect(surf, MK_PLATE_DARK, helm_rect, border_radius=2)
    helm_inner = helm_rect.inflate(-2, -2)
    pygame.draw.rect(surf, MK_PLATE, helm_inner, border_radius=2)
    # narrow eye slit
    slit_h = max(1, s(2))
    slit = pygame.Rect(
        helm_rect.x + s(2), helm_rect.y + helm_h // 2 - slit_h // 2,
        helm_rect.w - s(4), slit_h,
    )
    pygame.draw.rect(surf, (12, 14, 18), slit)

    # pink flesh bit at neck (visible below helmet)
    neck_rect = pygame.Rect(cx - s(3), helm_rect.bottom - 1, s(6), s(2))
    pygame.draw.rect(surf, MK_FLESH, neck_rect)

    # body armor (torso)
    body_w = s(18)
    body_h = s(16)
    body_rect = pygame.Rect(cx - body_w // 2, helm_rect.bottom + s(1), body_w, body_h)
    pygame.draw.rect(surf, MK_PLATE_DARK, body_rect, border_radius=2)
    body_inner = body_rect.inflate(-s(3), -s(3))
    pygame.draw.rect(surf, MK_PLATE, body_inner, border_radius=2)
    # shoulder highlights
    pygame.draw.rect(
        surf, MK_PLATE_LIGHT,
        (body_rect.x + 1, body_rect.y + 1, s(3), s(3)),
    )
    pygame.draw.rect(
        surf, MK_PLATE_LIGHT,
        (body_rect.right - s(4), body_rect.y + 1, s(3), s(3)),
    )
    # yellow emblem on chest
    emblem = pygame.Rect(cx - s(2), body_rect.centery - s(1), s(4), s(4))
    pygame.draw.rect(surf, MK_GOLD, emblem)
    pygame.draw.rect(surf, MK_PLATE_DARK, emblem, 1)

    # greaves (legs) — animate each leg independently
    leg_top = body_rect.bottom
    leg_h = s(6)
    leg_w = s(4)
    gap = s(2)
    leg_positions = (cx - leg_w - gap // 2, cx + gap // 2)
    leg_offs = (leg_left_off, leg_right_off)
    for lx, off in zip(leg_positions, leg_offs):
        pygame.draw.rect(surf, MK_PLATE_DARK, (lx, leg_top + off, leg_w, leg_h))
        pygame.draw.rect(surf, MK_PLATE, (lx + 1, leg_top + off, leg_w - 2, leg_h - 2))
    # boots
    for lx, off in zip(
        (cx - leg_w - gap // 2 - 1, cx + gap // 2 - 1), leg_offs
    ):
        pygame.draw.rect(
            surf, (40, 42, 48), (lx, leg_top + leg_h - 2 + off, leg_w + 2, s(3))
        )

    # LEFT hand: blue gem / crystal
    gem_cx = body_rect.left - s(3)
    gem_cy = body_rect.centery
    gem = [
        (gem_cx, gem_cy - s(4)),
        (gem_cx + s(3), gem_cy - s(1)),
        (gem_cx + s(1), gem_cy + s(3)),
        (gem_cx - s(3), gem_cy - s(1)),
    ]
    pygame.draw.polygon(surf, MK_GEM, gem)
    pygame.draw.polygon(surf, MK_GEM_DARK, gem, 1)
    # gem highlight
    pygame.draw.polygon(
        surf, MK_GEM_LIGHT,
        [
            (gem_cx, gem_cy - s(4)),
            (gem_cx + s(1), gem_cy - s(2)),
            (gem_cx - s(1), gem_cy - s(2)),
        ],
    )

    # RIGHT hand: spiked mace (bobs with frame)
    mace_cx = body_rect.right + s(3)
    mace_cy = body_rect.centery - s(1) + mace_off
    mace_r = s(4)
    # handle
    pygame.draw.line(
        surf, MK_MACE_DARK,
        (body_rect.right, body_rect.centery + 1),
        (mace_cx, mace_cy), max(1, s(1)),
    )
    # spikes radiating from center
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        px = int(mace_cx + math.cos(a) * (mace_r + s(2)))
        py = int(mace_cy + math.sin(a) * (mace_r + s(2)))
        px2 = int(mace_cx + math.cos(a) * mace_r)
        py2 = int(mace_cy + math.sin(a) * mace_r)
        pygame.draw.line(surf, MK_MACE_DARK, (px2, py2), (px, py), max(1, s(1)))
    # mace ball
    pygame.draw.circle(surf, MK_MACE, (mace_cx, mace_cy), mace_r)
    pygame.draw.circle(surf, MK_MACE_DARK, (mace_cx, mace_cy), mace_r, 1)
    pygame.draw.circle(
        surf, MK_PLATE_LIGHT,
        (mace_cx - s(1), mace_cy - s(1)), max(1, s(1)),
    )

    return surf


def make_tung_tung(facing_right: bool = True, frame: int = 0) -> pygame.Surface:
    """Tung-Tung-Tung Sahur: wooden log with googly eyes and a baseball bat."""
    w, h = 44, 48
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    f = frame % 4
    leg_off_l = [0, 1, 0, -1][f]
    leg_off_r = [0, -1, 0, 1][f]
    bat_tilt = [0, -2, 0, 2][f]

    # body — vertical wooden log
    body = pygame.Rect(12, 6, 20, 32)
    pygame.draw.rect(surf, WOOD_MID, body, border_radius=4)
    # shading — darker left edge, lighter right edge
    pygame.draw.rect(surf, WOOD_DARK, (12, 6, 3, 32), border_radius=3)
    pygame.draw.rect(surf, WOOD_LIGHT, (29, 6, 3, 32), border_radius=3)
    # top and bottom log-end rings
    pygame.draw.ellipse(surf, WOOD_LIGHT, (12, 4, 20, 6))
    pygame.draw.ellipse(surf, WOOD_RING, (14, 6, 16, 3), 1)
    # grain lines on body
    for gy in (14, 20, 26, 32):
        pygame.draw.line(surf, WOOD_DARK, (15, gy), (29, gy), 1)

    # googly eyes
    pygame.draw.circle(surf, EYE_WHITE, (18, 14), 3)
    pygame.draw.circle(surf, EYE_WHITE, (26, 14), 3)
    pygame.draw.circle(surf, EYE_BLACK, (18, 15), 1)
    pygame.draw.circle(surf, EYE_BLACK, (26, 15), 1)

    # wide cartoon grin
    mouth_rect = pygame.Rect(16, 20, 12, 6)
    pygame.draw.rect(surf, EYE_BLACK, mouth_rect, border_radius=2)
    # teeth
    for tx in (17, 21, 25):
        pygame.draw.rect(surf, (240, 240, 230), (tx, 21, 2, 3))

    # stick-figure arms — bat tilts with frame
    bt = bat_tilt
    if facing_right:
        pygame.draw.line(surf, EYE_BLACK, (12, 22), (8, 30), 2)
        pygame.draw.circle(surf, WOOD_MID, (8, 31), 2)
        pygame.draw.line(surf, EYE_BLACK, (32, 22), (38, 26), 2)
        pygame.draw.circle(surf, WOOD_MID, (38, 26), 2)
        pygame.draw.line(surf, BAT_WOOD, (38, 26), (42 + bt, 40), 4)
        pygame.draw.line(surf, BAT_SHADE, (38, 26), (42 + bt, 40), 2)
        pygame.draw.circle(surf, BAT_WOOD, (42 + bt, 40), 3)
    else:
        pygame.draw.line(surf, EYE_BLACK, (32, 22), (36, 30), 2)
        pygame.draw.circle(surf, WOOD_MID, (36, 31), 2)
        pygame.draw.line(surf, EYE_BLACK, (12, 22), (6, 26), 2)
        pygame.draw.circle(surf, WOOD_MID, (6, 26), 2)
        pygame.draw.line(surf, BAT_WOOD, (6, 26), (2 - bt, 40), 4)
        pygame.draw.line(surf, BAT_SHADE, (6, 26), (2 - bt, 40), 2)
        pygame.draw.circle(surf, BAT_WOOD, (2 - bt, 40), 3)

    # two short legs + feet (bob per frame)
    for lx, off in ((18, leg_off_l), (26, leg_off_r)):
        pygame.draw.rect(surf, WOOD_DARK, (lx - 1, 38 + off, 3, 5))
        pygame.draw.ellipse(surf, (40, 28, 16), (lx - 3, 42 + off, 7, 4))

    return surf


def make_bombardillo(facing_right: bool = True, frame: int = 0) -> pygame.Surface:
    """Bombardillo Crocodillo: crocodile-headed plane."""
    w, h = 104, 44
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    # draw facing-right; mirror at the end if needed
    # fuselage (dark olive body)
    body_rect = pygame.Rect(22, 16, 62, 14)
    pygame.draw.rect(surf, BOMB_BODY, body_rect, border_radius=4)
    # belly highlight
    pygame.draw.rect(surf, BOMB_BELLY, (26, 24, 54, 5), border_radius=2)
    # yellow stripe along side
    pygame.draw.line(surf, BOMB_STRIPE, (28, 20), (80, 20), 1)

    # crocodile head at front (left)
    # upper jaw
    pygame.draw.polygon(
        surf, BOMB_CROC,
        [(22, 14), (4, 16), (0, 22), (22, 22)],
    )
    pygame.draw.polygon(
        surf, BOMB_CROC_DARK,
        [(22, 14), (4, 16), (8, 18), (22, 18)],
    )
    # lower jaw (open)
    pygame.draw.polygon(
        surf, BOMB_CROC,
        [(22, 24), (4, 26), (8, 30), (22, 30)],
    )
    pygame.draw.polygon(
        surf, BOMB_CROC_DARK,
        [(22, 30), (8, 30), (12, 32), (22, 32)],
    )
    # teeth on both jaws
    for tx in range(6, 22, 3):
        pygame.draw.polygon(
            surf, BOMB_WHITE,
            [(tx, 22), (tx + 2, 22), (tx + 1, 25)],
        )
        pygame.draw.polygon(
            surf, BOMB_WHITE,
            [(tx, 26), (tx + 2, 26), (tx + 1, 23)],
        )
    # croc eye
    pygame.draw.circle(surf, EYE_WHITE, (18, 15), 2)
    pygame.draw.circle(surf, EYE_BLACK, (18, 15), 1)
    # nostril
    pygame.draw.circle(surf, BOMB_CROC_DARK, (8, 17), 1)

    # yellow tail section
    tail_pts = [(74, 16), (100, 10), (102, 26), (74, 30)]
    pygame.draw.polygon(surf, BOMB_TAIL, tail_pts)
    pygame.draw.polygon(surf, BOMB_STRIPE, tail_pts, 1)
    # vertical tail fin
    pygame.draw.polygon(
        surf, BOMB_TAIL,
        [(92, 10), (104, 2), (104, 16), (96, 16)],
    )
    pygame.draw.polygon(
        surf, BOMB_STRIPE,
        [(92, 10), (104, 2), (104, 16), (96, 16)], 1,
    )

    # blue roundel with white star (military)
    cx, cy = 90, 20
    pygame.draw.circle(surf, BOMB_ROUNDEL, (cx, cy), 5)
    pygame.draw.circle(surf, BOMB_WHITE, (cx, cy), 3)
    pygame.draw.circle(surf, BOMB_ROUNDEL, (cx, cy), 2)
    # tiny star points
    for ang in range(0, 360, 72):
        a = math.radians(ang - 90)
        px = int(cx + math.cos(a) * 3)
        py = int(cy + math.sin(a) * 3)
        pygame.draw.line(surf, BOMB_WHITE, (cx, cy), (px, py), 1)

    # canopy/cockpit
    pygame.draw.rect(surf, BOMB_CANOPY, (48, 12, 14, 6), border_radius=2)
    pygame.draw.line(surf, BOMB_BELLY, (50, 13), (60, 13), 1)

    # wing (below body)
    wing_pts = [(32, 28), (70, 28), (64, 36), (38, 36)]
    pygame.draw.polygon(surf, BOMB_BODY, wing_pts)
    pygame.draw.polygon(surf, BOMB_CROC_DARK, wing_pts, 1)

    # landing gear + wheel
    pygame.draw.line(surf, BOMB_CROC_DARK, (52, 30), (52, 38), 2)
    pygame.draw.circle(surf, BOMB_CANOPY, (52, 40), 3)
    pygame.draw.circle(surf, BOMB_BELLY, (52, 40), 3, 1)

    # spinning propeller at the snout — rotates per frame
    prop_cx, prop_cy = 2, 22
    prop_ang = (frame % 4) * (math.pi / 4)
    for blade in range(3):
        a = prop_ang + blade * (2 * math.pi / 3)
        tx = prop_cx + int(math.cos(a) * 6)
        ty = prop_cy + int(math.sin(a) * 6)
        pygame.draw.line(surf, BOMB_CANOPY, (prop_cx, prop_cy), (tx, ty), 2)
    pygame.draw.circle(surf, BOMB_CROC_DARK, (prop_cx, prop_cy), 2)

    if not facing_right:
        surf = pygame.transform.flip(surf, True, False)
    return surf


def make_bomb_sprite() -> pygame.Surface:
    s = pygame.Surface((14, 16), pygame.SRCALPHA)
    pygame.draw.circle(s, (30, 30, 36), (7, 9), 6)
    pygame.draw.circle(s, (70, 72, 80), (5, 7), 2)
    # fuse
    pygame.draw.line(s, (120, 80, 40), (7, 3), (9, 0), 2)
    pygame.draw.circle(s, (255, 180, 60), (9, 0), 1)
    return s


def make_crate() -> pygame.Surface:
    w, h = 26, 26
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, CRATE_FILL, (0, 0, w, h), border_radius=2)
    pygame.draw.rect(surf, CRATE_EDGE, (0, 0, w, h), 2, border_radius=2)
    # X straps
    pygame.draw.line(surf, CRATE_STRAP, (2, 2), (w - 3, h - 3), 2)
    pygame.draw.line(surf, CRATE_STRAP, (w - 3, 2), (2, h - 3), 2)
    # question mark in center
    font = pygame.font.SysFont("arialblack,arial", 16, bold=True)
    q = font.render("?", True, CRATE_Q)
    surf.blit(q, q.get_rect(center=(w // 2, h // 2 - 1)))
    return surf


# ---------------------------------------------------------------------------
# Weapons (spec + behavior)
# ---------------------------------------------------------------------------


@dataclass
class WeaponSpec:
    name: str
    ammo: int  # -1 for infinite
    cooldown: int  # frames between shots
    fire: Callable[["Player", "Game"], None]
    color: tuple[int, int, int] = (255, 255, 255)


# ---------------------------------------------------------------------------
# Projectiles & effects
# ---------------------------------------------------------------------------


class Projectile:
    """Generic projectile. kind controls behavior."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        kind: str,
        damage: int = 1,
        life: int = 120,
        color: tuple[int, int, int] = (255, 255, 255),
        radius: int = 3,
        owner_dir: int = 1,
    ):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.kind = kind
        self.damage = damage
        self.life = life
        self.color = color
        self.radius = radius
        self.dead = False
        self.gravity = kind in ("grenade",)
        self.bounces = 3 if kind == "grenade" else 0
        self.owner_dir = owner_dir
        # boomerang state
        self.age = 0
        self.return_phase = False
        # track enemies already hit (so a boomerang does not multi-hit same enemy in one pass)
        self.hit: set[int] = set()

    @property
    def rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def update(self, game: "Game"):
        self.age += 1
        self.life -= 1
        if self.life <= 0:
            self._expire(game)
            return

        if self.kind == "boomerang":
            self._update_boomerang(game)
            return

        if self.gravity:
            self.vy = min(self.vy + 0.35, MAX_FALL)

        nx, ny = self.x + self.vx, self.y + self.vy

        # die at horizontal screen edges (no wrap)
        if nx < -8 or nx > SCREEN_W + 8:
            self.dead = True
            return

        if self.kind == "grenade":
            # test collision against solid ground only (grenades don't bounce on one-way tops mid-air)
            bounced = False
            for rect, side in game.platforms:
                if rect.collidepoint(nx, ny):
                    # reflect based on approach axis
                    prev_inside_x = rect.collidepoint(self.x, ny)
                    prev_inside_y = rect.collidepoint(nx, self.y)
                    if prev_inside_x and not prev_inside_y:
                        self.vy = -self.vy * 0.55
                        ny = (
                            rect.top - 1
                            if self.vy < 0
                            else rect.bottom + 1
                        )
                    elif prev_inside_y and not prev_inside_x:
                        self.vx = -self.vx * 0.7
                        nx = (
                            rect.left - 1
                            if self.vx < 0
                            else rect.right + 1
                        )
                    else:
                        self.vy = -abs(self.vy) * 0.55
                        ny = rect.top - 1
                    self.bounces -= 1
                    bounced = True
                    break
            if bounced and self.bounces <= 0:
                self._explode(game, radius=70, damage=3)
                return

        self.x, self.y = nx, ny

        if self.y > SCREEN_H + 40 or self.y < -40:
            self.dead = True

    def _update_boomerang(self, game: "Game"):
        # arcs out then returns to player
        if self.age < 28 and not self.return_phase:
            # outward
            self.x += self.vx
            self.y += self.vy
            self.vx *= 0.95
            self.vy *= 0.95
        else:
            self.return_phase = True
            # seek player
            px = game.player.rect.centerx
            py = game.player.rect.centery
            dx, dy = px - self.x, py - self.y
            d = math.hypot(dx, dy) or 1
            speed = 8
            self.x += (dx / d) * speed
            self.y += (dy / d) * speed
            if d < 14:
                self.dead = True
        # die if off-screen (no wrap)
        if self.x < -8 or self.x > SCREEN_W + 8:
            self.dead = True

    def _expire(self, game):
        if self.kind in ("rocket", "grenade"):
            self._explode(game, radius=70, damage=3)
        else:
            self.dead = True

    def _explode(self, game, radius: int, damage: int):
        game.effects.append(Explosion(self.x, self.y, radius))
        for e in game.enemies:
            if math.hypot(e.rect.centerx - self.x, e.rect.centery - self.y) <= radius:
                e.hit(damage, knockback_x=0, knockback_y=-3)
        self.dead = True

    def draw(self, surf: pygame.Surface):
        if self.kind == "bullet":
            pygame.draw.circle(
                surf, self.color, (int(self.x), int(self.y)), self.radius
            )
            pygame.draw.circle(
                surf, (255, 255, 200), (int(self.x), int(self.y)), self.radius - 1
            )
        elif self.kind == "rocket":
            ang = math.atan2(self.vy, self.vx)
            w, h = 16, 6
            rect = pygame.Rect(0, 0, w, h)
            rect.center = (int(self.x), int(self.y))
            body = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(body, (210, 210, 210), (0, 1, 12, 4))
            pygame.draw.polygon(body, (200, 50, 50), [(12, 0), (16, 3), (12, 6)])
            pygame.draw.polygon(body, (255, 180, 60), [(0, 0), (-4, 3), (0, 6)])
            rotated = pygame.transform.rotate(body, -math.degrees(ang))
            surf.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))
        elif self.kind == "grenade":
            pygame.draw.circle(
                surf, (70, 120, 50), (int(self.x), int(self.y)), self.radius
            )
            pygame.draw.circle(
                surf, (40, 80, 30), (int(self.x), int(self.y)), self.radius, 1
            )
        elif self.kind == "boomerang":
            ang = self.age * 30
            body = pygame.Surface((22, 22), pygame.SRCALPHA)
            pygame.draw.line(body, (200, 140, 60), (2, 11), (20, 11), 4)
            pygame.draw.line(body, (200, 140, 60), (11, 2), (11, 20), 4)
            rotated = pygame.transform.rotate(body, ang)
            surf.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))
        else:
            pygame.draw.circle(
                surf, self.color, (int(self.x), int(self.y)), self.radius
            )


class Explosion:
    def __init__(self, x: float, y: float, radius: int):
        self.x = x
        self.y = y
        self.radius = radius
        self.life = 18
        self.max_life = 18
        self.dead = False

    def update(self, game):
        self.life -= 1
        if self.life <= 0:
            self.dead = True

    def draw(self, surf):
        t = self.life / self.max_life
        r = int(self.radius * (1 - t * 0.3))
        alpha = int(220 * t)
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 200, 60, alpha), (r, r), r)
        pygame.draw.circle(s, (255, 80, 40, alpha), (r, r), int(r * 0.6))
        pygame.draw.circle(s, (255, 240, 200, alpha), (r, r), int(r * 0.3))
        surf.blit(s, (int(self.x - r), int(self.y - r)))


class Bomb:
    """Bombardillo's dropped bomb — gravity-affected, large AOE, kills enemies and player."""

    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 1.0
        self.radius = 5
        self.dead = False
        self.exploded = False

    @property
    def rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def update(self, game: "Game"):
        self.vy = min(self.vy + GRAVITY, MAX_FALL)
        self.x += self.vx
        self.y += self.vy
        # contact with player or any enemy → explode
        if self.rect.colliderect(game.player.rect):
            self._explode(game)
            return
        for e in game.enemies:
            if e.dead:
                continue
            if self.rect.colliderect(e.rect):
                self._explode(game)
                return
        # contact with a platform → explode
        for rect, _side in game.platforms:
            if rect.collidepoint(self.x, self.y):
                self._explode(game)
                return
        # fell past bottom of screen
        if self.y > SCREEN_H + 20:
            self.dead = True

    def _explode(self, game: "Game"):
        self.exploded = True
        radius = 90
        game.effects.append(Explosion(self.x, self.y, radius))
        for e in game.enemies:
            if math.hypot(e.rect.centerx - self.x, e.rect.centery - self.y) <= radius:
                e.hit(99, knockback_x=0, knockback_y=-4)
        # also hurt the player
        p = game.player
        if math.hypot(p.rect.centerx - self.x, p.rect.centery - self.y) <= radius:
            if game.state == "PLAYING":
                game.die("Bombed by Bombardillo!")
        self.dead = True

    def draw(self, surf: pygame.Surface):
        sprite = _bomb_sprite_cache()
        surf.blit(sprite, sprite.get_rect(center=(int(self.x), int(self.y))))


_BOMB_SPRITE_SINGLETON: pygame.Surface | None = None


def _bomb_sprite_cache() -> pygame.Surface:
    global _BOMB_SPRITE_SINGLETON
    if _BOMB_SPRITE_SINGLETON is None:
        _BOMB_SPRITE_SINGLETON = make_bomb_sprite()
    return _BOMB_SPRITE_SINGLETON


class Bombardillo:
    """Crocodile-plane that flies across the background dropping bombs."""

    def __init__(self, game: "Game"):
        self.facing_right = random.choice([True, False])
        self.y = random.randint(70, 150)
        if self.facing_right:
            self.x = -120.0
            self.vx = 3.2
        else:
            self.x = SCREEN_W + 120.0
            self.vx = -3.2
        self.bomb_cooldown = random.randint(40, 90)
        self.frames = game.bombardillo_frames[self.facing_right]
        self.anim_timer = 0
        self.anim_frame = 0
        self.dead = False

    def update(self, game: "Game"):
        self.x += self.vx
        # drop a bomb every ~1.5 s while on-screen
        on_screen = -60 < self.x < SCREEN_W + 60
        if on_screen:
            self.bomb_cooldown -= 1
            if self.bomb_cooldown <= 0:
                game.bombs.append(Bomb(self.x, self.y + 20))
                self.bomb_cooldown = random.randint(80, 120)
        # spin the prop quickly
        self.anim_timer += 1
        if self.anim_timer >= 2:
            self.anim_timer = 0
            self.anim_frame = (self.anim_frame + 1) % len(self.frames)
        # die once fully offscreen on the far side
        if self.facing_right and self.x > SCREEN_W + 120:
            self.dead = True
        elif not self.facing_right and self.x < -120:
            self.dead = True

    def draw(self, surf: pygame.Surface):
        sprite = self.frames[self.anim_frame]
        rect = sprite.get_rect(center=(int(self.x), int(self.y)))
        surf.blit(sprite, rect)


class FirePatch:
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y
        self.life = 90
        self.cooldown = 0  # between damage ticks
        self.dead = False
        self.rect = pygame.Rect(int(x - 16), int(y - 10), 32, 12)

    def update(self, game):
        self.life -= 1
        self.cooldown = max(0, self.cooldown - 1)
        if self.cooldown == 0:
            for e in game.enemies:
                if self.rect.colliderect(e.rect):
                    e.hit(1)
                    self.cooldown = 8
                    break
        if self.life <= 0:
            self.dead = True

    def draw(self, surf):
        t = self.life / 90
        for i in range(5):
            cx = int(self.x - 12 + i * 6 + random.randint(-1, 1))
            cy = int(self.y - random.randint(0, 4))
            r = int(5 * t + 2)
            pygame.draw.circle(surf, (255, 80, 30), (cx, cy), r)
            pygame.draw.circle(surf, (255, 180, 40), (cx, cy), int(r * 0.6))
            pygame.draw.circle(surf, (255, 240, 180), (cx, cy), int(r * 0.3))


class FlameCone:
    """Short-lived fire cone that damages enemies and can leave ground fire."""

    def __init__(self, x: float, y: float, direction: int):
        self.x = x
        self.y = y
        self.dir = direction
        self.life = 6

    @property
    def rect(self):
        if self.dir >= 0:
            return pygame.Rect(int(self.x), int(self.y - 8), 160, 20)
        return pygame.Rect(int(self.x - 160), int(self.y - 8), 160, 20)


class Lightning:
    def __init__(self, points: list[tuple[float, float]]):
        self.points = points
        self.life = 10
        self.dead = False

    def update(self, game):
        self.life -= 1
        if self.life <= 0:
            self.dead = True

    def draw(self, surf):
        if len(self.points) < 2:
            return
        for i in range(len(self.points) - 1):
            x1, y1 = self.points[i]
            x2, y2 = self.points[i + 1]
            # jagged segments
            segs = 6
            prev = (x1, y1)
            for s in range(1, segs + 1):
                t = s / segs
                nx = x1 + (x2 - x1) * t + random.randint(-5, 5)
                ny = y1 + (y2 - y1) * t + random.randint(-5, 5)
                pygame.draw.line(surf, (230, 230, 255), prev, (nx, ny), 3)
                pygame.draw.line(surf, (180, 180, 255), prev, (nx, ny), 1)
                prev = (nx, ny)


# ---------------------------------------------------------------------------
# Avatar State element attacks
# ---------------------------------------------------------------------------


class FireBolt:
    """Avatar fire attack: homing fireball with flame trail that explodes on hit."""

    def __init__(self, x, y, target):
        self.x = float(x)
        self.y = float(y)
        self.target = target
        self.vx = 0.0
        self.vy = 0.0
        self.life = 70
        self.dead = False
        self.damage = 2
        self.trail: list[tuple[float, float]] = []

    def update(self, game):
        self.life -= 1
        target_alive = self.target is not None and not self.target.dead
        if self.life <= 0 or not target_alive:
            self._explode(game)
            return
        tx, ty = self.target.rect.center
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy) or 1
        seek = 1.4
        self.vx = self.vx * 0.85 + (dx / d) * seek
        self.vy = self.vy * 0.85 + (dy / d) * seek
        cap = 7.5
        sp = math.hypot(self.vx, self.vy)
        if sp > cap:
            self.vx *= cap / sp
            self.vy *= cap / sp
        self.x += self.vx
        self.y += self.vy
        self.trail.append((self.x, self.y))
        if len(self.trail) > 9:
            self.trail.pop(0)
        if d < 14:
            self._explode(game)

    def _explode(self, game):
        radius = 34
        game.effects.append(Explosion(self.x, self.y, radius))
        for e in game.enemies:
            if e.dead:
                continue
            if math.hypot(e.rect.centerx - self.x, e.rect.centery - self.y) <= radius:
                e.hit(self.damage, knockback_y=-2)
        self.dead = True

    def draw(self, surf):
        for i, (tx, ty) in enumerate(self.trail):
            t = (i + 1) / len(self.trail)
            r = int(7 * t) + 2
            s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 90, 30, int(160 * t)), (r + 1, r + 1), r)
            pygame.draw.circle(s, (255, 200, 80, int(220 * t)), (r + 1, r + 1), max(1, r - 2))
            surf.blit(s, (int(tx - r - 1), int(ty - r - 1)))
        cx, cy = int(self.x), int(self.y)
        pygame.draw.circle(surf, (255, 120, 40), (cx, cy), 9)
        pygame.draw.circle(surf, (255, 220, 90), (cx, cy), 6)
        pygame.draw.circle(surf, (255, 255, 230), (cx, cy), 3)


class EarthSpike:
    """Avatar earth attack: jagged rocky pillar that erupts from the ground beneath the target."""

    def __init__(self, x, ground_y):
        self.x = float(x)
        self.ground_y = float(ground_y)
        self.height = 0.0
        self.max_height = 64.0
        self.life = 38
        self.dead = False
        self.damage = 2
        self.hit_set: set[int] = set()

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 16), int(self.ground_y - self.height), 32, int(self.height) + 1)

    def update(self, game):
        self.life -= 1
        if self.height < self.max_height:
            self.height = min(self.max_height, self.height + 9)
        for e in game.enemies:
            if e.dead or id(e) in self.hit_set:
                continue
            if self.rect.colliderect(e.rect):
                e.hit(self.damage, knockback_y=-5)
                self.hit_set.add(id(e))
        if self.life <= 0:
            self.dead = True

    def draw(self, surf):
        if self.height < 2:
            return
        x = int(self.x)
        gy = int(self.ground_y)
        h = self.height
        pts = [
            (x - 16, gy),
            (x - 11, gy - h * 0.45),
            (x - 5, gy - h * 0.8),
            (x, gy - h),
            (x + 6, gy - h * 0.85),
            (x + 12, gy - h * 0.5),
            (x + 16, gy),
        ]
        pygame.draw.polygon(surf, (96, 72, 52), pts)
        pygame.draw.polygon(surf, (52, 38, 26), pts, 2)
        pygame.draw.line(surf, (150, 118, 88), (x - 4, gy - h * 0.3), (x + 2, gy - h * 0.7), 2)
        pygame.draw.line(surf, (150, 118, 88), (x + 4, gy - h * 0.5), (x + 9, gy - h * 0.18), 1)
        pygame.draw.polygon(surf, (130, 100, 70), [(x - 2, gy - h), (x + 3, gy - h * 0.92), (x, gy - h * 0.78)])


class WaterWhip:
    """Avatar water attack: curling stream from caster to target, damages enemies along its path."""

    def __init__(self, source_xy, target):
        self.sx = float(source_xy[0])
        self.sy = float(source_xy[1])
        self.target = target
        self.life = 16
        self.max_life = 16
        self.dead = False
        self.damage = 1
        self.tick = 0

    def update(self, game):
        self.life -= 1
        self.tick += 1
        if self.life <= 0 or self.target is None or self.target.dead:
            if self.life <= 0:
                self.dead = True
            return
        if self.tick % 4 != 0:
            return
        tx, ty = self.target.rect.center
        dx, dy = tx - self.sx, ty - self.sy
        seglen2 = dx * dx + dy * dy
        if seglen2 == 0:
            return
        for e in game.enemies:
            if e.dead:
                continue
            ex, ey = e.rect.center
            t = max(0.0, min(1.0, ((ex - self.sx) * dx + (ey - self.sy) * dy) / seglen2))
            px, py = self.sx + t * dx, self.sy + t * dy
            if math.hypot(ex - px, ey - py) < 18:
                e.hit(self.damage, knockback_x=dx * 0.04)

    def draw(self, surf):
        if self.target is None or self.target.dead:
            return
        tx, ty = self.target.rect.center
        dx, dy = tx - self.sx, ty - self.sy
        d = math.hypot(dx, dy) or 1
        nx, ny = -dy / d, dx / d
        segs = 16
        prev = (self.sx, self.sy)
        phase = self.tick * 0.55
        fade = self.life / self.max_life
        for i in range(1, segs + 1):
            tt = i / segs
            wave = math.sin(tt * math.pi * 2.2 + phase) * 11 * (1 - tt)
            cx = self.sx + dx * tt + nx * wave
            cy = self.sy + dy * tt + ny * wave
            pygame.draw.line(surf, (50, 130, 220), prev, (cx, cy), 7)
            pygame.draw.line(surf, (130, 200, 255), prev, (cx, cy), 4)
            pygame.draw.line(surf, (230, 245, 255), prev, (cx, cy), 1)
            prev = (cx, cy)
        r = int(9 * fade) + 3
        s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, (130, 200, 255, 200), (r + 2, r + 2), r)
        pygame.draw.circle(s, (240, 250, 255, 230), (r + 2, r + 2), max(1, r - 3))
        surf.blit(s, (int(tx - r - 2), int(ty - r - 2)))


class AirGust:
    """Avatar air attack: expanding swirl that knocks enemies back."""

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.life = 22
        self.max_life = 22
        self.dead = False
        self.radius = 0.0
        self.max_radius = 80.0
        self.hit_set: set[int] = set()
        self.damage = 1

    def update(self, game):
        self.life -= 1
        progress = 1 - self.life / self.max_life
        self.radius = self.max_radius * progress
        for e in game.enemies:
            if e.dead or id(e) in self.hit_set:
                continue
            d = math.hypot(e.rect.centerx - self.x, e.rect.centery - self.y)
            if d <= self.radius:
                kx = (e.rect.centerx - self.x) / max(d, 1) * 8
                e.hit(self.damage, knockback_x=kx, knockback_y=-3)
                self.hit_set.add(id(e))
        if self.life <= 0:
            self.dead = True

    def draw(self, surf):
        fade = self.life / self.max_life
        for i in range(3):
            r = self.radius - i * 9
            if r <= 2:
                continue
            alpha = int(210 * fade * (1 - i * 0.25))
            size = int(r * 2) + 4
            s = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(s, (220, 240, 255, alpha), (size // 2, size // 2), int(r), 2)
            surf.blit(s, (int(self.x - size // 2), int(self.y - size // 2)))
        spin = (self.max_life - self.life) * 0.35
        for k in range(8):
            ang = k / 8 * math.tau + spin
            rr = self.radius * 0.65
            wx = self.x + math.cos(ang) * rr
            wy = self.y + math.sin(ang) * rr
            pygame.draw.circle(surf, (255, 255, 255), (int(wx), int(wy)), 3)
            tail_ang = ang - 0.4
            twx = self.x + math.cos(tail_ang) * rr * 0.85
            twy = self.y + math.sin(tail_ang) * rr * 0.85
            pygame.draw.circle(surf, (210, 230, 255), (int(twx), int(twy)), 2)


# ---------------------------------------------------------------------------
# Weapon fire functions
# ---------------------------------------------------------------------------


def fire_pistol(player: "Player", game: "Game"):
    d = player.facing
    game.projectiles.append(
        Projectile(
            player.rect.centerx + d * 14,
            player.rect.centery - 4,
            d * 11,
            0,
            "bullet",
            damage=1,
            life=90,
            color=(255, 230, 150),
            radius=3,
            owner_dir=d,
        )
    )


def fire_bazooka(player: "Player", game: "Game"):
    d = player.facing
    game.projectiles.append(
        Projectile(
            player.rect.centerx + d * 14,
            player.rect.centery - 2,
            d * 6.5,
            0,
            "rocket",
            damage=3,
            life=150,
            color=(220, 220, 220),
            radius=5,
            owner_dir=d,
        )
    )


def fire_grenade(player: "Player", game: "Game"):
    d = player.facing
    game.projectiles.append(
        Projectile(
            player.rect.centerx + d * 10,
            player.rect.centery - 6,
            d * 7,
            -6,
            "grenade",
            damage=3,
            life=90,
            color=(80, 140, 60),
            radius=5,
            owner_dir=d,
        )
    )


def fire_flamethrower(player: "Player", game: "Game"):
    d = player.facing
    game.flame_cones.append(
        FlameCone(player.rect.centerx + d * 6, player.rect.centery + 2, d)
    )
    # every few shots, drop a fire patch at ground beneath flame
    if player.on_ground and random.random() < 0.35:
        # find ground below player
        gy = find_ground_below(game, player.rect.centerx + d * 80, player.rect.bottom)
        if gy is not None:
            game.fire_patches.append(FirePatch(player.rect.centerx + d * 80, gy - 6))


def fire_katana(player: "Player", game: "Game"):
    player.katana_timer = 10
    player.katana_dir = player.facing


def fire_boomerang(player: "Player", game: "Game"):
    d = player.facing
    game.projectiles.append(
        Projectile(
            player.rect.centerx + d * 10,
            player.rect.centery - 2,
            d * 10,
            -2,
            "boomerang",
            damage=2,
            life=180,
            color=(200, 140, 60),
            radius=10,
            owner_dir=d,
        )
    )


def fire_lightning(player: "Player", game: "Game"):
    if not game.enemies:
        return
    # find nearest visible enemy
    px, py = player.rect.center
    targets: list = []
    remaining = list(game.enemies)
    origin = (px, py)
    while len(targets) < 3 and remaining:
        remaining.sort(
            key=lambda e: math.hypot(
                e.rect.centerx - origin[0], e.rect.centery - origin[1]
            )
        )
        nearest = remaining[0]
        dist = math.hypot(
            nearest.rect.centerx - origin[0], nearest.rect.centery - origin[1]
        )
        if targets and dist > 180:
            break
        remaining.pop(0)
        targets.append(nearest)
        origin = nearest.rect.center
    if not targets:
        return
    pts = [(px, py)] + [t.rect.center for t in targets]
    game.effects.append(Lightning(pts))
    for t in targets:
        t.hit(2, knockback_x=0, knockback_y=-1)


def find_ground_below(game: "Game", x: float, y: float) -> float | None:
    best = None
    for rect, _side in game.platforms:
        if rect.left <= x <= rect.right and rect.top >= y:
            if best is None or rect.top < best:
                best = rect.top
    return best


# ---------------------------------------------------------------------------
# Weapons table
# ---------------------------------------------------------------------------

WEAPONS: dict[str, WeaponSpec] = {
    "Pistol": WeaponSpec("Pistol", -1, 14, fire_pistol, color=(255, 220, 120)),
    "Bazooka": WeaponSpec("Bazooka", -1, 45, fire_bazooka, color=(200, 80, 60)),
    "Grenade Launcher": WeaponSpec(
        "Grenade Launcher", -1, 28, fire_grenade, color=(90, 150, 70)
    ),
    "Flamethrower": WeaponSpec(
        "Flamethrower", -1, 3, fire_flamethrower, color=(255, 120, 40)
    ),
    "Katana": WeaponSpec("Katana", -1, 22, fire_katana, color=(220, 220, 230)),
    "Boomerang": WeaponSpec("Boomerang", -1, 30, fire_boomerang, color=(210, 150, 70)),
    "Lightning Wand": WeaponSpec(
        "Lightning Wand", -1, 18, fire_lightning, color=(180, 180, 255)
    ),
}
WEAPON_NAMES = list(WEAPONS.keys())


# ---------------------------------------------------------------------------
# Entities
# ---------------------------------------------------------------------------


class Player:
    def __init__(self, x: float, y: float, skin: str = "tralalero"):
        self.rect = pygame.Rect(int(x), int(y), 28, 36)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.on_ground = False
        self.drop_through = False
        self.weapon = "Pistol"
        self.ammo = -1
        self.cooldown = 0
        self.skin = skin
        self._load_sprites()
        self.katana_timer = 0
        self.katana_dir = 1
        # variable-height jump state
        self.jump_hold_frames = 0
        self.jump_key_down = False
        self.jump_released_since_ground = True
        # unlockable abilities
        self.double_jump_unlocked = False
        self.double_jump_charges = 0
        self.jetboots_unlocked = False
        # avatar state
        self.avatar_timer = 0
        self.avatar_element_idx = 0
        self.avatar_glow_phase = 0.0
        # responsiveness aids
        self.coyote_timer = 0
        self.jump_buffer = 0
        # animation state
        self.anim_timer = 0
        self.anim_frame = 0

    def _load_sprites(self):
        make = make_tung_tung if self.skin == "sahur" else make_tralalero
        self.frames_right = [make(True, frame=f) for f in range(4)]
        self.frames_left = [make(False, frame=f) for f in range(4)]

    def switch_weapon(self, name: str):
        self.weapon = name
        self.ammo = WEAPONS[name].ammo

    def enter_avatar_state(self):
        self.avatar_timer = AVATAR_DURATION
        self.avatar_element_idx = 0
        self.avatar_glow_phase = 0.0

    def _find_avatar_targets(self, game: "Game"):
        cx, cy = self.rect.center
        r2 = AVATAR_RANGE * AVATAR_RANGE
        targets = []
        nearest = None
        nearest_d2 = r2 + 1
        for e in game.enemies:
            if e.dead:
                continue
            ex, ey = e.rect.center
            dx, dy = ex - cx, ey - cy
            d2 = dx * dx + dy * dy
            if d2 <= r2:
                targets.append(e)
                if d2 < nearest_d2:
                    nearest_d2 = d2
                    nearest = e
        return targets, nearest

    def _ground_y_for(self, game: "Game", target) -> int:
        # Use the enemy's bottom as the spike origin if it's grounded; otherwise
        # search downward from its position for the nearest platform top.
        bottom = target.rect.bottom
        if getattr(target, "on_ground", False):
            return bottom
        candidates = [bottom]
        for rect, _side in game.platforms:
            if rect.left <= target.rect.centerx <= rect.right and rect.top >= target.rect.centery:
                candidates.append(rect.top)
        return min(candidates) if candidates else bottom

    def _update_avatar(self, game: "Game"):
        self.avatar_timer -= 1
        self.avatar_glow_phase += 0.18
        targets, nearest = self._find_avatar_targets(game)
        if not targets:
            return
        if nearest.rect.centerx >= self.rect.centerx:
            self.facing = 1
        else:
            self.facing = -1
        cx, cy = self.rect.center
        for target in targets:
            element = self.avatar_element_idx % 4
            if element == 0:  # fire
                game.effects.append(FireBolt(cx + self.facing * 10, cy - 4, target))
            elif element == 1:  # earth
                ground_y = self._ground_y_for(game, target)
                game.effects.append(EarthSpike(target.rect.centerx, ground_y))
            elif element == 2:  # water
                game.effects.append(WaterWhip((cx, cy - 4), target))
            else:  # air
                game.effects.append(AirGust(target.rect.centerx, target.rect.centery))
            self.avatar_element_idx += 1

    def try_fire(self, game: "Game"):
        if self.avatar_timer > 0:
            return
        if self.cooldown > 0:
            return
        spec = WEAPONS[self.weapon]
        spec.fire(self, game)
        self.cooldown = spec.cooldown
        if self.ammo > 0:
            self.ammo -= 1
        if self.ammo == 0:
            self.switch_weapon("Pistol")

    def update(self, game: "Game", keys):
        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        target = 0
        if left and not right:
            target = -MOVE_SPEED
            self.facing = -1
        elif right and not left:
            target = MOVE_SPEED
            self.facing = 1
        # horizontal velocity: accelerate toward target, apply friction on no-input
        accel = GROUND_ACCEL if self.on_ground else AIR_ACCEL
        if target != 0:
            if self.vx < target:
                self.vx = min(self.vx + accel, target)
            elif self.vx > target:
                self.vx = max(self.vx - accel, target)
        else:
            if self.on_ground:
                self.vx *= GROUND_FRICTION
                if abs(self.vx) < 0.35:
                    self.vx = 0
            # airborne, no input: keep momentum

        # jetboots: sustained upward thrust while jump held in the air
        if (
            self.jetboots_unlocked
            and self.jump_key_down
            and not self.on_ground
        ):
            self.vy = max(self.vy - JETBOOTS_ACCEL, JETBOOTS_MAX_VY)
            # don't apply gravity this frame (thrust overrides it)
        else:
            # variable-height jump: while holding jump and still rising, apply boost
            if (
                self.jump_key_down
                and self.jump_hold_frames > 0
                and self.vy < 0
            ):
                self.vy -= JUMP_HOLD_ACCEL
                self.jump_hold_frames -= 1
            # fast-fall: heavier gravity when falling or when jump released mid-rise
            g = GRAVITY
            if self.vy > 0 or (not self.jump_key_down and self.vy < 0):
                g = GRAVITY * FAST_FALL_MULT
            self.vy = min(self.vy + g, MAX_FALL)

        # horizontal movement + edge walls
        self.rect.x += int(round(self.vx))
        self._collide_x(game)
        if self.rect.left < 0:
            self.rect.left = 0
            if self.vx < 0:
                self.vx = 0
        if self.rect.right > SCREEN_W:
            self.rect.right = SCREEN_W
            if self.vx > 0:
                self.vx = 0

        # vertical movement
        prev_bottom = self.rect.bottom
        self.rect.y += int(round(self.vy))
        self._collide_y(game, prev_bottom)

        # clamp to top of screen when flying
        if self.rect.top < 0:
            self.rect.top = 0
            if self.vy < 0:
                self.vy = 0

        # pit teleport (classic SCB): if player fully below pit, wrap to top
        if self.rect.top > SCREEN_H:
            self.rect.bottom = 0
            self.vy = 1

        if self.cooldown > 0:
            self.cooldown -= 1
        if self.katana_timer > 0:
            self.katana_timer -= 1
        if self.avatar_timer > 0:
            self._update_avatar(game)

        # refresh coyote timer on ground, decay otherwise
        if self.on_ground:
            self.coyote_timer = COYOTE_FRAMES
        elif self.coyote_timer > 0:
            self.coyote_timer -= 1
        if self.jump_buffer > 0:
            self.jump_buffer -= 1

        # animation tick (~10 fps frames)
        self.anim_timer += 1
        if self.anim_timer >= 6:
            self.anim_timer = 0
            self.anim_frame = (self.anim_frame + 1) % 4

    def jump(self, game):
        if self.on_ground or self.coyote_timer > 0:
            self.vy = JUMP_V
            self.on_ground = False
            self.coyote_timer = 0
            self.jump_hold_frames = JUMP_HOLD_MAX_FRAMES
            self.jump_released_since_ground = False
        elif (
            self.double_jump_unlocked
            and self.double_jump_charges > 0
            and self.jump_released_since_ground
        ):
            self.vy = JUMP_V
            self.double_jump_charges -= 1
            self.jump_hold_frames = JUMP_HOLD_MAX_FRAMES
            self.jump_released_since_ground = False
        else:
            # queue jump so it fires on next landing (within buffer window)
            self.jump_buffer = JUMP_BUFFER_FRAMES

    def on_jump_key_release(self):
        self.jump_key_down = False
        self.jump_released_since_ground = True
        # cut the hold so remaining boost frames don't trigger
        self.jump_hold_frames = 0

    def _collide_x(self, game):
        for rect, side in game.platforms:
            if side != "all":
                continue
            if self.rect.colliderect(rect):
                if self.vx > 0:
                    self.rect.right = rect.left
                elif self.vx < 0:
                    self.rect.left = rect.right
                self.vx = 0

    def _collide_y(self, game, prev_bottom):
        was_on_ground = self.on_ground
        self.on_ground = False
        for rect, side in game.platforms:
            if not self.rect.colliderect(rect):
                continue
            if side == "all":
                if self.vy > 0:
                    self.rect.bottom = rect.top
                    self.vy = 0
                    self.on_ground = True
                elif self.vy < 0:
                    self.rect.top = rect.bottom
                    self.vy = 0
            else:  # 'top' one-way
                if self.vy > 0 and prev_bottom <= rect.top + 2 and not self.drop_through:
                    self.rect.bottom = rect.top
                    self.vy = 0
                    self.on_ground = True
        # consume buffered jump on touchdown
        if self.on_ground and not was_on_ground and self.jump_buffer > 0:
            self.jump_buffer = 0
            self.vy = JUMP_V
            self.on_ground = False
            self.coyote_timer = 0
            self.jump_hold_frames = JUMP_HOLD_MAX_FRAMES
            self.jump_released_since_ground = False

    def katana_rect(self) -> pygame.Rect | None:
        if self.katana_timer <= 0:
            return None
        d = self.katana_dir
        if d >= 0:
            return pygame.Rect(self.rect.right, self.rect.top - 4, 34, self.rect.h + 8)
        return pygame.Rect(self.rect.left - 34, self.rect.top - 4, 34, self.rect.h + 8)

    def draw(self, surf):
        frames = self.frames_right if self.facing >= 0 else self.frames_left
        if self.on_ground and abs(self.vx) > 0.3:
            idx = self.anim_frame  # walk cycle
        elif not self.on_ground:
            idx = 1 if self.vy < 0 else 3  # jump / fall pose
        else:
            idx = 0  # idle
        sprite = frames[idx]
        if self.avatar_timer > 0:
            cx, cy = self.rect.center
            pulse = 0.7 + 0.3 * math.sin(self.avatar_glow_phase)
            for i, base_r in enumerate((46, 34, 22)):
                r = int(base_r * pulse) + 4
                alpha = (60, 110, 170)[i]
                glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                pygame.draw.circle(glow, (90, 170, 255, alpha), (r, r), r)
                surf.blit(glow, (cx - r, cy - r), special_flags=pygame.BLEND_RGBA_ADD)
            tinted = sprite.copy()
            blue = pygame.Surface(tinted.get_size(), pygame.SRCALPHA)
            blue.fill((80, 160, 255, 90))
            tinted.blit(blue, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
            surf.blit(tinted, tinted.get_rect(midbottom=self.rect.midbottom))
            for k in range(5):
                ang = self.avatar_glow_phase * 1.3 + k * (math.tau / 5)
                rr = 24 + math.sin(self.avatar_glow_phase * 2 + k) * 4
                px = cx + math.cos(ang) * rr
                py = cy + math.sin(ang) * rr * 0.85
                pygame.draw.circle(surf, (200, 230, 255), (int(px), int(py)), 2)
        else:
            surf.blit(sprite, sprite.get_rect(midbottom=self.rect.midbottom))
        kr = self.katana_rect()
        if kr is not None:
            # draw katana blade
            t = self.katana_timer / 10
            blade = pygame.Surface(kr.size, pygame.SRCALPHA)
            pygame.draw.rect(blade, (230, 230, 255, 180), (0, 14, kr.w, 8))
            pygame.draw.rect(blade, (255, 255, 255, 220), (0, 16, kr.w, 4))
            # quick swoosh arc
            for i in range(4):
                a = int(60 * t) - i * 12
                pygame.draw.arc(
                    blade,
                    (255, 255, 255, 120 - i * 30),
                    (0, 0, kr.w, kr.h),
                    math.radians(-30 + a),
                    math.radians(30 + a),
                    2,
                )
            surf.blit(blade, kr.topleft)


class Enemy:
    def __init__(self, kind: str, frames: list[pygame.Surface], spawn_pos: tuple[int, int]):
        if kind == "small":
            w, h = 22, 28
            self.hp = 1
            self.base_speed = 1.6
        elif kind == "big":
            w, h = 36, 46
            self.hp = 3
            self.base_speed = 1.0
        else:  # flying
            w, h = 24, 26
            self.hp = 1
            self.base_speed = 1.8
        self.kind = kind
        self.rect = pygame.Rect(int(spawn_pos[0] - w / 2), spawn_pos[1], w, h)
        self.vx = random.choice([-1, 1]) * self.base_speed
        self.vy = 0.0
        self.speed_mult = 1.0
        self.flash = 0
        self.dead = False
        self.frames = frames
        self.anim_timer = 0
        self.anim_frame = 0
        self.on_ground = False
        if kind == "flying":
            self.fly_y = random.randint(80, 360)

    def update(self, game: "Game"):
        if self.kind == "flying":
            self._update_flying(game)
        else:
            self._update_walker(game)

        # pit wraps back to spawn with speed bump
        if self.rect.top > SCREEN_H:
            self.speed_mult *= 1.15
            spawn = game.enemy_spawn
            self.rect.topleft = (spawn[0] - self.rect.w // 2, spawn[1])
            self.vx = (
                abs(self.vx) if self.vx == 0 else math.copysign(self.base_speed, self.vx)
            )
            self.vy = 0

        # edge walls — turn around instead of wrapping
        if self.rect.left < 0:
            self.rect.left = 0
            self.vx = abs(self.vx) or self.base_speed * self.speed_mult
        if self.rect.right > SCREEN_W:
            self.rect.right = SCREEN_W
            self.vx = -(abs(self.vx) or self.base_speed * self.speed_mult)

        if self.flash > 0:
            self.flash -= 1

        self.anim_timer += 1
        if self.anim_timer >= 6:
            self.anim_timer = 0
            self.anim_frame = (self.anim_frame + 1) % len(self.frames)

    def _update_walker(self, game: "Game"):
        # horizontal step w/ edge detect
        target_vx = math.copysign(self.base_speed * self.speed_mult, self.vx or 1)
        self.vx = target_vx
        self.vy = min(self.vy + GRAVITY, MAX_FALL)

        # move x
        self.rect.x += int(round(self.vx))
        for rect, side in game.platforms:
            if side != "all":
                continue
            if self.rect.colliderect(rect):
                if self.vx > 0:
                    self.rect.right = rect.left
                elif self.vx < 0:
                    self.rect.left = rect.right
                self.vx = -self.vx

        # move y
        prev_bottom = self.rect.bottom
        self.rect.y += int(round(self.vy))
        self.on_ground = False
        for rect, side in game.platforms:
            if not self.rect.colliderect(rect):
                continue
            if side == "all":
                if self.vy > 0:
                    self.rect.bottom = rect.top
                    self.vy = 0
                    self.on_ground = True
                elif self.vy < 0:
                    self.rect.top = rect.bottom
                    self.vy = 0
            else:
                if self.vy > 0 and prev_bottom <= rect.top + 2:
                    self.rect.bottom = rect.top
                    self.vy = 0
                    self.on_ground = True

    def _update_flying(self, game: "Game"):
        # drift toward player horizontally at fixed altitude
        target_y = self.fly_y
        dy = target_y - self.rect.centery
        self.vy = max(-2, min(2, dy * 0.04))
        px = game.player.rect.centerx
        dx = px - self.rect.centerx
        if dx > 0:
            self.vx = self.base_speed * self.speed_mult
        elif dx < 0:
            self.vx = -self.base_speed * self.speed_mult
        self.rect.x += int(round(self.vx))
        self.rect.y += int(round(self.vy))

    def hit(self, damage: int, knockback_x: float = 0, knockback_y: float = 0):
        self.hp -= damage
        self.flash = 4
        self.vx += knockback_x
        self.vy += knockback_y
        if self.hp <= 0:
            self.dead = True

    def draw(self, surf):
        img = self.frames[self.anim_frame % len(self.frames)]
        tint_palette = (
            (255, 220, 170),
            (255, 180, 120),
            (255, 130, 90),
            (255, 90, 70),
            (230, 50, 50),
        )
        if self.speed_mult > 1.0:
            tier = min(int(round((self.speed_mult - 1.0) / 0.15)) - 1, len(tint_palette) - 1)
            tier = max(tier, 0)
            img = img.copy()
            tint = pygame.Surface(img.get_size(), pygame.SRCALPHA)
            tint.fill((*tint_palette[tier], 255))
            img.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        if self.flash > 0:
            if self.speed_mult <= 1.0:
                img = img.copy()
            mask = pygame.Surface(img.get_size(), pygame.SRCALPHA)
            mask.fill((255, 255, 255, 140))
            img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(img, img.get_rect(midbottom=self.rect.midbottom))


class Crate:
    def __init__(self, x: float, y: float, sprite: pygame.Surface):
        self.rect = pygame.Rect(int(x - 13), int(y - 26), 26, 26)
        self.sprite = sprite
        self.bob = 0.0

    def update(self):
        self.bob += 0.08

    def draw(self, surf):
        y_off = math.sin(self.bob) * 2
        r = self.sprite.get_rect(midbottom=(self.rect.centerx, self.rect.bottom + int(y_off)))
        surf.blit(self.sprite, r)


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------


class Game:
    def __init__(self, screen: pygame.Surface):
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.font_big = pygame.font.SysFont("arialblack,arial", 42, bold=True)
        self.font = pygame.font.SysFont("arial", 18, bold=True)
        self.font_small = pygame.font.SysFont("arial", 14)
        self.current_map_id = "original"
        self._load_map(self.current_map_id)
        self.mk_small_frames = [make_mega_knight("small", frame=f) for f in range(4)]
        self.mk_big_frames = [make_mega_knight("big", frame=f) for f in range(4)]
        self.mk_fly_frames = [make_mega_knight("flying", frame=f) for f in range(4)]
        self.crate_sprite = make_crate()
        self.bombardillo_frames = {
            True: [make_bombardillo(True, frame=f) for f in range(4)],
            False: [make_bombardillo(False, frame=f) for f in range(4)],
        }
        self.bomb_sprite = make_bomb_sprite()
        self.bg = self._make_background()
        self.high_score = load_high_score()
        self.unlocks = load_unlocks()
        self.player_skin = "tralalero"
        # menu selection state
        self.map_ids = list(MAPS.keys())
        self.mode_ids = list(MODES.keys())
        self.selected_map_idx = 0
        self.selected_mode_idx = 0
        self.menu_col = 0  # 0 = maps column, 1 = modes column
        # bootstrap an empty run so draw() doesn't crash before start
        self.reset(to_menu=True)

    def _load_map(self, map_id: str):
        data = MAPS[map_id]
        self.platforms = make_platform_rects(map_id)
        self.pit_rect = pygame.Rect(*data["pit"])
        self.enemy_spawn = data["enemy_spawn"]

    def _make_background(self) -> pygame.Surface:
        s = pygame.Surface((SCREEN_W, SCREEN_H))
        # blue-sky gradient
        for y in range(SCREEN_H):
            t = y / SCREEN_H
            r = int(SKY_TOP[0] * (1 - t) + SKY_BOTTOM[0] * t)
            g = int(SKY_TOP[1] * (1 - t) + SKY_BOTTOM[1] * t)
            b = int(SKY_TOP[2] * (1 - t) + SKY_BOTTOM[2] * t)
            pygame.draw.line(s, (r, g, b), (0, y), (SCREEN_W, y))

        # clouds (deterministic layout)
        rng = random.Random(42)
        for _ in range(5):
            cx = rng.randint(40, SCREEN_W - 40)
            cy = rng.randint(40, 160)
            self._draw_cloud(s, cx, cy, rng.randint(50, 90))

        # distant mountains (lightest, farthest back)
        for i, (mx, my, mw, mh) in enumerate([
            (-60, 230, 320, 150),
            (200, 210, 380, 180),
            (520, 240, 340, 150),
            (780, 220, 260, 170),
        ]):
            color = MOUNTAIN_BACK
            pygame.draw.polygon(
                s, color,
                [(mx, my + mh), (mx + mw // 2, my), (mx + mw, my + mh)],
            )

        # mid-range mountains (greener, with one hosting a waterfall)
        # waterfall mountain — peak at (260, 190), base spans 60..440
        pygame.draw.polygon(
            s, MOUNTAIN_MID,
            [(60, 380), (260, 190), (440, 380)],
        )
        # snow cap
        pygame.draw.polygon(
            s, MOUNTAIN_SNOW,
            [(240, 210), (260, 190), (280, 210), (272, 220), (248, 220)],
        )
        # second mid mountain
        pygame.draw.polygon(
            s, MOUNTAIN_MID,
            [(560, 380), (740, 220), (920, 380)],
        )
        pygame.draw.polygon(
            s, MOUNTAIN_SNOW,
            [(724, 238), (740, 220), (756, 238), (750, 246), (730, 246)],
        )

        # near mountain (darkest, front)
        pygame.draw.polygon(
            s, MOUNTAIN_FRONT,
            [(-40, 420), (160, 300), (380, 420)],
        )
        pygame.draw.polygon(
            s, MOUNTAIN_FRONT,
            [(620, 420), (820, 310), (1000, 420)],
        )

        # static waterfall carve (blue strip running down the waterfall mountain's front face)
        # will be overpainted with animated foam in draw()
        pygame.draw.polygon(
            s, WATERFALL_MID,
            [(252, 210), (268, 210), (276, 378), (244, 378)],
        )

        # ground band (behind the platforms) — a grassy strip
        pygame.draw.rect(s, (86, 148, 78), (0, 420, SCREEN_W, SCREEN_H - 420))
        pygame.draw.rect(s, (62, 116, 58), (0, 418, SCREEN_W, 4))

        # store waterfall bounds for animation
        self._waterfall_rect = pygame.Rect(244, 210, 32, 168)
        return s

    def _draw_cloud(self, surf, cx: int, cy: int, size: int):
        # soft cloud: overlapping ellipses
        w = size
        h = int(size * 0.55)
        pygame.draw.ellipse(surf, CLOUD_SHADE, (cx - w // 2, cy - h // 2 + 2, w, h))
        pygame.draw.ellipse(surf, CLOUD, (cx - w // 2, cy - h // 2, w, h))
        pygame.draw.ellipse(surf, CLOUD, (cx - w // 2 - 12, cy - h // 2 + 6, w // 2, h - 6))
        pygame.draw.ellipse(surf, CLOUD, (cx + w // 2 - 16, cy - h // 2 + 4, w // 2, h - 4))

    def _draw_waterfall(self, surf):
        rect = self._waterfall_rect
        # animate scrolling stripes for water flow
        self.waterfall_offset = (self.waterfall_offset + 2.5) % 14
        off = int(self.waterfall_offset)
        # base water
        pygame.draw.rect(surf, WATERFALL_MID, rect)
        # moving lighter stripes
        for y in range(rect.top - 14 + off, rect.bottom, 14):
            stripe = pygame.Rect(rect.left + 4, y, rect.width - 8, 4)
            clipped = stripe.clip(rect)
            if clipped.height > 0:
                pygame.draw.rect(surf, WATERFALL_TOP, clipped)
        # top foam
        pygame.draw.ellipse(
            surf, WATERFALL_FOAM,
            (rect.left - 4, rect.top - 4, rect.width + 8, 8),
        )
        # bottom mist/foam pool
        pygame.draw.ellipse(
            surf, WATERFALL_FOAM,
            (rect.left - 10, rect.bottom - 10, rect.width + 20, 14),
        )
        pygame.draw.ellipse(
            surf, WATERFALL_TOP,
            (rect.left - 6, rect.bottom - 6, rect.width + 12, 10),
        )

    def reset(self, to_menu: bool = False):
        self.player = Player(SCREEN_W // 2 - 14, 500, skin=self.player_skin)
        self.projectiles: list[Projectile] = []
        self.flame_cones: list[FlameCone] = []
        self.fire_patches: list[FirePatch] = []
        self.effects: list = []
        self.enemies: list[Enemy] = []
        self.bombardillos: list[Bombardillo] = []
        self.bombs: list[Bomb] = []
        self.crate: Crate | None = None
        self.spawn_timer = 60
        self.bombardillo_timer = random.randint(25 * FPS, 45 * FPS)
        self.score = 0
        self.kills = 0
        self.kills_on_original = 0
        self.alerts: list[list] = []
        self.waterfall_offset = 0.0
        self.death_message = ""
        if to_menu:
            self.state = "MENU"
            return
        # character select on game start if sahur is unlocked
        if self.unlocks.get("sahur_skin"):
            self.state = "CHAR_SELECT"
        else:
            self.state = "PLAYING"
        self._spawn_crate()

    def _start_game(self):
        self.current_map_id = self.map_ids[self.selected_map_idx]
        self.current_mode_id = self.mode_ids[self.selected_mode_idx]
        self._load_map(self.current_map_id)
        mode = MODES[self.current_mode_id]
        # apply mode hooks
        self.spawn_rate = mode.get("enemy_spawn_rate", 1.0)
        starting = mode.get("starting_weapon", "Pistol")
        self.reset()
        self.player.switch_weapon(starting)

    def _spawn_crate(self):
        # pick random platform top (excluding pit and current platforms already occupied)
        tries = 20
        while tries > 0:
            rect, side = random.choice(self.platforms)
            x = random.randint(rect.left + 20, rect.right - 20)
            y = rect.top
            # not too close to player
            if abs(x - self.player.rect.centerx) > 40 or abs(y - self.player.rect.bottom) > 40:
                self.crate = Crate(x, y, self.crate_sprite)
                return
            tries -= 1
        # fallback
        self.crate = Crate(SCREEN_W // 2, 490, self.crate_sprite)

    def _show_alert(self, text: str, color: tuple = (255, 240, 120), frames: int = 180):
        self.alerts.append([text, color, frames, frames])

    def _on_kill(self):
        self.kills += 1
        if self.current_map_id == "original":
            self.kills_on_original += 1
        if (
            self.kills >= DOUBLE_JUMP_KILLS
            and not self.player.double_jump_unlocked
        ):
            self.player.double_jump_unlocked = True
            self.player.double_jump_charges = DOUBLE_JUMP_CHARGES
            self._show_alert("DOUBLE JUMP UNLOCKED!", (120, 220, 255))
        if self.kills >= JETBOOTS_KILLS and not self.player.jetboots_unlocked:
            self.player.jetboots_unlocked = True
            self._show_alert("JET BOOTS UNLOCKED! (hold jump)", (255, 180, 80))
        if self.kills > 0 and self.kills % AVATAR_KILLS == 0:
            self.player.enter_avatar_state()
            self._show_alert("AVATAR STATE!", (120, 200, 255), frames=180)
        if (
            self.kills_on_original >= SAHUR_KILLS
            and not self.unlocks.get("sahur_skin")
        ):
            self.unlocks["sahur_skin"] = True
            save_unlocks(self.unlocks)

    def _spawn_enemy(self):
        r = random.random()
        if r < 0.55:
            self.enemies.append(Enemy("small", self.mk_small_frames, self.enemy_spawn))
        elif r < 0.80:
            self.enemies.append(Enemy("big", self.mk_big_frames, self.enemy_spawn))
        else:
            self.enemies.append(Enemy("flying", self.mk_fly_frames, self.enemy_spawn))

    def handle_events(self) -> bool:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    if self.state == "MENU":
                        return False
                    # return to menu from gameplay / game over / char select
                    self.reset(to_menu=True)
                    continue
                if self.state == "MENU":
                    if ev.key == pygame.K_LEFT:
                        self.menu_col = 0
                    elif ev.key == pygame.K_RIGHT:
                        self.menu_col = 1
                    elif ev.key == pygame.K_UP:
                        if self.menu_col == 0:
                            self.selected_map_idx = (self.selected_map_idx - 1) % len(self.map_ids)
                        else:
                            self.selected_mode_idx = (self.selected_mode_idx - 1) % len(self.mode_ids)
                    elif ev.key == pygame.K_DOWN:
                        if self.menu_col == 0:
                            self.selected_map_idx = (self.selected_map_idx + 1) % len(self.map_ids)
                        else:
                            self.selected_mode_idx = (self.selected_mode_idx + 1) % len(self.mode_ids)
                    elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self._start_game()
                elif self.state == "PLAYING":
                    if ev.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.player.jump_key_down = True
                        self.player.jump(self)
                    if ev.key in (pygame.K_DOWN, pygame.K_s):
                        self.player.drop_through = True
                elif self.state == "GAME_OVER":
                    if ev.key == pygame.K_r:
                        self._start_game()
                elif self.state == "CHAR_SELECT":
                    if ev.key == pygame.K_1:
                        self.player_skin = "tralalero"
                        self.player.skin = "tralalero"
                        self.player._load_sprites()
                        self.state = "PLAYING"
                    elif ev.key == pygame.K_2 and self.unlocks.get("sahur_skin"):
                        self.player_skin = "sahur"
                        self.player.skin = "sahur"
                        self.player._load_sprites()
                        self.state = "PLAYING"
            if ev.type == pygame.KEYUP:
                if ev.key in (pygame.K_DOWN, pygame.K_s):
                    self.player.drop_through = False
                if ev.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    self.player.on_jump_key_release()
        return True

    def update(self):
        if self.state != "PLAYING":
            return
        for a in self.alerts:
            a[2] -= 1
        self.alerts[:] = [a for a in self.alerts if a[2] > 0]
        keys = pygame.key.get_pressed()
        # fire held
        if keys[pygame.K_x] or keys[pygame.K_j] or keys[pygame.K_LCTRL]:
            self.player.try_fire(self)

        self.player.update(self, keys)

        # crate pickup
        if self.crate and self.player.rect.colliderect(self.crate.rect):
            self.score += 1
            name = random.choice([w for w in WEAPON_NAMES if w != self.player.weapon])
            self.player.switch_weapon(name)
            self._spawn_crate()
        if self.crate:
            self.crate.update()

        # spawn enemies over time, escalating
        self.spawn_timer -= 1
        if self.spawn_timer <= 0:
            self._spawn_enemy()
            base = max(45, 150 - self.score * 3)
            rate = getattr(self, "spawn_rate", 1.0) or 1.0
            self.spawn_timer = int((base + random.randint(-10, 15)) / rate)

        for e in self.enemies:
            e.update(self)

        for p in self.projectiles:
            p.update(self)
        self.projectiles = [p for p in self.projectiles if not p.dead]

        # bombardillo fly-bys
        self.bombardillo_timer -= 1
        if self.bombardillo_timer <= 0 and not self.bombardillos:
            self.bombardillos.append(Bombardillo(self))
            self.bombardillo_timer = random.randint(25 * FPS, 45 * FPS)
        for bd in self.bombardillos:
            bd.update(self)
        self.bombardillos = [b for b in self.bombardillos if not b.dead]
        for bomb in self.bombs:
            bomb.update(self)
        self.bombs = [b for b in self.bombs if not b.dead]

        # flame cones (one-frame rectangles handled in update here)
        for fc in self.flame_cones[:]:
            for e in self.enemies:
                if fc.rect.colliderect(e.rect):
                    e.hit(1)
            fc.life -= 1
            if fc.life <= 0:
                self.flame_cones.remove(fc)

        for fp in self.fire_patches:
            fp.update(self)
        self.fire_patches = [f for f in self.fire_patches if not f.dead]

        for eff in self.effects:
            eff.update(self)
        self.effects = [e for e in self.effects if not e.dead]

        # katana hits
        kr = self.player.katana_rect()
        if kr is not None:
            for e in self.enemies:
                if kr.colliderect(e.rect):
                    e.hit(3, knockback_x=self.player.katana_dir * 4, knockback_y=-2)

        # projectile / enemy hits
        for p in self.projectiles:
            if p.dead:
                continue
            for e in self.enemies:
                if id(e) in p.hit:
                    continue
                if p.rect.colliderect(e.rect):
                    e.hit(p.damage, knockback_x=p.owner_dir * 2)
                    if p.kind == "rocket":
                        p._explode(self, radius=70, damage=3)
                        break
                    elif p.kind == "grenade":
                        p._explode(self, radius=70, damage=3)
                        break
                    elif p.kind == "boomerang":
                        p.hit.add(id(e))
                        # boomerang keeps going
                    else:
                        p.dead = True
                        break

        # player death: enemy body contact (skip dead enemies)
        if self.state == "PLAYING":
            for e in self.enemies:
                if e.dead:
                    continue
                if self.player.rect.colliderect(e.rect):
                    self.die("Touched a Mega Knight!")
                    break

        # count kills and sweep dead enemies
        for e in self.enemies:
            if e.dead:
                self._on_kill()
        self.enemies = [e for e in self.enemies if not e.dead]

        # high score
        if self.score > self.high_score:
            self.high_score = self.score

    def die(self, msg: str):
        self.state = "GAME_OVER"
        self.death_message = msg
        save_high_score(self.high_score)

    def draw(self):
        s = self.screen
        s.blit(self.bg, (0, 0))
        if self.state == "MENU":
            self._draw_menu(s)
            return
        # animated waterfall overlay
        self._draw_waterfall(s)
        # bombardillos fly between background and gameplay
        for bd in self.bombardillos:
            bd.draw(s)
        # pit rendered as darker stripe
        pygame.draw.rect(s, PIT_COLOR, self.pit_rect)
        # platforms (wooden)
        for rect, side in self.platforms:
            if side == "all":
                pygame.draw.rect(s, PLATFORM_FILL, rect)
                pygame.draw.rect(s, PLATFORM_EDGE, rect, 2)
                # subtle wood grain
                for gy in range(rect.top + 6, rect.bottom - 2, 8):
                    pygame.draw.line(
                        s, PLATFORM_EDGE, (rect.left + 4, gy), (rect.right - 4, gy), 1
                    )
            else:
                pygame.draw.rect(s, (118, 84, 52), rect)
                pygame.draw.rect(s, PLATFORM_EDGE, rect, 1)
                pygame.draw.line(
                    s, ACCENT, (rect.left, rect.top), (rect.right, rect.top), 2
                )

        # spawn marker (subtle glowing dot at top)
        sx, sy = self.enemy_spawn
        pulse = (math.sin(pygame.time.get_ticks() * 0.006) + 1) / 2
        r = int(6 + pulse * 4)
        pygame.draw.circle(s, (220, 70, 120), (sx, sy - 20), r, 2)
        pygame.draw.circle(s, (250, 120, 160), (sx, sy - 20), 2)

        # fire patches (behind enemies)
        for fp in self.fire_patches:
            fp.draw(s)

        # crate
        if self.crate:
            self.crate.draw(s)

        # projectiles
        for p in self.projectiles:
            p.draw(s)

        # flame cones (short-lived, drawn as cone)
        for fc in self.flame_cones:
            self._draw_flame_cone(s, fc)

        # effects (explosions, lightning)
        for eff in self.effects:
            eff.draw(s)

        # enemies
        for e in self.enemies:
            e.draw(s)

        # bombs (in front of gameplay)
        for bomb in self.bombs:
            bomb.draw(s)

        # player
        self.player.draw(s)

        # HUD
        self._draw_hud(s)

        if self.state == "GAME_OVER":
            self._draw_game_over(s)
        elif self.state == "CHAR_SELECT":
            self._draw_char_select(s)

    def _draw_flame_cone(self, surf, fc: FlameCone):
        d = fc.dir
        x, y = fc.x, fc.y
        for i in range(22):
            ox = d * (i * 7 + random.randint(-1, 1))
            oy = random.randint(-6, 6) + math.sin(pygame.time.get_ticks() * 0.02 + i) * 3
            r = max(2, 10 - (i * 3) // 4)
            pygame.draw.circle(surf, (255, 80, 30), (int(x + ox), int(y + oy)), r)
            pygame.draw.circle(surf, (255, 180, 50), (int(x + ox), int(y + oy)), max(1, r - 3))
            pygame.draw.circle(surf, (255, 240, 180), (int(x + ox), int(y + oy)), max(1, r - 6))

    def _draw_hud(self, surf):
        # score
        txt = self.font.render(f"Crates: {self.score}", True, TEXT_COLOR)
        surf.blit(txt, (14, 10))
        # weapon (or avatar status)
        if self.player.avatar_timer > 0:
            secs = self.player.avatar_timer / FPS
            wtxt = self.font.render(
                f"AVATAR STATE   [{secs:.1f}s]", True, (140, 210, 255)
            )
        else:
            spec = WEAPONS[self.player.weapon]
            ammo = "∞" if self.player.ammo < 0 else str(self.player.ammo)
            wtxt = self.font.render(
                f"{self.player.weapon}   [{ammo}]", True, spec.color
            )
        surf.blit(wtxt, (14, 34))
        # high score
        hs = self.font.render(f"High Score: {self.high_score}", True, ACCENT)
        surf.blit(hs, (SCREEN_W - hs.get_width() - 14, 10))
        # controls hint
        hint = self.font_small.render(
            "← →: move   Space/↑: jump (hold for higher)   ↓: drop   X: fire   R: restart   Esc: quit",
            True,
            (180, 180, 210),
        )
        surf.blit(hint, (14, SCREEN_H - 20))
        # unlock alerts
        y = 80
        for text, color, remaining, total in self.alerts:
            fade = min(1.0, remaining / 30.0)
            alpha = int(255 * fade)
            label = self.font_big.render(text, True, color)
            label.set_alpha(alpha)
            bg = pygame.Surface((label.get_width() + 32, label.get_height() + 16), pygame.SRCALPHA)
            bg.fill((0, 0, 0, int(160 * fade)))
            x = SCREEN_W // 2 - bg.get_width() // 2
            surf.blit(bg, (x, y - 8))
            surf.blit(label, (SCREEN_W // 2 - label.get_width() // 2, y))
            y += bg.get_height() + 6

    def _draw_menu(self, surf):
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 170))
        surf.blit(dim, (0, 0))

        title = self.font_big.render("SUPER BRAINROT BOX", True, ACCENT)
        surf.blit(title, title.get_rect(center=(SCREEN_W // 2, 90)))
        sub = self.font.render("Pick a map and a mode", True, TEXT_COLOR)
        surf.blit(sub, sub.get_rect(center=(SCREEN_W // 2, 130)))

        col_w = 340
        col_gap = 40
        total_w = col_w * 2 + col_gap
        left_x = (SCREEN_W - total_w) // 2
        right_x = left_x + col_w + col_gap
        top_y = 180
        row_h = 36

        def draw_column(x: int, header: str, items: list[tuple[str, dict]],
                        selected_idx: int, focused: bool):
            hdr = self.font.render(header, True, ACCENT if focused else TEXT_COLOR)
            surf.blit(hdr, (x, top_y - 30))
            box = pygame.Rect(x - 10, top_y - 6, col_w + 20, row_h * max(1, len(items)) + 12)
            border = ACCENT if focused else (120, 120, 140)
            pygame.draw.rect(surf, (0, 0, 0, 0), box)
            pygame.draw.rect(surf, border, box, 2, border_radius=6)
            for i, (_key, data) in enumerate(items):
                y = top_y + i * row_h
                is_sel = (i == selected_idx)
                if is_sel:
                    sel_rect = pygame.Rect(x - 6, y - 4, col_w + 12, row_h - 4)
                    pygame.draw.rect(
                        surf, ACCENT if focused else (80, 80, 100), sel_rect,
                        border_radius=4,
                    )
                label = self.font.render(
                    data.get("name", _key), True,
                    (20, 20, 30) if is_sel and focused else TEXT_COLOR,
                )
                surf.blit(label, (x, y))

        map_items = [(k, MAPS[k]) for k in self.map_ids]
        mode_items = [(k, MODES[k]) for k in self.mode_ids]
        draw_column(left_x, "MAP", map_items, self.selected_map_idx, self.menu_col == 0)
        draw_column(right_x, "MODE", mode_items, self.selected_mode_idx, self.menu_col == 1)

        # description of current highlight
        sel_map = MAPS[self.map_ids[self.selected_map_idx]]
        sel_mode = MODES[self.mode_ids[self.selected_mode_idx]]
        desc_y = top_y + row_h * max(len(self.map_ids), len(self.mode_ids)) + 40
        for i, line in enumerate(
            (
                f"Map: {sel_map.get('description', '')}",
                f"Mode: {sel_mode.get('description', '')}",
            )
        ):
            txt = self.font_small.render(line, True, (210, 210, 230))
            surf.blit(txt, txt.get_rect(center=(SCREEN_W // 2, desc_y + i * 20)))

        hint = self.font_small.render(
            "← → switch column   ↑ ↓ select   Enter/Space: start   Esc: quit",
            True, (200, 200, 220),
        )
        surf.blit(hint, hint.get_rect(center=(SCREEN_W // 2, SCREEN_H - 40)))

    def _draw_char_select(self, surf):
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 180))
        surf.blit(dim, (0, 0))
        title = self.font_big.render("CHOOSE YOUR FIGHTER", True, ACCENT)
        surf.blit(title, title.get_rect(center=(SCREEN_W // 2, 120)))

        # tralalero preview
        tral = make_tralalero(True)
        tral = pygame.transform.scale(tral, (tral.get_width() * 3, tral.get_height() * 3))
        surf.blit(tral, tral.get_rect(center=(SCREEN_W // 3, SCREEN_H // 2)))
        lbl1 = self.font.render("1 — Tralalero Tralala", True, TEXT_COLOR)
        surf.blit(lbl1, lbl1.get_rect(center=(SCREEN_W // 3, SCREEN_H // 2 + 120)))

        # sahur preview
        sahur = make_tung_tung(True)
        sahur = pygame.transform.scale(
            sahur, (sahur.get_width() * 3, sahur.get_height() * 3)
        )
        surf.blit(sahur, sahur.get_rect(center=(2 * SCREEN_W // 3, SCREEN_H // 2)))
        lbl2 = self.font.render(
            "2 — Tung-Tung-Tung Sahur", True, TEXT_COLOR,
        )
        surf.blit(lbl2, lbl2.get_rect(center=(2 * SCREEN_W // 3, SCREEN_H // 2 + 120)))

        hint = self.font_small.render(
            "Press 1 or 2 to pick your fighter", True, (200, 200, 220),
        )
        surf.blit(hint, hint.get_rect(center=(SCREEN_W // 2, SCREEN_H - 80)))

    def _draw_game_over(self, surf):
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        surf.blit(dim, (0, 0))
        title = self.font_big.render("GAME OVER", True, DANGER)
        surf.blit(title, title.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 - 60)))
        msg = self.font.render(self.death_message, True, TEXT_COLOR)
        surf.blit(msg, msg.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 - 18)))
        score_t = self.font.render(
            f"Crates collected: {self.score}     High score: {self.high_score}",
            True,
            ACCENT,
        )
        surf.blit(score_t, score_t.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 14)))
        again = self.font.render("Press R to brainrot again, Esc to quit", True, TEXT_COLOR)
        surf.blit(again, again.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 48)))

    def run(self):
        while True:
            if not self.handle_events():
                break
            self.update()
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def load_high_score() -> int:
    try:
        return int(SAVE_PATH.read_text().strip())
    except (FileNotFoundError, ValueError, OSError):
        return 0


def save_high_score(val: int):
    try:
        SAVE_PATH.write_text(str(int(val)))
    except OSError:
        pass


def load_unlocks() -> dict:
    try:
        data = json.loads(UNLOCKS_PATH.read_text())
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, ValueError, OSError):
        return {}


def save_unlocks(data: dict):
    try:
        UNLOCKS_PATH.write_text(json.dumps(data))
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main():
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Super Brainrot Box")
    game = Game(screen)
    try:
        game.run()
    finally:
        save_high_score(game.high_score)
        pygame.quit()


if __name__ == "__main__":
    main()

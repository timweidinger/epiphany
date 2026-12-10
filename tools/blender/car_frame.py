"""
Shared dimensions of the Act 1 sedan (the Meridian Alder, a late-1990s compact family sedan, invented brand).

Car-local glTF Y-up meters: x across the car (+x is the passenger side, -x the driver's side), y up from the
ground, z along the car with the nose at -z (the car is parked nose toward the garage's back wall).
z = 0 is the middle of the overall length. garage_car.py places the car root in the garage.

garage_car.py builds the body skin, hood, doors, glass, lamps, bumpers and wheels; car_engine.py builds
everything in the engine bay below the hood; car_interior.py builds the cabin. All three read these numbers.
"""

# Overall size (class of a 1998 compact sedan)
LENGTH = 4.42
WIDTH = 1.69
HEIGHT = 1.385
NOSE_Z = -LENGTH / 2
TAIL_Z = LENGTH / 2

# Wheels: 185/65 R14 on steel wheels with plastic covers
WHEELBASE = 2.60
FRONT_AXLE_Z = NOSE_Z + 0.90
REAR_AXLE_Z = FRONT_AXLE_Z + WHEELBASE
TRACK = 1.46
TIRE_RADIUS = 0.296          # loaded radius
TIRE_WIDTH = 0.185
RIM_RADIUS = 14 * 0.0254 / 2
WHEEL_Y = TIRE_RADIUS
ARCH_RADIUS = 0.345          # wheel opening in the skin, around the axle
SILL_Y = 0.165               # bottom of the rocker panel

# Front end
BUMPER_FRONT_Y = (0.22, 0.56)
HOOD_FRONT = (-2.02, 0.735)   # (z, y) of the hood's leading edge, closed
COWL = (-0.93, 0.925)         # (z, y) where the hood meets the cowl and the windshield base
HOOD_HALF_W_FRONT = 0.62
HOOD_HALF_W_REAR = 0.70
HOOD_HINGE = (-0.95, 0.905)   # (z, y) of the hood hinge axis (runs along x at |x| = 0.66)
HOOD_HINGE_HALF_X = 0.66
HOOD_OPEN_DEG = 52.0          # how far the hood is propped open

# Greenhouse
WINDSHIELD_TOP = (-0.08, 1.365)
ROOF_PEAK = (0.30, HEIGHT)
REAR_WINDOW_TOP = (0.78, 1.355)
REAR_DECK = (1.40, 0.985)     # base of the rear window, front of the trunk lid
TRUNK_REAR = (2.12, 0.955)
BELT_Y_FRONT = 0.985          # bottom edge of the side glass at the A-pillar
BELT_Y_REAR = 1.005           # at the C-pillar
ROOF_HALF_W = 0.585
SHOULDER_HALF_W = WIDTH / 2

# Doors (z of the shut lines on the outer skin)
FRONT_DOOR_Z = (-0.86, 0.20)
REAR_DOOR_Z = (0.22, 1.06)
DOOR_HINGE_Z = -0.875         # driver's door hinge axis, near-vertical, just behind the fender's rear edge
DOOR_HINGE_HALF_X = 0.80
DOOR_OPEN_DEG = 0.0           # closed by default; the story opens it to about 60 degrees

# Engine bay (inside the fenders, below the closed hood)
BAY_Z = (-1.95, -0.96)        # radiator core support front face to the firewall (headlamps sit in front)
BAY_HALF_W = 0.66             # inner fender aprons
BAY_FLOOR_Y = 0.24            # lowest structure you can see (subframe, splash shield at 0.20)
STRUT_TOWER_Z = FRONT_AXLE_Z + 0.04
RADIATOR_SUPPORT_TOP_Y = 0.70
PROP_ROD_BASE = (0.57, 0.699, -1.89)   # (x, y, z) pivot clip of the hood prop rod, outboard on the radiator support
PROP_ROD_HOOD_HOLE = (0.55, -1.70)     # (x, z) of the seat hole in the hood's inner panel, hood closed

# Cabin (driver at -x)
FLOOR_Y = 0.27
DRIVER_X = -0.37
SEAT_H_POINT = (DRIVER_X, 0.50, 0.08)  # hip point of the front seats
STEERING_CENTER = (DRIVER_X, 0.875, -0.43)
STEERING_TILT_DEG = 24.0                # wheel plane from vertical, top leaning toward the windshield
IGNITION = (DRIVER_X + 0.095, 0.79, -0.555)  # lock cylinder face on the right of the column
DASH_TOP_Y = 0.975


def axle_points():
    """(x, y, z) wheel centers: front left, front right, rear left, rear right."""
    h = TRACK / 2
    return [(-h, WHEEL_Y, FRONT_AXLE_Z), (h, WHEEL_Y, FRONT_AXLE_Z), (-h, WHEEL_Y, REAR_AXLE_Z), (h, WHEEL_Y, REAR_AXLE_Z)]

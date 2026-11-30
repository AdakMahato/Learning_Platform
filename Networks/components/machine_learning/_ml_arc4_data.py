"""Shared, fixed regression datasets for Arc 4 - plain Python lists (not
even a DataFrame is needed for most of these), reused across several
Arc 4 components so every activity that references "the delivery
dataset" or "the fuel dataset" means the same numbers. Private module
(leading underscore, not registered in the visualization registry) -
mirrors components/_ml_arc2_data.py's role for Arc 2.
"""

from __future__ import annotations

# Primary context: DashDrop delivery time vs. distance - roughly linear
# with realistic noise, small enough to eyeball a trend.
DELIVERY_DISTANCE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
DELIVERY_TIME = [13, 16, 21, 24, 27, 32, 34, 40, 42, 47]

# A second delivery-style dataset with a much weaker relationship, used
# wherever an activity wants to contrast "clear trend" vs "weak trend".
DELIVERY_DISTANCE_WEAK = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
DELIVERY_TIME_WEAK = [22, 18, 27, 20, 30, 19, 25, 29, 21, 26]

# Secondary context: house size (in 100s of sqft) vs. price (in $1000s).
HOUSE_SIZE = [8, 10, 12, 14, 15, 18, 20, 22, 24, 26]
HOUSE_PRICE = [150, 175, 205, 230, 240, 275, 305, 320, 360, 385]

# Secondary context: average daily temperature (°C) vs. electricity use (kWh).
TEMPERATURE = [5, 10, 15, 20, 22, 25, 28, 30, 33, 35]
ELECTRICITY_USE = [42, 35, 30, 28, 29, 33, 38, 44, 50, 58]

# Secondary context: study hours vs. exam score.
STUDY_HOURS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
EXAM_SCORE = [42, 48, 55, 58, 63, 68, 74, 78, 84, 90]

# Secondary context: vehicle speed (km/h) vs. fuel consumption (L/100km) -
# genuinely U-shaped/nonlinear, used for the "a straight line can't
# capture this" activities.
SPEED = [20, 30, 40, 50, 60, 70, 80, 90, 100, 110]
FUEL_CONSUMPTION = [9.8, 8.1, 7.0, 6.4, 6.2, 6.5, 7.2, 8.3, 9.9, 11.8]

# Secondary context: price ($) vs. demand (units/day) - a clean negative
# relationship.
PRICE = [5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
DEMAND = [95, 88, 84, 76, 70, 65, 58, 52, 47, 40]

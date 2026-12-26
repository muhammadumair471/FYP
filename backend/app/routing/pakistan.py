"""Public city reference points, GeoNames CC BY 4.0.
https://www.geonames.org/PK/largest-cities-in-pakistan.html
"""

CITIES = (
    ("Punjab", "Lahore", 31.558, 74.351),
    ("Punjab", "Faisalabad", 31.416, 73.090),
    ("Punjab", "Multan", 30.197, 71.478),
    ("Punjab", "Rawalpindi", 33.597, 73.048),
    ("Sindh", "Karachi", 24.861, 67.010),
    ("Khyber Pakhtunkhwa", "Peshawar", 34.008, 71.578),
    ("Balochistan", "Quetta", 30.184, 67.001),
)

PUBLIC_POINTS = frozenset((lat, lon) for _, _, lat, lon in CITIES)

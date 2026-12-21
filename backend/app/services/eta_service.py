from math import radians, sin, cos, asin, sqrt

SPEED_KMPH = 25.0   # simulated average city speed; no real traffic data
CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777), "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867), "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}

def haversine_km(lat1, lng1, lat2, lng2) -> float:
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))

def travel_minutes(user_city: str, r_lat, r_lng) -> int:
    center = CITY_CENTERS.get(user_city)
    if center is None or r_lat is None or r_lng is None:
        return 15                                   # documented fallback when coordinates are missing
    return round(haversine_km(center[0], center[1], r_lat, r_lng) / SPEED_KMPH * 60)

def eta_minutes(prep_minutes: float, user_city: str, r_lat, r_lng) -> int:
    return round(prep_minutes) + travel_minutes(user_city, r_lat, r_lng)
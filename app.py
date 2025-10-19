from flask import Flask, request, jsonify, send_from_directory
import joblib, pandas as pd, os, random, requests
from datetime import datetime
import json
import logging
from functools import lru_cache
import time

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder='static', static_url_path='/static')

MODEL_PATH = os.path.join(os.path.dirname(__file__), 'dynamic_speed_limit_model.pkl')
model = joblib.load(MODEL_PATH)

# Location-based adjustments
LOCATION_ADJUSTMENTS = {
    'school': -10,  # Reduce speed near schools
    'hospital': -10,  # Reduce speed near hospitals
    'residential': -5,  # Slightly reduce speed in residential areas
    'highway': 10,  # Increase speed on highways
    'industrial': 0,  # No adjustment for industrial areas
    'market': -8,  # Reduce speed in market areas due to pedestrians
    'park': -5,  # Reduce speed near parks
    'university': -5,  # Reduce speed near universities
    'commercial': -3,  # Slight reduction in commercial areas
}

# Bangalore-specific location adjustments
BANGALORE_ADJUSTMENTS = {
    'school': -15,  # Further reduce speed near Bangalore schools due to higher density
    'hospital': -12,  # Further reduce speed near Bangalore hospitals
    'residential': -8,  # More reduction in Bangalore residential areas due to narrow roads
    'highway': 5,  # Less increase on Bangalore highways due to congestion
    'industrial': -5,  # Reduce speed in Bangalore industrial areas
    'market': -10,  # Further reduce speed in Bangalore markets due to high pedestrian activity
    'park': -5,  # Same reduction near parks
    'university': -8,  # Further reduce speed near Bangalore universities
    'commercial': -5,  # More reduction in Bangalore commercial areas
}

# API keys - in a production environment, these should be stored securely
# using environment variables or a secure configuration system
# No API key needed for Open-Meteo (free and open-source)
TOMTOM_API_KEY = "YOUR_TOMTOM_API_KEY"     # Replace with your actual API key
MAPBOX_API_KEY = "YOUR_MAPBOX_API_KEY"     # Replace with your actual API key

# Cache for API responses to reduce calls and improve performance
# Cache weather data for 30 minutes (1800 seconds)
@lru_cache(maxsize=100)
def get_cached_weather(lat, lng, timestamp):
    """Cache weather data with timestamp to ensure freshness"""
    # Round coordinates to reduce cache variations
    lat_rounded = round(float(lat), 3)
    lng_rounded = round(float(lng), 3)
    return get_weather_from_api_actual(lat_rounded, lng_rounded)

def get_weather_from_api(lat, lng):
    """Get real weather data from Open-Meteo API with caching"""
    # Create timestamp rounded to 30 minute intervals to ensure cache hits
    timestamp = int(time.time() / 1800) * 1800
    return get_cached_weather(lat, lng, timestamp)

def get_weather_from_api_actual(lat, lng):
    """Actual implementation of Open-Meteo API call (free and open-source) with Bangalore-specific optimizations"""
    try:
        # Check if coordinates are in Bangalore region (approximate bounding box)
        is_bangalore = (12.82 <= float(lat) <= 13.10) and (77.45 <= float(lng) <= 77.76)
        
        if is_bangalore:
            logger.info(f"Fetching Bangalore-specific weather data for coordinates: {lat}, {lng}")
        else:
            logger.info(f"Fetching weather data from Open-Meteo for coordinates: {lat}, {lng}")
        
        # Try to get real weather data from Open-Meteo API (no API key required)
        response = requests.get(
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m,visibility"
        )
        
        if response.status_code == 200:
            data = response.json()
            current = data.get('current', {})
            
            # Extract weather data
            weather_code = current.get('weather_code', 0)
            temp = current.get('temperature_2m', 0)
            humidity = current.get('relative_humidity_2m', 0)
            wind_speed = current.get('wind_speed_10m', 0)
            visibility = current.get('visibility', 10000)
            precipitation = current.get('precipitation', 0)
            
            # Log detailed weather data
            logger.info(f"Open-Meteo weather data: Code={weather_code}, "
                       f"Temp={temp}°C, Humidity={humidity}%, Wind={wind_speed}m/s, "
                       f"Visibility={visibility}m, Precipitation={precipitation}mm")
            
            # Store detailed weather data for potential future use
            detailed_weather = {
                'code': weather_code,
                'temp': temp,
                'humidity': humidity,
                'wind_speed': wind_speed,
                'visibility': visibility,
                'precipitation': precipitation
            }
            
            # Map Open-Meteo weather codes to our categories
            # WMO Weather interpretation codes: https://open-meteo.com/en/docs
            if weather_code in [95, 96, 99]:  # Thunderstorm
                return 'Rainy'
            elif weather_code in [51, 53, 55, 56, 57]:  # Drizzle
                return 'Rainy'
            elif weather_code in [61, 63, 65, 66, 67, 80, 81, 82]:  # Rain
                return 'Rainy'
            elif weather_code in [71, 73, 75, 77, 85, 86]:  # Snow
                return 'Snowy'
            elif weather_code in [45, 48]:  # Fog
                return 'Foggy'
            elif weather_code in [1, 2, 3]:  # Partly cloudy
                return 'Cloudy'
            elif weather_code == 0:  # Clear sky
                return 'Clear'
            else:
                return 'Clear'
        
        logger.info("Successfully retrieved weather data from Open-Meteo API")
        return 'Clear'  # Default fallback
        
        # If API call fails or API key is not set, fall back to simulation
        logger.warning(f"Weather API call failed with status {response.status_code}, falling back to simulation")
        return simulate_weather(lat, lng)
        
    except Exception as e:
        logger.error(f"Error fetching weather data: {e}")
        return simulate_weather(lat, lng)

def simulate_weather(lat=None, lng=None):
    """Simulate weather based on location and season when API fails"""
    logger.info("Using simulated weather data")
    
    if lat is None or lng is None:
        return random.choice(['Clear', 'Rainy', 'Foggy', 'Windy', 'Snowy'])
        
    # For demo, use location data to simulate weather
    if lat > 0:  # Northern hemisphere
        month = datetime.now().month
        if 11 <= month or month <= 2:  # Winter months
            return random.choice(['Snowy', 'Foggy', 'Clear'])
        elif 3 <= month <= 5:  # Spring
            return random.choice(['Rainy', 'Clear', 'Windy'])
        elif 6 <= month <= 8:  # Summer
            return random.choice(['Clear', 'Rainy'])
        else:  # Fall
            return random.choice(['Rainy', 'Foggy', 'Windy'])
    else:  # Southern hemisphere (reversed seasons)
        month = datetime.now().month
        if 5 <= month <= 8:  # Winter months
            return random.choice(['Rainy', 'Foggy', 'Clear'])
        elif 9 <= month <= 11:  # Spring
            return random.choice(['Rainy', 'Clear', 'Windy'])
        elif month == 12 or month <= 2:  # Summer
            return random.choice(['Clear', 'Rainy'])
        else:  # Fall
            return random.choice(['Rainy', 'Foggy', 'Windy'])

# Historical traffic patterns by day of week and hour
# 0 = Monday, 6 = Sunday
TRAFFIC_PATTERNS = {
    # Weekday patterns (Monday-Friday)
    0: {  # Monday
        'morning_rush': {'start': 7, 'end': 9, 'intensity': 0.9},
        'evening_rush': {'start': 16, 'end': 19, 'intensity': 0.9},
        'lunch': {'start': 11, 'end': 13, 'intensity': 0.6}
    },
    1: {  # Tuesday
        'morning_rush': {'start': 7, 'end': 9, 'intensity': 0.85},
        'evening_rush': {'start': 16, 'end': 19, 'intensity': 0.85},
        'lunch': {'start': 11, 'end': 13, 'intensity': 0.6}
    },
    2: {  # Wednesday
        'morning_rush': {'start': 7, 'end': 9, 'intensity': 0.85},
        'evening_rush': {'start': 16, 'end': 19, 'intensity': 0.85},
        'lunch': {'start': 11, 'end': 13, 'intensity': 0.6}
    },
    3: {  # Thursday
        'morning_rush': {'start': 7, 'end': 9, 'intensity': 0.85},
        'evening_rush': {'start': 16, 'end': 19, 'intensity': 0.9},  # Often higher as weekend approaches
        'lunch': {'start': 11, 'end': 13, 'intensity': 0.6}
    },
    4: {  # Friday
        'morning_rush': {'start': 7, 'end': 9, 'intensity': 0.8},
        'evening_rush': {'start': 15, 'end': 19, 'intensity': 1.0},  # Highest of the week
        'lunch': {'start': 11, 'end': 13, 'intensity': 0.7}
    },
    # Weekend patterns
    5: {  # Saturday
        'morning': {'start': 10, 'end': 13, 'intensity': 0.7},  # Shopping/errands
        'afternoon': {'start': 14, 'end': 18, 'intensity': 0.75},  # Entertainment/shopping
        'evening': {'start': 19, 'end': 22, 'intensity': 0.6}  # Dining/entertainment
    },
    6: {  # Sunday
        'morning': {'start': 9, 'end': 12, 'intensity': 0.5},  # Religious services/brunch
        'afternoon': {'start': 13, 'end': 17, 'intensity': 0.65},  # Return from weekend trips
        'evening': {'start': 18, 'end': 20, 'intensity': 0.7}  # Return from weekend trips
    }
}

# Location type traffic multipliers
LOCATION_TRAFFIC_MULTIPLIERS = {
    'school': 1.5,  # Higher traffic around schools
    'university': 1.3,  # Higher traffic around universities
    'hospital': 1.2,  # Steady traffic around hospitals
    'commercial': 1.3,  # Shopping areas
    'market': 1.4,  # Markets have high pedestrian and vehicle traffic
    'residential': 0.8,  # Residential areas typically have less traffic
    'highway': 1.1,  # Highways have high volume but flowing traffic
    'industrial': 1.0,  # Industrial areas have steady traffic
    'rural': 0.5,  # Rural areas have less traffic
    'park': 0.7,  # Parks have less traffic
    'downtown': 1.5,  # Downtown areas have high traffic
    'suburb': 0.9  # Suburbs have moderate traffic
}

@lru_cache(maxsize=100)
def get_cached_traffic(lat, lng, timestamp):
    """Cache traffic data with timestamp to ensure freshness"""
    # Round coordinates to reduce cache variations
    lat_rounded = round(float(lat), 3)
    lng_rounded = round(float(lng), 3)
    return get_traffic_from_api(lat_rounded, lng_rounded)

def estimate_traffic_from_location(location_data, lat, lng):
    """Get traffic data from TomTom API or fall back to estimation"""
    try:
        # Create timestamp rounded to 5 minute intervals to ensure cache hits
        # Traffic data needs to be more current than weather
        timestamp = int(time.time() / 300) * 300
        return get_cached_traffic(lat, lng, timestamp)
    except Exception as e:
        logger.error(f"Error in traffic estimation, falling back to simulation: {e}")
        return estimate_traffic_from_patterns(location_data, lat, lng)

def get_traffic_from_api(lat, lng):
    """Get real-time traffic data from TomTom API"""
    try:
        logger.info(f"Fetching traffic data for coordinates: {lat}, {lng}")
        
        # TomTom Traffic API - Flow segment data
        # Documentation: https://developer.tomtom.com/traffic-api/documentation/traffic-flow/flow-segment-data
        response = requests.get(
            f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json",
            params={
                'point': f"{lat},{lng}",
                'key': TOMTOM_API_KEY
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Log the full response for debugging
            logger.debug(f"TomTom Traffic API response: {data}")
            
            # Extract traffic flow data
            flow_data = data.get('flowSegmentData', {})
            
            # Get current speed and free flow speed
            current_speed = flow_data.get('currentSpeed', 0)
            free_flow_speed = flow_data.get('freeFlowSpeed', 1)  # Avoid division by zero
            
            # Calculate congestion level as a ratio of current to free flow speed
            if free_flow_speed > 0:
                congestion_ratio = current_speed / free_flow_speed
            else:
                congestion_ratio = 1.0
                
            # Get traffic confidence and jam factor if available
            confidence = flow_data.get('confidence', 0.5)
            jam_factor = flow_data.get('jamFactor', 0)
            
            logger.info(f"Traffic data: Current Speed={current_speed}, Free Flow Speed={free_flow_speed}, "
                       f"Congestion Ratio={congestion_ratio:.2f}, Jam Factor={jam_factor}")
            
            # Determine traffic level based on congestion ratio and jam factor
            if congestion_ratio < 0.5 or jam_factor > 8:
                return 'High'
            elif congestion_ratio < 0.8 or jam_factor > 4:
                return 'Medium'
            else:
                return 'Low'
        
        # If API call fails, fall back to pattern-based estimation
        logger.warning(f"Traffic API call failed with status {response.status_code}, falling back to estimation")
        return estimate_traffic_from_patterns(None, lat, lng)
        
    except Exception as e:
        logger.error(f"Error fetching traffic data: {e}")
        return estimate_traffic_from_patterns(None, lat, lng)

def estimate_traffic_from_patterns(location_data, lat, lng):
    """Estimate traffic based on location type, time of day, and historical patterns"""
    logger.info("Using pattern-based traffic estimation")
    
    if not location_data or 'address' not in location_data:
        return simulate_traffic()
    
    address = location_data['address'].lower()
    now = datetime.now()
    hour = now.hour
    day_of_week = now.weekday()  # 0 = Monday, 6 = Sunday
    
    # Base traffic intensity from historical patterns
    base_intensity = 0.3  # Default low traffic
    
    # Check if current time falls within any peak periods for today
    day_patterns = TRAFFIC_PATTERNS.get(day_of_week, {})
    for period, time_range in day_patterns.items():
        if time_range['start'] <= hour <= time_range['end']:
            base_intensity = time_range['intensity']
            break
    
    # Apply location-based multipliers
    location_multiplier = 1.0
    for location_type, multiplier in LOCATION_TRAFFIC_MULTIPLIERS.items():
        if location_type in address:
            location_multiplier = max(location_multiplier, multiplier)
    
    # Special case for school zones - only during school days and hours
    if 'school' in address and 0 <= day_of_week <= 4:  # Weekdays
        if 7 <= hour <= 9 or 14 <= hour <= 16:  # School start/end times
            location_multiplier = max(location_multiplier, 1.8)  # Very high during school drop-off/pickup
    
    # Special case for shopping areas - busier on weekends
    if any(key in address for key in ['mall', 'shop', 'market', 'commercial']):
        if day_of_week >= 5:  # Weekend
            location_multiplier = max(location_multiplier, 1.5)
    
    # Calculate final traffic intensity
    final_intensity = base_intensity * location_multiplier
    
    # Convert to traffic categories
    if final_intensity >= 0.8:
        return 'High'
    elif final_intensity >= 0.4:
        return 'Medium'
    else:
        return 'Low'

def simulate_traffic():
    """Generate random traffic condition when no data is available"""
    logger.info("Using simulated traffic data")
    return random.choice(['Low', 'Medium', 'High'])

@lru_cache(maxsize=100)
def get_cached_road_condition(lat, lng, timestamp):
    """Cache road condition data with timestamp to ensure freshness"""
    # Round coordinates to reduce cache variations
    lat_rounded = round(float(lat), 3)
    lng_rounded = round(float(lng), 3)
    return get_road_condition_from_api(lat_rounded, lng_rounded)

def estimate_road_condition(location_data, lat=None, lng=None):
    """Get road condition data from MapBox API or fall back to estimation"""
    try:
        if lat is None or lng is None:
            return estimate_road_condition_from_location(location_data)
            
        # Create timestamp rounded to 1 hour intervals (road conditions change less frequently)
        timestamp = int(time.time() / 3600) * 3600
        return get_cached_road_condition(lat, lng, timestamp)
    except Exception as e:
        logger.error(f"Error in road condition estimation, falling back to location-based: {e}")
        return estimate_road_condition_from_location(location_data)

def get_road_condition_from_api(lat, lng):
    """Get road condition data from MapBox API"""
    try:
        logger.info(f"Fetching road condition data for coordinates: {lat}, {lng}")
        
        # MapBox Directions API to get road information
        # Documentation: https://docs.mapbox.com/api/navigation/directions/
        response = requests.get(
            f"https://api.mapbox.com/directions/v5/mapbox/driving/{lng},{lat}",
            params={
                'access_token': MAPBOX_API_KEY,
                'annotations': 'maxspeed,duration,distance,congestion',
                'overview': 'full'
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Log the full response for debugging
            logger.debug(f"MapBox API response: {data}")
            
            # Extract road data from the first route
            if 'routes' in data and len(data['routes']) > 0:
                route = data['routes'][0]
                
                # Check for annotations that indicate road quality
                annotations = route.get('legs', [{}])[0].get('annotation', {})
                
                # Get maxspeed data if available
                maxspeed = annotations.get('maxspeed', [])
                
                # Get congestion data if available
                congestion = annotations.get('congestion', [])
                
                # Get surface type if available (not always provided)
                surface_type = route.get('weight_name', '')
                
                logger.info(f"Road data: MaxSpeed={maxspeed[:3] if maxspeed else 'N/A'}, "
                           f"Congestion={congestion[:3] if congestion else 'N/A'}, "
                           f"Surface={surface_type}")
                
                # Analyze road condition based on available data
                if 'severe' in str(congestion).lower() or 'heavy' in str(congestion).lower():
                    return 'Poor'
                elif 'moderate' in str(congestion).lower():
                    return 'Fair'
                elif maxspeed and max(maxspeed) > 80:  # High speed limit suggests good road
                    return 'Good'
                elif 'unpaved' in surface_type.lower():
                    return 'Poor'
                else:
                    # Default to 'Good' for highways, 'Fair' for others
                    return 'Good' if max(maxspeed, default=0) > 60 else 'Fair'
        
        # If API call fails, fall back to location-based estimation
        logger.warning(f"Road condition API call failed with status {response.status_code}, falling back to estimation")
        return estimate_road_condition_from_location(None)
        
    except Exception as e:
        logger.error(f"Error fetching road condition data: {e}")
        return estimate_road_condition_from_location(None)

def estimate_road_condition_from_location(location_data):
    """Estimate road condition based on location type"""
    logger.info("Using location-based road condition estimation")
    
    if not location_data or 'address' not in location_data:
        return simulate_road_condition()
    
    address = location_data['address']
    
    # Highway and major roads typically have better maintenance
    if any(key in address for key in ['highway', 'motorway', 'trunk', 'primary']):
        return random.choice(['Excellent', 'Good'])
    
    # Industrial areas may have wear from heavy vehicles
    if any(key in address for key in ['industrial', 'factory']):
        return random.choice(['Good', 'Fair'])
    
    # Urban and residential areas vary
    if any(key in address for key in ['city', 'town', 'urban']):
        return random.choice(['Good', 'Fair', 'Poor'])
    
    # Rural areas may have less maintenance
    if any(key in address for key in ['rural', 'village']):
        return random.choice(['Fair', 'Poor'])
    
    # Default to a random condition
    return simulate_road_condition()

def determine_surrounding_from_location(location_data):
    """Determine the surrounding area type from location data"""
    if not location_data or 'address' not in location_data:
        return simulate_surrounding()
    
    address = location_data['address']
    
    # Check for specific area types in priority order
    if any(key in address for key in ['school', 'university', 'college']):
        return 'School Zone'
    
    if any(key in address for key in ['hospital', 'clinic', 'healthcare']):
        return 'Hospital Zone'
    
    if any(key in address for key in ['market', 'shop', 'mall', 'store', 'supermarket']):
        return 'Market Area'
    
    if any(key in address for key in ['industrial', 'factory']):
        return 'Industrial Area'
    
    if any(key in address for key in ['highway', 'motorway']):
        return 'Highway'
    
    if any(key in address for key in ['residential', 'suburb', 'apartment']):
        return 'Residential'
    
    # Default to a random surrounding if no match
    return simulate_surrounding()

def simulate_weather(choice=None):
    options = ['Clear', 'Rainy', 'Foggy', 'Snowy', 'Windy']
    if choice and choice in options:
        return choice
    return random.choice(options)

def simulate_surrounding(choice=None):
    options = ['Highway', 'Residential', 'School Zone', 'Hospital Zone', 'Market Area', 'Industrial Area']
    if choice and choice in options:
        return choice
    return random.choice(options)

def simulate_road_condition(choice=None):
    options = ['Excellent', 'Good', 'Fair', 'Poor', 'Very Poor']
    if choice and choice in options:
        return choice
    return random.choice(options)

def simulate_traffic(choice=None):
    options = ['Low', 'Medium', 'High', 'Very High']
    if choice and choice in options:
        return choice
    hour = datetime.now().hour
    if 7 <= hour <= 9 or 17 <= hour <= 19:
        return 'High'
    return random.choice(options)

def get_time_of_day():
    hour = datetime.now().hour
    if 6 <= hour < 10:
        return 'Morning Rush'
    if 10 <= hour < 17:
        return 'Daytime'
    if 17 <= hour < 21:
        return 'Evening Rush'
    return 'Night'

def get_location_details(lat, lng):
    """Get location details from OpenStreetMap Nominatim API"""
    try:
        response = requests.get(
            f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lng}",
            headers={"User-Agent": "DynamicSpeedLimitApp/1.0"}
        )
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"Error fetching location details: {e}")
        return None

def analyze_location(location_data):
    """Analyze location data to determine speed adjustments"""
    if not location_data or 'address' not in location_data:
        return 0, []
    
    address = location_data['address']
    adjustments = []
    total_adjustment = 0
    
    # Check for various location types
    if any(key in address for key in ['school', 'university', 'college']):
        adjustments.append(('School/University area', LOCATION_ADJUSTMENTS['school']))
        total_adjustment += LOCATION_ADJUSTMENTS['school']
    
    if any(key in address for key in ['hospital', 'clinic', 'healthcare']):
        adjustments.append(('Hospital/Healthcare area', LOCATION_ADJUSTMENTS['hospital']))
        total_adjustment += LOCATION_ADJUSTMENTS['hospital']
    
    if any(key in address for key in ['residential', 'suburb']):
        adjustments.append(('Residential area', LOCATION_ADJUSTMENTS['residential']))
        total_adjustment += LOCATION_ADJUSTMENTS['residential']
    
    if any(key in address for key in ['highway', 'motorway']):
        adjustments.append(('Highway', LOCATION_ADJUSTMENTS['highway']))
        total_adjustment += LOCATION_ADJUSTMENTS['highway']
    
    if any(key in address for key in ['industrial', 'factory']):
        adjustments.append(('Industrial area', LOCATION_ADJUSTMENTS['industrial']))
        total_adjustment += LOCATION_ADJUSTMENTS['industrial']
    
    if any(key in address for key in ['market', 'shop', 'mall', 'store', 'supermarket']):
        adjustments.append(('Commercial/Market area', LOCATION_ADJUSTMENTS['market']))
        total_adjustment += LOCATION_ADJUSTMENTS['market']
    
    if any(key in address for key in ['park', 'recreation', 'playground']):
        adjustments.append(('Park/Recreation area', LOCATION_ADJUSTMENTS['park']))
        total_adjustment += LOCATION_ADJUSTMENTS['park']
    
    return total_adjustment, adjustments

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

# Calculate distance between two points using Haversine formula
def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate the great circle distance between two points on earth (specified in decimal degrees)"""
    from math import radians, cos, sin, asin, sqrt
    
    # Convert decimal degrees to radians
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    
    # Haversine formula
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    r = 6371  # Radius of earth in kilometers
    return c * r

@app.route('/predict', methods=['POST'])
def predict():
    data = request.json or {}
    location = data.get('location')
    location_data = None
    auto_detected = {}
    apis_used = {
        'weather': False,
        'traffic': False,
        'road': False
    }
    
    # Check if location is in Bangalore
    is_bangalore = False
    if location and isinstance(location, dict) and 'lat' in location and 'lng' in location:
        is_bangalore = (12.82 <= float(location['lat']) <= 13.10) and (77.45 <= float(location['lng']) <= 77.76)
    
    # Check if this is an API status check request
    check_api = data.get('check_api')
    if check_api:
        if check_api == 'weather' and location and 'lat' in location and 'lng' in location:
            # Check if weather API is working
            try:
                weather_data = get_weather_from_api_actual(location['lat'], location['lng'])
                return jsonify({
                    'api_used': True,
                    'status': 'Live',
                    'data': weather_data
                })
            except Exception as e:
                logger.error(f"Weather API check failed: {e}")
                return jsonify({
                    'api_used': False,
                    'status': 'Simulated',
                    'error': str(e)
                })
        elif check_api == 'traffic' and location and 'lat' in location and 'lng' in location:
            # Check if traffic API is working
            try:
                traffic_data = get_traffic_from_api(location['lat'], location['lng'])
                return jsonify({
                    'api_used': True,
                    'status': 'Live',
                    'data': traffic_data
                })
            except Exception as e:
                logger.error(f"Traffic API check failed: {e}")
                return jsonify({
                    'api_used': False,
                    'status': 'Simulated',
                    'error': str(e)
                })
        elif check_api == 'road' and location and 'lat' in location and 'lng' in location:
            # Check if road API is working
            try:
                road_data = get_road_condition_from_api(location['lat'], location['lng'])
                return jsonify({
                    'api_used': True,
                    'status': 'Live',
                    'data': road_data
                })
            except Exception as e:
                logger.error(f"Road API check failed: {e}")
                return jsonify({
                    'api_used': False,
                    'status': 'Simulated',
                    'error': str(e)
                })
    
    # Process location data if available
    location_adjustment = 0
    location_factors = []
    
    if location and isinstance(location, dict) and 'lat' in location and 'lng' in location:
        location_data = get_location_details(location['lat'], location['lng'])
        location_adjustment, location_factors = analyze_location(location_data)
        
        # Auto-detect conditions based on location
        try:
            auto_detected['weather'] = get_weather_from_api(location['lat'], location['lng'])
            apis_used['weather'] = True
        except Exception as e:
            logger.error(f"Weather API failed: {e}")
            auto_detected['weather'] = simulate_weather()
            apis_used['weather'] = False
            
        try:
            auto_detected['traffic'] = estimate_traffic_from_location(location_data, location['lat'], location['lng'])
            apis_used['traffic'] = True
        except Exception as e:
            logger.error(f"Traffic API failed: {e}")
            auto_detected['traffic'] = simulate_traffic()
            apis_used['traffic'] = False
            
        try:
            auto_detected['road_condition'] = estimate_road_condition(location_data, location['lat'], location['lng'])
            apis_used['road'] = True
        except Exception as e:
            logger.error(f"Road API failed: {e}")
            auto_detected['road_condition'] = simulate_road_condition()
            apis_used['road'] = False
            
        auto_detected['surrounding'] = determine_surrounding_from_location(location_data)
    
    # Use auto-detected values or fall back to user input or simulation
    road = data.get('road_condition') or auto_detected.get('road_condition') or simulate_road_condition()
    weather = data.get('weather') or auto_detected.get('weather') or simulate_weather()
    surrounding = data.get('surrounding') or auto_detected.get('surrounding') or simulate_surrounding()
    traffic = data.get('traffic') or auto_detected.get('traffic') or simulate_traffic()
    time_of_day = get_time_of_day()

    row = pd.DataFrame([{
        'Road_Condition': road,
        'Weather': weather,
        'Time_of_Day': time_of_day,
        'Surrounding_Area': surrounding,
        'Traffic_Density': traffic,
        'Special_Event': 'None'
    }])

    try:
        # Get base prediction from model
        base_pred = model.predict(row)[0]
        
        # Apply location-based adjustments
        # Check if we should use Bangalore-specific adjustments
        if is_bangalore:
            # Apply Bangalore-specific adjustments
            bangalore_adjustment = 0
            for factor, _ in location_factors:
                for key, adjustment in BANGALORE_ADJUSTMENTS.items():
                    if key in factor.lower():
                        bangalore_adjustment += adjustment
                        break
            final_pred = max(20, min(120, base_pred + bangalore_adjustment))
        else:
            final_pred = max(20, min(120, base_pred + location_adjustment))
        
        # Generate reason text
        reason = []
        if surrounding in ['School Zone', 'Hospital Zone']:
            reason.append(surrounding)
        if weather in ['Rainy', 'Foggy', 'Snowy', 'Windy']:
            reason.append(weather + ' conditions')
        if road in ['Poor', 'Very Poor']:
            reason.append('Bad road condition')
        if traffic in ['High', 'Very High']:
            reason.append('Heavy traffic')
            
        # Add location-specific reasons
        for factor, adj in location_factors:
            if adj != 0:
                direction = "lower" if adj < 0 else "higher"
                reason.append(f"{factor} ({direction} speed)")
                
        reason_text = ', '.join(reason) if reason else 'Normal conditions'
        
        return jsonify({
            'recommended_speed': float(round(final_pred, 2)),
            'base_speed': float(round(base_pred, 2)),
            'location_adjustment': location_adjustment,
            'inputs': row.to_dict(orient='records')[0],
            'reason': reason_text,
            'location_factors': location_factors,
            'auto_detected': auto_detected,
            'apis_used': apis_used
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
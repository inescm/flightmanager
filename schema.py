from db import get_connection

conn = get_connection()

def create_tables():

    # Reseting the schema on startup to provide a clean demo dataset each run.
    conn.execute('DROP TABLE IF EXISTS flights;')
    conn.execute('DROP TABLE IF EXISTS aircraft;')
    conn.execute('DROP TABLE IF EXISTS destinations;')
    conn.execute('DROP TABLE IF EXISTS pilots;')

    conn.execute('''
    CREATE TABLE IF NOT EXISTS destinations ( airport_id INTEGER PRIMARY KEY,
        airport_name TEXT,
        city TEXT,
        country TEXT,
        post_code TEXT,
        iata_code TEXT
    );''')

    conn.execute('''
    CREATE TABLE IF NOT EXISTS pilots ( pilot_id INTEGER PRIMARY KEY,
        first_name TEXT,
        last_name TEXT,
        license_id TEXT,
        dob TEXT
    );''')

    conn.execute('''
    CREATE TABLE aircraft (
    aircraft_id INTEGER PRIMARY KEY,
    tail_number TEXT,
    model TEXT,
    seat_capacity INTEGER
);''')

    conn.execute('''
    CREATE TABLE flights (
    flight_id INTEGER PRIMARY KEY,
    flight_number TEXT UNIQUE,
    origin_airport_id INTEGER,
    destination_airport_id INTEGER,
    departure_datetime TEXT,
    arrival_datetime TEXT,
    pilot_id INTEGER,
    aircraft_id INTEGER,
    airline TEXT,
    status TEXT,
    CHECK (
        origin_airport_id IS NULL
        OR destination_airport_id IS NULL
        OR origin_airport_id != destination_airport_id
    ),
    FOREIGN KEY(origin_airport_id) REFERENCES destinations(airport_id),
    FOREIGN KEY(destination_airport_id) REFERENCES destinations(airport_id),
    FOREIGN KEY(pilot_id) REFERENCES pilots(pilot_id),
    FOREIGN KEY(aircraft_id) REFERENCES aircraft(aircraft_id)
);
''')
    
    conn.commit()

from db import get_connection
from datetime import datetime

try:
    from tabulate import tabulate
except ImportError:
    raise ImportError("tabulate is required for table output. Install it with: pip install tabulate")


def _format_table(rows, headers):
    if not rows:
        return ""
    return tabulate(
        rows,
        headers=headers,
        tablefmt="psql",
        stralign="left",
        numalign="left",
        missingval="",
    )


def _print_record_table(record, headers, label="Added record:"):
    print(label)
    print(_format_table([record], headers))

def _get_flight_display_record(cursor, flight_id):
    cursor.execute(
        """
        SELECT
            f.flight_id,
            f.flight_number,
            o.iata_code AS origin_iata_code,
            d.iata_code AS destination_iata_code,
            f.departure_datetime,
            f.arrival_datetime,
            COALESCE(p.license_id, 'Unassigned') AS pilot_license_id,
            COALESCE(a.tail_number, 'Unassigned') AS aircraft_tail_number,
            f.airline,
            f.status
        FROM flights f
        JOIN destinations o ON f.origin_airport_id = o.airport_id
        JOIN destinations d ON f.destination_airport_id = d.airport_id
        LEFT JOIN pilots p ON f.pilot_id = p.pilot_id
        LEFT JOIN aircraft a ON f.aircraft_id = a.aircraft_id
        WHERE f.flight_id = ?
        """,
        (flight_id,),
    )
    return cursor.fetchone()


# Helper function to ensure departure times are before arrival times when adding or updating flights.
def _is_departure_before_arrival(departure_datetime, arrival_datetime):
    try:
        departure = datetime.strptime(str(departure_datetime).strip(), "%Y-%m-%d %H:%M")
        arrival = datetime.strptime(str(arrival_datetime).strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        return False
    return departure < arrival


# Splits the user input on commas and trims whitespace, returning a list of values to be used in the SQL query (is IN..)
def _split_filter_values(value):
    if value is None:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]

# Ensures filters are case-insensitive and supports both single values and comma-separated lists for IN clauses.
def _build_filter_clause(column, raw_value):
    values = _split_filter_values(raw_value)
    if not values:
        return None, []
    upper_column = f"UPPER({column})"
    upper_values = [value.upper() for value in values]
    if len(values) == 1:
        return f"{upper_column} = ?", [upper_values[0]]
    placeholders = ", ".join("?" for _ in upper_values)
    return f"{upper_column} IN ({placeholders})", upper_values


def add_flights(origin_airport_id, destination_airport_id, departure_datetime, arrival_datetime, pilot_license_id, airline):
    conn = get_connection()
    cursor = conn.cursor()

    if not _is_departure_before_arrival(departure_datetime, arrival_datetime):
        print("Invalid schedule: departure datetime must be before arrival datetime.")
        return

    def lookup_airport_id_by_code_or_id(value, label):
        if value is None:
            return None
        code = value.strip().upper()
        cursor.execute("SELECT airport_id FROM destinations WHERE UPPER(iata_code) = ?", (code,))
        row = cursor.fetchone()
        if row:
            return row[0]
        if code.isdigit():
            cursor.execute("SELECT airport_id FROM destinations WHERE airport_id = ?", (int(code),))
            row = cursor.fetchone()
            if row:
                return row[0]
        print(f"{label} not found for '{value}'.")
        return None

    origin_id = lookup_airport_id_by_code_or_id(origin_airport_id, "Origin airport")
    if origin_id is None:
        return
    destination_id = lookup_airport_id_by_code_or_id(destination_airport_id, "Destination airport")
    if destination_id is None:
        return
    if origin_id == destination_id:
        print("Invalid route: origin and destination airports must be different.")
        return

    pilot_id = None
    if pilot_license_id:
        license_code = pilot_license_id.strip().upper()
        cursor.execute("SELECT pilot_id FROM pilots WHERE UPPER(license_id) = ?", (license_code,))
        pilot_row = cursor.fetchone()
        if not pilot_row:
            print(f"No pilot found with license ID '{pilot_license_id}'.")
            return
        pilot_id = pilot_row[0]

    cursor.execute('''
    INSERT INTO flights (origin_airport_id, destination_airport_id, departure_datetime, arrival_datetime, pilot_id, airline) VALUES
    (?, ?, ?, ?, ?, ?)''', (origin_id, destination_id, departure_datetime, arrival_datetime, pilot_id, airline))
    conn.commit()
    print("Flight information added successfully.")
    cursor.execute("SELECT * FROM flights WHERE flight_id = ?", (cursor.lastrowid,))
    added_row = cursor.fetchone()
    _print_record_table(
        added_row,
        (
            "flight_id",
            "flight_number",
            "origin_airport_id",
            "destination_airport_id",
            "departure_datetime",
            "arrival_datetime",
            "pilot_id",
            "aircraft_id",
            "airline",
            "status",
        ),
    )

def view_flights(flight_column=None, value=None, second_column=None, second_value=None, joiner="AND"):
    conn=get_connection()
    cursor = conn.cursor()

    base_query = """
    SELECT
        f.flight_number,
        f.departure_datetime,
        o.iata_code AS origin_iata,
        d.iata_code AS dest_iata,
        COALESCE(p.first_name || ' ' || p.last_name, 'Unassigned') AS pilot_name,
        COALESCE(a.tail_number || ' (' || a.model || ')', 'Unassigned') AS aircraft,
        f.status
    FROM flights f
    JOIN destinations o ON f.origin_airport_id = o.airport_id
    JOIN destinations d ON f.destination_airport_id = d.airport_id
    LEFT JOIN pilots p ON f.pilot_id = p.pilot_id
    LEFT JOIN aircraft a ON f.aircraft_id = a.aircraft_id
"""
    # If no filter column or value is provided, return all flights and handles the AND/OR logic
    if flight_column is None or value is None:
        cursor.execute(base_query)
        return cursor.fetchall()

    joiner = joiner if joiner in ("AND", "OR") else "AND"
    first_clause, first_params = _build_filter_clause(flight_column, value)
    if not first_clause:
        return []
    where_clauses = [first_clause]
    params = list(first_params)
    if second_column and second_value is not None:
        second_clause, second_params = _build_filter_clause(second_column, second_value)
        if second_clause:
            where_clauses.append(second_clause)
            params.extend(second_params)
    query = base_query + "WHERE " + f" {joiner} ".join(where_clauses)
    cursor.execute(query, params)
    return cursor.fetchall()

def update_flight(flight_number, flight_column, new_value):
    while True:
        conn = get_connection()
        cursor = conn.cursor()
        flight_column = str(flight_column).strip().lower()
        flight_number_normalized = str(flight_number).strip().upper()
        cursor.execute(
            "SELECT flight_id FROM flights WHERE UPPER(flight_number) = ?",
            (flight_number_normalized,),
        )
        row = cursor.fetchone()
        if not row:
            print(f"No flight found with flight number {flight_number}.")
            return
        flight_id = row[0]
        if not flight_column or not flight_column.strip():
            print("Invalid column name.")
            return
        allowed_columns = {
            "flight_number",
            "origin_airport_id",
            "origin_iata_code",
            "destination_airport_id",
            "destination_iata_code",
            "departure_datetime",
            "arrival_datetime",
            "pilot_id",
            "aircraft_id",
            "airline",
            "status",
        }
        if flight_column not in allowed_columns:
            print(f"Invalid column name: {flight_column}.")
            return
        target_column = flight_column
        normalized_new_value = new_value
        if target_column == "flight_number":
            normalized_new_value = str(new_value).strip().upper()
        if flight_column in {"origin_airport_id", "origin_iata_code"}:
            # Origin_iata_code is a user-facing alias for origin_airport_id.
            target_column = "origin_airport_id"
            value_text = str(new_value).strip()
            cursor.execute(
                "SELECT airport_id FROM destinations WHERE UPPER(iata_code) = ?",
                (value_text.upper(),),
            )
            airport_row = cursor.fetchone()
            if not airport_row and value_text.isdigit():
                cursor.execute(
                    "SELECT airport_id FROM destinations WHERE airport_id = ?",
                    (int(value_text),),
                )
                airport_row = cursor.fetchone()
            if not airport_row:
                print(f"No destination found for origin code '{new_value}'.")
                return
            normalized_new_value = airport_row[0]
        elif flight_column in {"destination_airport_id", "destination_iata_code"}:
            # destination_iata_code is a user-facing alias for destination_airport_id.
            target_column = "destination_airport_id"
            value_text = str(new_value).strip()
            cursor.execute(
                "SELECT airport_id FROM destinations WHERE UPPER(iata_code) = ?",
                (value_text.upper(),),
            )
            airport_row = cursor.fetchone()
            if not airport_row and value_text.isdigit():
                cursor.execute(
                    "SELECT airport_id FROM destinations WHERE airport_id = ?",
                    (int(value_text),),
                )
                airport_row = cursor.fetchone()
            if not airport_row:
                print(f"No destination found for destination code '{new_value}'.")
                return
            normalized_new_value = airport_row[0]
        confirmation = input(f"Confirming you would like to update {flight_column} for {flight_number} to {new_value}. Type 'Y' to confirm or 'Q' to abort.")
        if confirmation.upper() == 'Y':
            if target_column in {"departure_datetime", "arrival_datetime"}:
                # Re-validate flight schedule if updating either departure or arrival time to ensure departure is before arrival.
                cursor.execute(
                    "SELECT departure_datetime, arrival_datetime FROM flights WHERE flight_id = ?",
                    (flight_id,),
                )
                current_times = cursor.fetchone()
                if not current_times:
                    print("Unable to validate schedule: flight not found.")
                    return
                current_departure, current_arrival = current_times
                candidate_departure = normalized_new_value if target_column == "departure_datetime" else current_departure
                candidate_arrival = normalized_new_value if target_column == "arrival_datetime" else current_arrival
                if not _is_departure_before_arrival(candidate_departure, candidate_arrival):
                    print("Invalid schedule: departure datetime must be before arrival datetime.")
                    return
            if target_column in {"origin_airport_id", "destination_airport_id"}:
                cursor.execute(
                    "SELECT origin_airport_id, destination_airport_id FROM flights WHERE flight_id = ?",
                    (flight_id,),
                )
                current_route = cursor.fetchone()
                if not current_route:
                    print("Unable to validate route: flight not found.")
                    return
                current_origin, current_destination = current_route
                candidate_origin = normalized_new_value if target_column == "origin_airport_id" else current_origin
                candidate_destination = normalized_new_value if target_column == "destination_airport_id" else current_destination
                if candidate_origin == candidate_destination:
                    print("Invalid route: origin and destination airports must be different.")
                    return
            q = f"UPDATE flights SET {target_column} = ? WHERE flight_id = ?"
            cursor.execute(q, (normalized_new_value, flight_id))
            conn.commit()
            updated_row = _get_flight_display_record(cursor, flight_id)
            print("Flight information updated successfully.")
            _print_record_table(
                updated_row,
                (
                    "flight_id",
                    "flight_number",
                    "origin_iata_code",
                    "destination_iata_code",
                    "departure_datetime",
                    "arrival_datetime",
                    "pilot_license_id",
                    "aircraft_tail_number",
                    "airline",
                    "status",
                ),
                label="Updated record:",
            )
            
            break
        elif confirmation.upper() == 'Q':
            print("Update aborted.")
            break
        else:
            print("Invalid input. Please enter 'Y' to confirm or 'Q' to abort.")
         

def assign_pilot_to_flight(flight_number, license_id):
    while True:
        conn = get_connection()
        cursor = conn.cursor()
        flight_number_normalized = str(flight_number).strip().upper()
        license_id_normalized = str(license_id).strip().upper()
        cursor.execute(
            """
            SELECT
                f.flight_id,
                f.flight_number,
                o.iata_code AS origin_iata,
                d.iata_code AS destination_iata
            FROM flights f
            JOIN destinations o ON f.origin_airport_id = o.airport_id
            JOIN destinations d ON f.destination_airport_id = d.airport_id
            WHERE UPPER(f.flight_number) = ?
            """,
            (flight_number_normalized,),
        )
        flight_row = cursor.fetchone()
        if not flight_row:
            print(f"No flight found with flight number {flight_number}.")
            return
        cursor.execute("""
            SELECT pilot_id, first_name, last_name
            FROM pilots
            WHERE UPPER(license_id) = ?
        """, (license_id_normalized,))
        pilot_row = cursor.fetchone()
        if not pilot_row:
            print(f"No pilot found with license ID {license_id}.")
            return

        flight_id, flight_number_display, origin_iata, destination_iata = flight_row
        pilot_id, first_name, last_name = pilot_row
        confirmation = input(
            f"Confirming you would like to assign {first_name} {last_name} to flight {flight_number_display} "
            f"from {origin_iata} to {destination_iata}. "
            "Type 'Y' to confirm or 'Q' to abort."
        )
        if confirmation.upper() == 'Y':
            cursor.execute("""
                UPDATE flights
                SET pilot_id = ?
                WHERE UPPER(flight_number) = ?
            """, (pilot_id, flight_number_normalized))

            conn.commit()

            cursor.execute("""
                SELECT flight_id, pilot_id
                FROM flights
                WHERE UPPER(flight_number) = ?
            """, (flight_number_normalized,))
            updated_row = cursor.fetchone()

            print("Pilot successfully assigned.")
            break
        elif confirmation.upper() == 'Q':
           print("Update aborted.")
           break
        else:
            print("Invalid input. Please enter 'Y' to confirm or 'Q' to abort.")

def assign_aircraft_to_flight(flight_number, tail_number):
    while True:
        conn = get_connection()
        cursor = conn.cursor()
        flight_number_normalized = str(flight_number).strip().upper()
        tail_number_normalized = str(tail_number).strip().upper()
        cursor.execute("""
            SELECT f.flight_id, d.iata_code
            FROM flights f
            JOIN destinations d ON f.destination_airport_id = d.airport_id
            WHERE UPPER(f.flight_number) = ?
        """, (flight_number_normalized,))
        flight_row = cursor.fetchone()
        if not flight_row:
            print(f"No flight found with flight number {flight_number}. Please try again.")
            return
        flight_id, dest_iata = flight_row
        cursor.execute("""
            SELECT aircraft_id, tail_number, model
            FROM aircraft
            WHERE UPPER(tail_number) = ?
        """, (tail_number_normalized,))
        aircraft_row = cursor.fetchone()
        if not aircraft_row:
            print(f"No aircraft found with tail number {tail_number}.")
            return

        aircraft_id, tail_number, model = aircraft_row
        confirmation = input(
            f"Confirming you would like to assign {tail_number} ({model}) to flight {flight_number} (Destination: {dest_iata}). "
            "Type 'Y' to confirm or 'Q' to abort."
        )
        if confirmation.upper() == 'Y':
            cursor.execute("""
                UPDATE flights
                SET aircraft_id = ?
                WHERE UPPER(flight_number) = ?
            """, (aircraft_id, flight_number_normalized))

            conn.commit()

            cursor.execute("SELECT * FROM flights WHERE UPPER(flight_number) = ?", (flight_number_normalized,))
            updated_row = cursor.fetchone()

            print("Aircraft successfully assigned.")
            print("Updated flight record:", updated_row)
            break
        elif confirmation.upper() == 'Q':
           print("Update aborted.")
           break
        else:
            print("Invalid input. Please enter 'Y' to confirm or 'Q' to abort.")

def add_pilot(first_name, last_name, license_id, dob):
    conn = get_connection()
    cursor = conn.cursor()
    normalized_license_id = str(license_id).strip().upper()
    cursor.execute('''
    INSERT INTO pilots (first_name, last_name, license_id, dob) VALUES
    (?, ?, ?, ?)''', (first_name, last_name, normalized_license_id, dob))
    conn.commit()
    print("Pilot information added successfully.")
    cursor.execute("SELECT * FROM pilots WHERE pilot_id = ?", (cursor.lastrowid,))
    added_row = cursor.fetchone()
    _print_record_table(
        added_row,
        ("pilot_id", "first_name", "last_name", "license_id", "dob"),
    )
    

def update_pilot(license_id, pilot_column, new_value):
    while True:
        conn = get_connection()
        cursor = conn.cursor()
        license_id_normalized = str(license_id).strip().upper()
        pilot_column = str(pilot_column).strip().lower()
        cursor.execute("SELECT pilot_id FROM pilots WHERE UPPER(license_id) = ?", (license_id_normalized,))
        row = cursor.fetchone()
        if not row:
            print(f"No pilot found with license ID {license_id}.")
            return
        pilot_id = row[0]
        if not pilot_column or not pilot_column.strip():
            print("Invalid column name.")
            return
        allowed_columns = {
            "first_name",
            "last_name",
            "license_id",
            "dob",
        }
        if pilot_column not in allowed_columns:
            print(f"Invalid column name: {pilot_column}.")
            return
        normalized_new_value = new_value
        if pilot_column == "license_id":
            normalized_new_value = str(new_value).strip().upper()
        confirmation = input(f"Confirming you would like to update {pilot_column} for {license_id} to {new_value}. Type 'Y' to confirm or 'Q' to abort.")
        if confirmation.upper() == 'Y':
            q = f"UPDATE pilots SET {pilot_column} = ? WHERE pilot_id = ?"
            cursor.execute(q, (normalized_new_value, pilot_id))
            conn.commit()
            cursor.execute("SELECT * FROM pilots WHERE pilot_id = ?", (pilot_id,))
            updated_row = cursor.fetchone()
            print("Pilot information updated successfully.")
            print("Updated record:", updated_row)
            break
        elif confirmation.upper() == 'Q':
            print("Update aborted.")
            break
        else:
            print("Invalid input. Please enter 'Y' to confirm or 'Q' to abort.")

def view_pilot_schedule(license_id):
    conn=get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT pilot_id FROM pilots WHERE UPPER(license_id) = ?", (str(license_id).strip().upper(),))
    row = cursor.fetchone()
    if not row:
        print(f"No pilot found with license ID {license_id}.")
        return []
    pilot_id = row[0]

    q = """
        SELECT
            f.flight_id,
            f.departure_datetime,
            o.iata_code AS origin_iata,
            o.city AS origin_city,
            d.iata_code AS dest_iata,
            d.city AS dest_city,
            p.first_name,
            p.last_name
        FROM flights f
        JOIN destinations o ON f.origin_airport_id = o.airport_id
        JOIN destinations d ON f.destination_airport_id = d.airport_id
        JOIN pilots p ON f.pilot_id = p.pilot_id
        WHERE f.pilot_id = ?
        ORDER BY f.departure_datetime
    """    
    
    cursor.execute(q, (pilot_id,))
    results = cursor.fetchall()
    return results


def add_destination(airport_name, city, country, post_code, iata_code):
    conn = get_connection()
    cursor = conn.cursor()
    normalized_iata_code = str(iata_code).strip().upper()
    cursor.execute('''
    INSERT INTO destinations (airport_name, city, country, post_code, iata_code) VALUES
    (?, ?, ?, ?, ?)''', (airport_name, city, country, post_code, normalized_iata_code))
    conn.commit()
    cursor.execute("SELECT * FROM destinations WHERE airport_id = ?", (cursor.lastrowid,))
    added_row = cursor.fetchone()
    _print_record_table(
        added_row,
        ("airport_id", "airport_name", "city", "country", "post_code", "iata_code"),
    )

def update_destination(airport_id, destination_column, new_value):
    destination_column = str(destination_column).strip().lower()
    allowed_columns = {"airport_name", "city", "country", "post_code", "iata_code"}
    if destination_column not in allowed_columns:
        print(f"Invalid column name: {destination_column}.")
        return
    while True:
        normalized_new_value = new_value
        if destination_column == "iata_code":
            normalized_new_value = str(new_value).strip().upper()
        confirmation = input(f"Confirming you would like to update {destination_column} for {airport_id} to {new_value}. Type 'Y' to confirm or 'Q' to abort.")
        if confirmation.upper() == 'Y':
            conn = get_connection()
            cursor=conn.cursor()
            cursor.execute(
                "SELECT airport_id FROM destinations WHERE UPPER(iata_code) = ?",
                (str(airport_id).strip().upper(),),
            )
            row = cursor.fetchone()
            if not row:
                print(f"No destination found with IATA code {airport_id}.")
                return
            resolved_airport_id = row[0]
            q = f"UPDATE destinations SET {destination_column} = ? WHERE airport_id = ?"
            cursor.execute(q, (normalized_new_value, resolved_airport_id))
            conn.commit()
            cursor.execute("SELECT * FROM destinations WHERE airport_id = ?", (resolved_airport_id,))
            updated_row = cursor.fetchone()
            _print_record_table(
                updated_row,
                ("airport_id", "airport_name", "city", "country", "post_code", "iata_code"),
                label="Updated record:",
            )
            break
        elif confirmation.upper() == 'Q':
            print("Update aborted.")
            break
        else:
            print("Invalid input. Please enter 'Y' to confirm or 'Q' to abort.")

def view_destinations(destination_column=None, value=None, second_column=None, second_value=None, joiner="AND"):
    conn=get_connection()
    cursor = conn.cursor()

    if destination_column is None or value is None:
        cursor.execute("SELECT * FROM destinations")
        return cursor.fetchall()

    joiner = joiner if joiner in ("AND", "OR") else "AND"
    # Filters support both single match (=) or comma-list (IN (...)).
    first_clause, first_params = _build_filter_clause(destination_column, value)
    if not first_clause:
        return []
    where_clauses = [first_clause]
    params = list(first_params)
    if second_column and second_value is not None:
        second_clause, second_params = _build_filter_clause(second_column, second_value)
        if second_clause:
            where_clauses.append(second_clause)
            params.extend(second_params)
    query = "SELECT * FROM destinations WHERE " + f" {joiner} ".join(where_clauses)
    cursor.execute(query, params)
    return cursor.fetchall()

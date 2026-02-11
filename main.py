import sys
from db import get_connection
from schema import create_tables
from data import initial_data
from usercommands import add_flights, assign_pilot_to_flight, assign_aircraft_to_flight, update_destination, view_destinations, view_flights, update_flight, view_pilot_schedule, add_pilot, update_pilot, add_destination

try:
	from tabulate import tabulate
except ImportError:
	raise ImportError("tabulate is required for table output (pip install tabulate)")

conn = get_connection()
create_tables()
initial_data()

# Read a user value and return None when they choose the "Q", which is used as a back-to-menu option
def input_or_menu(prompt):
	value = input(prompt)
	if value.strip().upper() == "Q":
		return None
	return value

# Collect a sequence of prompts, aborting early if the user enters "Q".
def collect_inputs(prompts):
	values = []
	for prompt in prompts:
		value = input_or_menu(prompt)
		if value is None:
			return None
		values.append(value)
	return values

# Shared existence check used by validators throughout the menu flows.
def _row_exists(query, param):
	conn = get_connection()
	cursor = conn.cursor()
	cursor.execute(query, (param,))
	return cursor.fetchone() is not None

# Reusable prompt loop enforcing custom validation rules. eg. checks if blanks are accepted, prints error messages, etc.
def prompt_validated(prompt, error_message, validator, allow_blank=True):
	while True:
		value = input_or_menu(prompt)
		if value is None:
			return None
		if value.strip() == "":
			if allow_blank:
				return value
			print(error_message)
			continue
		if validator(value):
			return value
		print(error_message)

# Validate and normalize datetime input to "YYYY-MM-DD HH:MM".
def prompt_datetime(prompt):
	while True:
		value = input_or_menu(prompt)
		if value is None:
			return None
		try:
			from datetime import datetime
			datetime.strptime(value.strip(), "%Y-%m-%d %H:%M")
			return value.strip()
		except ValueError:
			print("Invalid datetime format. Please use YYYY-MM-DD HH:MM or 'Q' to return to the main menu.")

# Lookup helper for pilot update/view flows by license ID.
def _get_pilot_record(license_id):
	conn = get_connection()
	cursor = conn.cursor()
	cursor.execute("SELECT * FROM pilots WHERE UPPER(license_id) = ?", (license_id.strip().upper(),))
	return cursor.fetchone()

# Render a single pilot row using the shared table formatter.
def _format_pilot_record(record):
	return format_table(
		[record],
		("pilot_id", "first_name", "last_name", "license_id", "dob"),
	)

# Lookup helper for flight update flow by flight number.
def _get_flight_record(flight_number):
	conn = get_connection()
	cursor = conn.cursor()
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
		WHERE UPPER(f.flight_number) = ?
		""",
		(flight_number.strip().upper(),),
	)
	return cursor.fetchone()

# Render a single flight row using the shared table formatter.
def _format_flight_record(record):
	return format_table(
		[record],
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
	)

# Standard table output wrapper used for all tabular prints in this file.
def format_table(rows, headers):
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

# Print helper to avoid blank tables when no rows are returned.
def print_table(rows, headers):
	if not rows:
		return
	print(format_table(rows, headers))

# Keeping the user flow, asking if they want to repeat the same action or return to the main menu.
def post_action_prompt(action_label):
	while True:
		choice = input(f"Perform another {action_label}? (Y to repeat, M for main menu, Q to exit)\n")
		choice = choice.strip().upper()
		if choice in ("Y", "M", "Q"):
			return choice
		print("Invalid selection. Please enter Y, M, or Q.")


# Menu option mapping SQL columns to numbers the user can type instead and avoid input typos.
flight_filter_map = {
    "1": "o.iata_code",
    "2": "d.iata_code",
    "3": "f.departure_datetime",
    "4": "p.license_id",
    "5": "f.airline"
}

flight_filter_label_map = {
    "1": "Origin Airport IATA Code",
    "2": "Destination Airport IATA Code",
    "3": "Departure Date/Time",
    "4": "Pilot License ID",
    "5": "Airline"
}

destination_filter_map = {
	"1": "airport_name",
	"2": "city",
	"3": "country",
	"4": "post_code",
	"5": "iata_code"
}

flight_headers = (
	"flight_number",
	"departure_datetime",
	"origin_iata",
	"dest_iata",
	"pilot_name",
	"aircraft",
	"status",
)

pilot_schedule_headers = (
	"flight_id",
	"departure_datetime",
	"origin_iata",
	"origin_city",
	"dest_iata",
	"dest_city",
	"first_name",
	"last_name",
)

destination_headers = (
	"airport_id",
	"airport_name",
	"city",
	"country",
	"post_code",
	"iata_code",
)

print("Welcome to Uni of Bath Airlines DB Manager. What would you like to do today? Please select the number from the menu below.")
while True:
	exit_program = False
	action = input(
		"1 View flights\n"
		"2 Add flights\n"
		"3 Update flights\n"
		"4 View Pilot Schedule\n"
		"5 Assign Pilot to Flight\n"
		"6 Add New Pilot\n"
		"7 Update Pilot Details\n"
		"8 View Destinations\n"
		"9 Update Destinations\n"
		"10 Add New Destination\n"
		"11 Assignment of Aircraft to Flight\n"
		"Q Exit\n"
	).strip()

	if action.upper() == 'Q':
		print("Thank you for using Uni of Bath Airlines DB Manager. Your session has ended.")
		break

	if action == '1':
		while True:
			flight_filters = input_or_menu(
				"Filter flights by:\n"
				"1. Origin Aiport IATA Code\n"
				"2. Destination Aiport IATA Code\n"
				"3. Departure Date\n"
				"4. Pilot ID\n"
				"5. Airline\n"
				"Type 'All' to view all flights.\n"
				"Type 'Q' to return to the main menu.\n"
			)
			if flight_filters is None:
				break
			flight_filters = flight_filters.strip()
			if flight_filters.lower() == 'all':
				all_flights = view_flights()
				print_table(all_flights, flight_headers)
				print("")
				choice = post_action_prompt("View Flights")
				if choice == "Y":
					continue
				if choice == "Q":
					exit_program = True
				break
			if flight_filters in flight_filter_map:
				column = flight_filter_map[flight_filters]
				label = flight_filter_label_map.get(flight_filters, column)
				flight_value = input_or_menu(
					f"Please select the value for {label} (you can enter multiple values separated by commas) or 'Q' to return to the main menu.\n"
				)
				if flight_value is None:
					break
				if flight_value.strip() == "":
					print("Invalid input.")
					continue
				use_second_filter = input_or_menu(
					"Would you like to add a second filter? (Y/N) Or 'Q' to return to the main menu\n"
				)
				if use_second_filter is None:
					break
				use_second_filter = use_second_filter.strip().upper()
				second_column = None
				second_value = None
				joiner = "AND"
				# Giving the user the option of a second filter, which can have an AND or OR relationship with the first filter.
				if use_second_filter == "Y":
					join_choice = input_or_menu(
						"Combine filters with AND (A) or OR (O)? Type 'Q' to return to the main menu.\n"
					)
					if join_choice is None:
						break
					join_choice = join_choice.strip().upper()
					if join_choice not in ("A", "O"):
						print("Invalid selection. Please enter A or O.")
						continue
					joiner = "AND" if join_choice == "A" else "OR"
					second_filter = input_or_menu(
						"Second filter:\n"
						"1. Origin Aiport IATA Code\n"
						"2. Destination Aiport IATA Code\n"
						"3. Departure Date\n"
						"4. Pilot ID\n"
						"5. Airline\n"
						"'Q' to return to the main menu.\n"
					)
					if second_filter is None:
						break
					second_filter = second_filter.strip()
					if second_filter not in flight_filter_map:
						print("Invalid selection.")
						continue
					second_column = flight_filter_map[second_filter]
					second_label = flight_filter_label_map.get(second_filter, second_column)
					second_value = input_or_menu(
						f"Please select the value for {second_label} (you can enter multiple values separated by commas) or 'Q' to return to the main menu.\n"
					)
					if second_value is None:
						break
					if second_value.strip() == "":
						print("Invalid input.")
						continue
				elif use_second_filter != "N":
					print("Invalid selection. Please enter Y or N.")
					continue
				filtered_flights = view_flights(
					column,
					flight_value,
					second_column,
					second_value,
					joiner,
				)
				if not filtered_flights:
					print("No flights found matching that query.")
				else:
					print_table(filtered_flights, flight_headers)
				print("")
				choice = post_action_prompt("View Flights")
				if choice == "Y":
					continue
				if choice == "Q":
					exit_program = True
				break
			print("Invalid selection.")
		
	elif action == '2':
		while True:
			origin_airport_id = prompt_validated(
				"Please enter the origin airport IATA code or 'Q' to return to the main menu.\n",
				"Origin airport not found.",
				lambda v: _row_exists("SELECT 1 FROM destinations WHERE UPPER(iata_code) = ?", v.strip().upper()),
			)
			if origin_airport_id is None:
				break
			destination_airport_id = prompt_validated(
				"Please enter the destination airport IATA code or 'Q' to return to the main menu.\n",
				"Destination airport not found.",
				lambda v: _row_exists("SELECT 1 FROM destinations WHERE UPPER(iata_code) = ?", v.strip().upper()),
			)
			if destination_airport_id is None:
				break
			departure_datetime = prompt_datetime(
				"Please enter the departure datetime (YYYY-MM-DD HH:MM) or'Q' to return to the main menu.\n"
			)
			if departure_datetime is None:
				break
			arrival_datetime = prompt_datetime(
				"Please enter the arrival datetime (YYYY-MM-DD HH:MM) or 'Q' to return to the main menu.\n"
			)
			if arrival_datetime is None:
				break
			pilot_license_id = prompt_validated(
				"Please enter the pilot license ID (leave blank if unassigned) or 'Q' to return to the main menu.\n",
				"Pilot license ID not found.",
				lambda v: _row_exists("SELECT 1 FROM pilots WHERE UPPER(license_id) = ?", v.strip().upper()),
			)
			if pilot_license_id is None:
				break
			if pilot_license_id == "":
				pilot_license_id = None
			airline = input_or_menu("Please enter the airline or 'Q' to return to the main menu.\n")
			if airline is None:
				break
			add_flights(
				origin_airport_id,
				destination_airport_id,
				departure_datetime,
				arrival_datetime,
				pilot_license_id,
				airline,
			)
			choice = post_action_prompt("Add Flights")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
	elif action == '3':
		while True:
			flight_number = prompt_validated(
				"Please enter the Flight Number you would like to update:\n",
				"Flight number not found. Please enter a valid flight number or 'Q' to return to the main menu.",
				lambda v: _row_exists("SELECT 1 FROM flights WHERE UPPER(flight_number) = ?", v.strip().upper()),
				allow_blank=False,
			)
			if flight_number is None:
				break
			if flight_number.strip() == "":
				print("Flight number not found. Please enter a valid flight number or 'Q' to return to the main menu.")
				continue
			flight_record = _get_flight_record(flight_number)
			if flight_record:
				print("Flight record:")
				print(_format_flight_record(flight_record))
				print("")
			allowed_flight_columns = {
				"flight_number",
				"origin_iata_code",
				"destination_iata_code",
				"departure_datetime",
				"arrival_datetime",
				"pilot_id",
				"aircraft_id",
				"airline",
				"status",
			}
			while True:
				flight_column = input_or_menu(
					"Please enter the column you would like to update:\n"
					"flight_number, origin_iata_code, destination_iata_code, departure_datetime, arrival_datetime, pilot_id, aircraft_id, airline, status\n"
				)
				if flight_column is None:
					break
				flight_column = flight_column.strip().lower()
				if flight_column in allowed_flight_columns:
					break
				print("Invalid column name. Please enter one of the listed columns or 'Q' to return to the main menu.")
			if flight_column is None:
				break
			new_value = input_or_menu("Please enter the new value:\n")
			if new_value is None:
				break
			update_flight(flight_number, flight_column, new_value)
			choice = post_action_prompt("Update Flights\n")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
	elif action == '4':
		while True:
			license_id = prompt_validated(
				"Please enter the Pilot License ID to view their schedule:\n",
				"Pilot license ID not found.",
				lambda v: _row_exists("SELECT 1 FROM pilots WHERE UPPER(license_id) = ?", v.strip().upper()),
			)
			if license_id is None:
				break
			pilot_schedule = view_pilot_schedule(license_id)
			if not pilot_schedule:
				print("No flights found for that pilot.")
			else:
				print_table(pilot_schedule, pilot_schedule_headers)
			choice = post_action_prompt("View Pilot Schedule\n")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break

	elif action == '5':
		while True:
			flight_number = prompt_validated(
				"Please enter the Flight No. to assign a pilot to:\n",
				"Flight number not found.",
				lambda v: _row_exists("SELECT 1 FROM flights WHERE UPPER(flight_number) = ?", v.strip().upper()),
				allow_blank=False,
			)
			if flight_number is None:
				break
			license_id = prompt_validated(
				"Please enter the Pilot License ID to assign to the flight:\n",
				"Pilot license ID not found.",
				lambda v: _row_exists("SELECT 1 FROM pilots WHERE UPPER(license_id) = ?", v.strip().upper()),
			)
			if license_id is None:
				break
			assign_pilot_to_flight(flight_number, license_id)
			choice = post_action_prompt("Assign Pilot to Flight\n")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
	elif action == '6':
		while True:
			values = collect_inputs([
				"Please enter the pilot's first name or 'Q' to return to the main menu.\n",
				"Please enter the pilot's last name or 'Q' to return to the main menu.\n",
				"Please enter the pilot's license ID or 'Q' to return to the main menu.\n",
				"Please enter the pilot's date of birth (YYYY-MM-DD) or 'Q' to return to the main menu.\n",
			])
			if values is None:
				break
			first_name, last_name, license_id, dob = values
			add_pilot(first_name, last_name, license_id, dob)
			choice = post_action_prompt("Add Pilot")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
	elif action == '7':
		while True:
			license_id = prompt_validated(
				"Please enter the pilot license ID you would like to update:\n",
				"That license ID is not valid. Please try again or 'Q' to abort.",
				lambda v: _row_exists("SELECT 1 FROM pilots WHERE UPPER(license_id) = ?", v.strip().upper()),
			)
			if license_id is None:
				break
			if license_id.strip() == "":
				print("That license ID is not valid. Please try again or 'Q' to abort.")
				continue
			pilot_record = _get_pilot_record(license_id)
			if pilot_record:
				print("Pilot record:")
				print(_format_pilot_record(pilot_record))
				print("")
			pilot_column = input_or_menu(
				"Please enter the column you would like to update, or 'Q' to return to the main menu.\n"
				"first_name, last_name, license_id, dob\n"
			)
			if pilot_column is None:
				break
			pilot_column = pilot_column.strip().lower()
			new_value = input_or_menu("Please enter the new value, or 'Q' to return to the main menu.\n")
			if new_value is None:
				break
			update_pilot(license_id, pilot_column, new_value)
			choice = post_action_prompt("Update Pilot\n")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break

	elif action == '8':
		while True:
			destination_filters = input_or_menu(
				"Filter destinations by:\n"
				"1. Airport Name\n"
				"2. City\n"
				"3. Country\n"
				"4. Post Code\n"
				"5. AirportIATA Code\n"
				"All. View all destinations\n"
				"Type 'Q' to return to the main menu.\n"
			)
			if destination_filters is None:
				break
			destination_filters = destination_filters.strip()
			if destination_filters.strip().lower() == "all":
				filtered_destinations = view_destinations()
				if not filtered_destinations:
					print("No destinations found.")
				else:
					print_table(filtered_destinations, destination_headers)
				choice = post_action_prompt("View Destinations")
				if choice == "Y":
					continue
				if choice == "Q":
					exit_program = True
				break
			if destination_filters in destination_filter_map:
				column = destination_filter_map[destination_filters]
				destination_value = input_or_menu(
					"Please select the value you would like to filter by. Separate multiple entries using commas.\n"
				)
				if destination_value is None:
					break
				if destination_value.strip() == "":
					print("Invalid input.")
					continue
				use_second_filter = input_or_menu(
					"Would you like to add a second filter? (Y/N)\n"
					"Type 'Q' to return to the main menu.\n"
				)
				if use_second_filter is None:
					break
				use_second_filter = use_second_filter.strip().upper()
				second_column = None
				second_value = None
				joiner = "AND"
				if use_second_filter == "Y":
					join_choice = input_or_menu(
						"Combine filters with AND (A) or OR (O)?\n"
						"Type 'Q' to return to the main menu.\n"
					)
					if join_choice is None:
						break
					join_choice = join_choice.strip().upper()
					if join_choice not in ("A", "O"):
						print("Invalid selection. Please enter A or O.")
						continue
					joiner = "AND" if join_choice == "A" else "OR"
					second_filter = input_or_menu(
						"Second filter:\n"
						"1. Airport Name\n"
						"2. City\n"
						"3. Country\n"
						"4. Post Code\n"
						"5. AirportIATA Code\n"
						"Type 'Q' to return to the main menu.\n"
					)
					if second_filter is None:
						break
					second_filter = second_filter.strip()
					if second_filter not in destination_filter_map:
						print("Invalid selection.")
						continue
					second_column = destination_filter_map[second_filter]
					second_value = input_or_menu(
						"Select the second value you would like to filter by. Separate multiple entries using commas.\n"
					)
					if second_value is None:
						break
					if second_value.strip() == "":
						print("Invalid input.")
						continue
				elif use_second_filter != "N":
					print("Invalid selection. Please enter Y or N.")
					continue
				filtered_destinations = view_destinations(
					column,
					destination_value,
					second_column,
					second_value,
					joiner,
				)
				if not filtered_destinations:
					print("No destinations found matching that query.")
				else:
					print_table(filtered_destinations, destination_headers)
				choice = post_action_prompt("View Destinations")
				if choice == "Y":
					continue
				if choice == "Q":
					exit_program = True
				break
			print("Invalid selection.")
	elif action == '9':
		while True:
			destination_id = prompt_validated(
				"Please enter the airport IATA code of the destination you would like to update or 'Q' to return to the main menu.\n",
				"Destination not found.",
				lambda v: _row_exists("SELECT 1 FROM destinations WHERE UPPER(iata_code) = ?", v.strip().upper()),
			)
			if destination_id is None:
				break
			allowed_destination_columns = {"airport_name", "city", "country", "post_code", "iata_code"}
			while True:
				destination_column = input_or_menu(
					"Please enter the column you would like to update or 'Q' to return to the main menu.\n"
					"airport_name, city, country, post_code, iata_code\n"
				)
				if destination_column is None:
					break
				destination_column = destination_column.strip().lower()
				if destination_column in allowed_destination_columns:
					break
				print("Invalid column name.")
			if destination_column is None:
				break
			new_value = input_or_menu("Please enter the new value or 'Q' to return to the main menu.\n")
			if new_value is None:
				break
			update_destination(destination_id, destination_column, new_value)
			choice = post_action_prompt("Update Destinations")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
		
	elif action == '10':
		while True:
			airport_name = prompt_validated(
				"Please enter the airport name or 'Q' to return to the main menu.\n",
				"Airport name cannot be empty.",
				lambda v: v.strip() != "",
				allow_blank=False,
			)
			if airport_name is None:
				break
			city = prompt_validated(
				"Please enter the city or 'Q' to return to the main menu.\n",
				"City cannot be empty.",
				lambda v: v.strip() != "",
				allow_blank=False,
			)
			if city is None:
				break
			country = prompt_validated(
				"Please enter the country or 'Q' to return to the main menu.\n",
				"Country cannot be empty.",
				lambda v: v.strip() != "",
				allow_blank=False,
			)
			if country is None:
				break
			post_code = prompt_validated(
				"Please enter the post code or 'Q' to return to the main menu.\n",
				"Post code cannot be empty.",
				lambda v: v.strip() != "",
				allow_blank=False,
			)
			if post_code is None:
				break
			iata_code = prompt_validated(
				"Please enter the IATA code or 'Q' to return to the main menu.\n",
				"IATA code cannot be empty.",
				lambda v: v.strip() != "",
				allow_blank=False,
			)
			if iata_code is None:
				break
			add_destination(
				airport_name,
				city,
				country,
				post_code,
				iata_code,
			)
			choice = post_action_prompt("Add Destination")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
	elif action == '11':
		while True:
			flight_number = prompt_validated(
				"Please enter the Flight No. to assign an aircraft to:\n",
				"Flight number not found.",
				lambda v: _row_exists("SELECT 1 FROM flights WHERE UPPER(flight_number) = ?", v.strip().upper()),
				allow_blank=False,
			)
			if flight_number is None:
				break
			flight_number = flight_number.strip().upper()
			tail_number = prompt_validated(
				"Please enter the aircraft tail number to assign to the flight:\n",
				"Aircraft tail number not found.",
				lambda v: _row_exists("SELECT 1 FROM aircraft WHERE UPPER(tail_number) = ?", v.strip().upper()),
			)
			if tail_number is None:
				break
			assign_aircraft_to_flight(flight_number, tail_number)
			choice = post_action_prompt("Assign Aircraft to Flight")
			if choice == "Y":
				continue
			if choice == "Q":
				exit_program = True
			break
	else:
		print("Invalid selection.")
	if exit_program:
		print("Thank you for using Uni of Bath Airlines DB Manager. Your session has ended.")
		sys.exit(0)

	

# CM500292 – Databases Coursework 
Uni of Bath Airlines – Flight Management Database
Overview

This project is a command-line flight management system built using Python and SQLite.
It simulates core airline database operations, including managing flights, pilots, destinations, and aircraft.


Features

- Add, update, and view flights
- Assign pilots to flights
- Assign aircraft to flights
- View pilot schedules
- Add and update pilots
- Add and update destinations


The system includes four core tables:

- Flights
- Pilots
- Destinations
- Aircraft


Full table definitions can be found in schema.py.

Project Structure
 ``` .
 ├── main.py # Application entry point and menu logic 
 ├── db.py # Database connection management
 ├── schema.py # Table creation (schema definition)
 ├── data.py # Seed/demo data insertion
 ├── usercommands.py # SQL queries and database operations
 ├── README.md
 └── .gitignore
``` 

How to Run

- Ensure Python 3 and tabulated (pip install tabulate) are installed.
- Navigate to the project directory.

Run: 
```python main.py```

The database will be created and seeded automatically on startup. Follow the instructions printed in the Terminal




from db import get_connection
 

def initial_data():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Seed each table only when empty so reruns stay idempotent.
    cursor.execute("SELECT COUNT(*) FROM destinations")
    count = cursor.fetchone()[0]

    if count == 0:
        conn.execute('''
        INSERT INTO destinations VALUES
        (1,'Heathrow Airport','London','UK','TW6','LHR'),
        (2,'Gatwick Airport','London','UK','RH6','LGW'),
        (3,'Manchester Airport','Manchester','UK','M90','MAN'),
        (4,'Charles de Gaulle Airport','Paris','France','95700','CDG'),
        (5,'Schiphol Airport','Amsterdam','Netherlands','1118','AMS'),
        (6,'Frankfurt Airport','Frankfurt','Germany','60547','FRA'),
        (7,'Barajas Airport','Madrid','Spain','28042','MAD'),
        (8,'Fiumicino Airport','Rome','Italy','00054','FCO'),
        (9,'Dublin Airport','Dublin','Ireland','K67','DUB'),
        (10,'Brussels Airport','Brussels','Belgium','1930','BRU'),
        (11,'Copenhagen Airport','Copenhagen','Denmark','2770','CPH'),
        (12,'Vienna Airport','Vienna','Austria','1300','VIE'),
        (13,'Zurich Airport','Zurich','Switzerland','8058','ZRH'),
        (14,'Lisbon Airport','Lisbon','Portugal','1700','LIS'),
        (15,'Athens Airport','Athens','Greece','19019','ATH');''')
    
    cursor.execute("SELECT COUNT(*) FROM pilots")
    count = cursor.fetchone()[0]

    if count == 0:
        conn.execute('''    
        INSERT INTO pilots VALUES
        (1,'John','Smith','LIC1001','1980-05-12'),
        (2,'Emma','Brown','LIC1002','1985-02-18'),
        (3,'Liam','Johnson','LIC1003','1979-11-22'),
        (4,'Olivia','Davis','LIC1004','1988-07-09'),
        (5,'Noah','Wilson','LIC1005','1982-04-01'),
        (6,'Ava','Taylor','LIC1006','1990-01-15'),
        (7,'James','Anderson','LIC1007','1975-06-30'),
        (8,'Sophia','Thomas','LIC1008','1987-03-11'),
        (9,'William','Moore','LIC1009','1981-09-25'),
        (10,'Isabella','Martin','LIC1010','1992-10-14'),
        (11,'Benjamin','Lee','LIC1011','1983-12-05'),
        (12,'Mia','Clark','LIC1012','1989-08-21'),
        (13,'Lucas','Walker','LIC1013','1978-01-02'),
        (14,'Charlotte','Hall','LIC1014','1991-04-17'),
        (15,'Henry','Allen','LIC1015','1984-06-27');''')

    cursor.execute("SELECT COUNT(*) FROM flights")
    count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM aircraft")
    aircraft_count = cursor.fetchone()[0]

    if aircraft_count == 0:
        conn.execute('''
        INSERT INTO aircraft VALUES
        (1,'G-UOBA1','Airbus A320',180),
        (2,'G-UOBA2','Airbus A320',180),
        (3,'G-UOBA3','Airbus A321',220),
        (4,'G-UOBA4','Boeing 737-800',189),
        (5,'G-UOBA5','Boeing 737-800',189),
        (6,'G-UOBA6','Embraer E190',100),
        (7,'G-UOBA7','Embraer E190',100),
        (8,'G-UOBA8','Airbus A319',144),
        (9,'G-UOBA9','Airbus A320',180),
        (10,'G-UOBA10','Airbus A321',220),
        (11,'G-UOBA11','Boeing 737-800',189),
        (12,'G-UOBA12','Airbus A320',180),
        (13,'G-UOBA13','Embraer E190',100),
        (14,'G-UOBA14','Airbus A319',144),
        (15,'G-UOBA15','Airbus A321',220);''')

    if count == 0:
        flight_rows = [
            (1, "UOB101", 1, 2, "2026-03-02 06:25", "2026-03-02 08:35", 1, 1, "Uni of Bath Airlines", "Scheduled"),
            (2, "UOB102", 2, 3, "2026-03-04 09:48", "2026-03-04 11:23", 2, 2, "Uni of Bath Airlines", "Scheduled"),
            (3, "UOB103", 3, 4, "2026-03-02 17:32", "2026-03-02 20:51", 3, 3, "Uni of Bath Airlines", "Scheduled"),
            (4, "UOB104", 4, 5, "2026-03-02 16:04", "2026-03-02 18:52", None, 4, "Uni of Bath Airlines", "Scheduled"),
            (5, "UOB105", 5, 6, "2026-03-01 06:30", "2026-03-01 07:53", 5, None, "Uni of Bath Airlines", "Scheduled"),
            (6, "UOB106", 6, 7, "2026-03-04 09:58", "2026-03-04 13:07", 6, 6, "Uni of Bath Airlines", "Scheduled"),
            (7, "UOB107", 7, 8, "2026-03-01 15:34", "2026-03-01 17:24", 7, 7, "Uni of Bath Airlines", "Scheduled"),
            (8, "UOB108", 8, 9, "2026-03-07 09:45", "2026-03-07 12:39", None, 8, "Uni of Bath Airlines", "Scheduled"),
            (9, "UOB109", 9, 10, "2026-03-05 06:06", "2026-03-05 07:46", 9, 9, "Uni of Bath Airlines", "Scheduled"),
            (10, "UOB110", 10, 11, "2026-03-07 11:48", "2026-03-07 13:59", 10, None, "Uni of Bath Airlines", "Scheduled"),
            (11, "UOB111", 11, 12, "2026-03-03 09:40", "2026-03-03 12:06", 11, 11, "Uni of Bath Airlines", "Scheduled"),
            (12, "UOB112", 12, 13, "2026-03-02 07:34", "2026-03-02 10:11", None, 12, "Uni of Bath Airlines", "Scheduled"),
            (13, "UOB113", 13, 14, "2026-03-02 12:07", "2026-03-02 14:35", 13, 13, "Uni of Bath Airlines", "Scheduled"),
            (14, "UOB114", 14, 15, "2026-03-05 06:44", "2026-03-05 09:41", 14, 14, "Uni of Bath Airlines", "Scheduled"),
            (15, "UOB115", 15, 1, "2026-03-02 12:27", "2026-03-02 13:47", 15, None, "Uni of Bath Airlines", "Scheduled"),
        ]
        conn.executemany(
            '''
            INSERT INTO flights VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            flight_rows,
        )

    conn.commit()

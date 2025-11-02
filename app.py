from flask import Flask, render_template, request, jsonify
import mysql.connector
from mysql.connector import errorcode
from datetime import date
import logging  # NEW: For better logging
import os
import json
import hashlib
import binascii
import functools
from flask import redirect, url_for, session, flash

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET') or 'dev-secret-key-please-change'  # simple secret for sessions
logging.basicConfig(level=logging.DEBUG)  # NEW: Enable debug logging

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "hello123",   # <-- change this
    "database": "housing_mgmt"
}

# --- ADDED: user helpers and file-backed store ---
USERS_FILE = r"c:\DBMS-Housing-Package\data\users.txt"

def hash_password(password: str) -> str:
    """Return salt+hash (hex) for storage."""
    salt = hashlib.sha256(os.urandom(60)).hexdigest().encode('ascii')
    pwdhash = hashlib.pbkdf2_hmac('sha512', password.encode('utf-8'), salt, 100000)
    pwdhash = binascii.hexlify(pwdhash)
    return (salt + pwdhash).decode('ascii')

def verify_password(stored_password: str, provided_password: str) -> bool:
    """Verify provided_password against stored (salt+hash)."""
    if not stored_password or len(stored_password) < 64:
        return False
    salt = stored_password[:64].encode('ascii')
    stored_pwdhash = stored_password[64:]
    pwdhash = hashlib.pbkdf2_hmac('sha512', provided_password.encode('utf-8'), salt, 100000)
    pwdhash = binascii.hexlify(pwdhash).decode('ascii')
    return pwdhash == stored_pwdhash

def ensure_users_file():
    """Create users file and seed demo accounts if missing/empty."""
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    if not os.path.exists(USERS_FILE) or os.path.getsize(USERS_FILE) == 0:
        # seed demo users (hashed)
        demo = [
            {"username":"admin_demo","role":"admin","password": hash_password("AdminPass123")},
            {"username":"applicant_demo","role":"applicant","password": hash_password("AppPass123")}
        ]
        with open(USERS_FILE,'w',encoding='utf-8') as f:
            for u in demo:
                f.write(json.dumps(u) + "\n")

def load_users():
    """Load users from USERS_FILE into dict keyed by username."""
    users = {}
    if not os.path.exists(USERS_FILE):
        return users
    with open(USERS_FILE,'r',encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                u = json.loads(line)
                users[u['username']] = u
            except Exception:
                continue
    return users

def save_user(username: str, role: str, hashed_password: str):
    """Append a new user entry to USERS_FILE."""
    u = {"username": username, "role": role, "password": hashed_password}
    with open(USERS_FILE,'a',encoding='utf-8') as f:
        f.write(json.dumps(u) + "\n")

def login_required(role=None):
    """Decorator to require login and optional role."""
    def decorator(f):
        @functools.wraps(f)
        def wrapped(*args, **kwargs):
            if not session.get('username'):
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                return "Forbidden", 403
            return f(*args, **kwargs)
        return wrapped
    return decorator

def get_conn_without_db():
    return mysql.connector.connect(host=DB_CONFIG['host'],
                                   user=DB_CONFIG['user'],
                                   password=DB_CONFIG['password'])

def get_conn():
    return mysql.connector.connect(**DB_CONFIG)

def init_db():
    # Ensure database exists
    cnx = get_conn_without_db()
    cnx.autocommit = True
    cur = cnx.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
    cur.close()
    cnx.close()

    # Connect to db and create tables in order (dependencies considered)
    conn = get_conn()
    cursor = conn.cursor()
    # User table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS User (
            name VARCHAR(50) NOT NULL CHECK (name REGEXP '^[A-Za-z. ]+$'),
            gender CHAR(1) NOT NULL CHECK (gender IN ('M', 'F')),
            telephone CHAR(10) PRIMARY KEY CHECK (telephone REGEXP '^[0-9]{10}$'),
            p_telephone CHAR(10) CHECK (p_telephone REGEXP '^[0-9]{10}$'),
            pname VARCHAR(50) CHECK (pname REGEXP '^[A-Za-z. ]+$'),
            house_no VARCHAR(20) CHECK (house_no REGEXP '^[A-Za-z0-9.-]+$'),
            street VARCHAR(50) CHECK (street REGEXP '^[A-Za-z ]+$'),
            place VARCHAR(50) CHECK (place REGEXP '^[A-Za-z ]+$'),
            state VARCHAR(50) CHECK (state REGEXP '^[A-Za-z ]+$'),
            zip_code CHAR(6) CHECK (zip_code REGEXP '^[0-9]{6}$'),
            dob DATE NOT NULL,
            dept VARCHAR(50) CHECK (dept REGEXP '^[A-Za-z ]+$'),
            m_status ENUM('yes', 'no'),
            coll_name VARCHAR(100) CHECK (coll_name REGEXP '^[A-Za-z. ]+$'),
            age INT
        );
        """)
    # Drop existing triggers (avoid duplicates)
    cursor.execute("DROP TRIGGER IF EXISTS before_user_insert;")
    cursor.execute("DROP TRIGGER IF EXISTS before_user_update;")

    # Create triggers for automatic age update
    cursor.execute("""
    CREATE TRIGGER before_user_insert
    BEFORE INSERT ON User
    FOR EACH ROW
    SET NEW.age = TIMESTAMPDIFF(YEAR, NEW.dob, CURDATE());
    """)

    cursor.execute("""
    CREATE TRIGGER before_user_update
    BEFORE UPDATE ON User
    FOR EACH ROW
    SET NEW.age = TIMESTAMPDIFF(YEAR, NEW.dob, CURDATE());
    """)

    # Applicant (references User)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Applicant (
        app_id VARCHAR(20) PRIMARY KEY,
        app_vill_pref1 TINYINT NOT NULL,
        app_apt_pref1 TINYINT NOT NULL,
        app_vill_pref2 TINYINT,
        app_apt_pref2 TINYINT,
        app_vill_pref3 TINYINT,
        app_apt_pref3 TINYINT,
        app_telephone CHAR(10) NOT NULL,
        CONSTRAINT fk_applicant_user FOREIGN KEY (app_telephone)
            REFERENCES User(telephone) ON DELETE CASCADE ON UPDATE CASCADE
    )""")

    # Employee
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Employee (
        emp_id VARCHAR(20) PRIMARY KEY,
        emp_name VARCHAR(50) NOT NULL,
        emp_service VARCHAR(30) NOT NULL,
        emp_telephone CHAR(10) NOT NULL,
        emp_dob DATE NOT NULL,
        emp_age INT
    )""")

    # Drop triggers if they already exist
    cursor.execute("DROP TRIGGER IF EXISTS before_employee_insert;")
    cursor.execute("DROP TRIGGER IF EXISTS before_employee_update;")

    # Create triggers to auto-update emp_age
    cursor.execute("""
    CREATE TRIGGER before_employee_insert
    BEFORE INSERT ON Employee
    FOR EACH ROW
    SET NEW.emp_age = TIMESTAMPDIFF(YEAR, NEW.emp_dob, CURDATE());
    """)

    cursor.execute("""
    CREATE TRIGGER before_employee_update
    BEFORE UPDATE ON Employee
    FOR EACH ROW
    SET NEW.emp_age = TIMESTAMPDIFF(YEAR, NEW.emp_dob, CURDATE());
    """)

    # Category
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Category (
        cat_no TINYINT PRIMARY KEY,
        ac_status CHAR(1) NOT NULL,
        no_bed CHAR(1) NOT NULL,
        f_status CHAR(1) NOT NULL,
        dw_status CHAR(1) NOT NULL
    )""")

    # Apartment (apt_emp_id allowed NULL so ON DELETE SET NULL works)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Apartment (
        apt_id VARCHAR(20) PRIMARY KEY,
        apt_no TINYINT NOT NULL,
        vill_no TINYINT NOT NULL,
        apt_cat_no TINYINT NOT NULL,
        apt_emp_id VARCHAR(20),
        CONSTRAINT fk_apartment_category FOREIGN KEY (apt_cat_no)
            REFERENCES Category(cat_no) ON DELETE CASCADE ON UPDATE CASCADE,
        CONSTRAINT fk_apartment_employee FOREIGN KEY (apt_emp_id)
            REFERENCES Employee(emp_id) ON DELETE SET NULL ON UPDATE CASCADE
    )""")

    # Check if 'occupied' column exists, and add it if not
    cursor.execute("SHOW COLUMNS FROM Apartment LIKE 'occupied';")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE Apartment ADD COLUMN occupied BOOLEAN DEFAULT FALSE;")

    # Resident
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Resident (
        res_id VARCHAR(20) PRIMARY KEY,
        res_telephone CHAR(10) NOT NULL,
        res_apt_id VARCHAR(20) NOT NULL,
        CONSTRAINT fk_resident_user FOREIGN KEY (res_telephone)
            REFERENCES User(telephone) ON DELETE CASCADE ON UPDATE CASCADE,
        CONSTRAINT fk_resident_apartment FOREIGN KEY (res_apt_id)
            REFERENCES Apartment(apt_id) ON DELETE CASCADE ON UPDATE CASCADE
    )""")

    # Maint_Req
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Maint_Req (
        req_id VARCHAR(20) PRIMARY KEY,
        date_fix DATE DEFAULT NULL,
        sub_date DATE NOT NULL,
        prob_desc VARCHAR(100)
    )""")

    # Has_a (resident -> req)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Has_a (
        has_res_id VARCHAR(20) NOT NULL,
        has_req_id VARCHAR(20) NOT NULL,
        PRIMARY KEY (has_res_id, has_req_id),
        CONSTRAINT fk_has_resident FOREIGN KEY (has_res_id)
            REFERENCES Resident(res_id) ON DELETE CASCADE ON UPDATE CASCADE,
        CONSTRAINT fk_has_maintreq FOREIGN KEY (has_req_id)
            REFERENCES Maint_Req(req_id) ON DELETE CASCADE ON UPDATE CASCADE
    )""")

    # For_an (apartment -> req)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS For_an (
        for_apt_id VARCHAR(20) NOT NULL,
        for_req_id VARCHAR(20) NOT NULL,
        PRIMARY KEY (for_apt_id, for_req_id),
        CONSTRAINT fk_foran_apartment FOREIGN KEY (for_apt_id)
            REFERENCES Apartment(apt_id) ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_foran_maintreq FOREIGN KEY (for_req_id)
                REFERENCES Maint_Req(req_id) ON DELETE CASCADE ON UPDATE CASCADE
    )""")

    # Deals_with (employee -> req)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS Deals_with (
        deals_emp_id VARCHAR(20) NOT NULL,
        deals_req_id VARCHAR(20) NOT NULL,
        PRIMARY KEY (deals_emp_id, deals_req_id),
        CONSTRAINT fk_deals_employee FOREIGN KEY (deals_emp_id)
            REFERENCES Employee(emp_id) ON DELETE CASCADE ON UPDATE CASCADE,
        CONSTRAINT fk_deals_maintreq FOREIGN KEY (deals_req_id)
            REFERENCES Maint_Req(req_id) ON DELETE CASCADE ON UPDATE CASCADE
    )""")

    # Insert sample categories (if not exist)
    categories_data = [
        (1, 'Y', '2', 'Y', 'N'),
        (2, 'N', '1', 'N', 'Y'),
    ]
    cursor.executemany("INSERT IGNORE INTO Category (cat_no, ac_status, no_bed, f_status, dw_status) VALUES (%s,%s,%s,%s,%s)", categories_data)

    # Insert sample employees (if not exist)
    employees_data = [
        ('E001', 'John Doe', 'Maintenance', '1234567890', '1980-01-01'),
        ('E002', 'Jane Smith', 'Cleaning', '0987654321', '1985-05-15'),
    ]
    cursor.executemany("INSERT IGNORE INTO Employee (emp_id, emp_name, emp_service, emp_telephone, emp_dob) VALUES (%s,%s,%s,%s,%s)", employees_data)

    # Populate Apartment table with sample data (if not exist)
    apartments_data = [
        ('A001', 1, 1, 1, 'E001', False),
        ('A002', 2, 1, 2, None, False),
        ('A003', 3, 1, 1, None, False),
        ('A004', 4, 2, 2, 'E002', False),
        ('A005', 5, 2, 1, None, False),
        ('A006', 6, 2, 2, None, False),
        ('A007', 7, 3, 1, None, False),
        ('A008', 8, 3, 2, None, False),
        ('A009', 9, 3, 1, None, False),
        ('A010', 10, 3, 2, None, False),
    ]
    cursor.executemany("INSERT IGNORE INTO Apartment (apt_id, apt_no, vill_no, apt_cat_no, apt_emp_id, occupied) VALUES (%s,%s,%s,%s,%s,%s)", apartments_data)

    conn.commit()
    cursor.close()
    conn.close()


@app.route('/')
def index():
    conn = get_conn()
    cur = conn.cursor(dictionary=True)
    # Fetch applicants and their assignment status
    cur.execute("""
    SELECT a.app_id, u.name, u.telephone, a.app_vill_pref1, a.app_apt_pref1, r.res_apt_id AS assigned_apt, apt.occupied
    FROM Applicant a
    LEFT JOIN User u ON a.app_telephone = u.telephone
    LEFT JOIN Resident r ON r.res_telephone = a.app_telephone
    LEFT JOIN Apartment apt ON r.res_apt_id = apt.apt_id
    ORDER BY a.app_id
    """)
    applicants = cur.fetchall()

    # Fetch apartments for dropdowns
    cur.execute("SELECT apt_id, apt_no, vill_no FROM Apartment")
    apartments = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('index.html', applicants=applicants, apartments=apartments)

@app.route('/assign')
@login_required(role='admin')
def assign():
    # New route: render a dedicated page for assigning applicants to apartments
    return render_template('assign.html')

# API endpoints (JSON) — JS will use these
@app.route('/api/add_applicant', methods=['POST'])
def api_add_applicant():
    data = request.get_json()
    app.logger.debug(f"Received data for add_applicant: {data}")  # NEW: Logging
    try:
        conn = get_conn()
        cur = conn.cursor()
        # Insert User first
        cur.execute("""
            INSERT INTO User (name, gender, telephone, p_telephone, pname, house_no, street, place, state, zip_code, dob, dept, m_status, coll_name)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            data.get('name'), data.get('gender'), data.get('telephone'),
            data.get('p_telephone'), data.get('pname'), data.get('house_no'),
            data.get('street'), data.get('place'), data.get('state'),
            data.get('zip_code'), data.get('dob'), data.get('dept'),
            data.get('m_status'), data.get('coll_name')
        ))
        # Then Applicant
        cur.execute("""
            INSERT INTO Applicant (app_id, app_vill_pref1, app_apt_pref1, app_vill_pref2, app_apt_pref2, app_vill_pref3, app_apt_pref3, app_telephone)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            data.get('app_id'), data.get('app_vill_pref1'), data.get('app_apt_pref1'),
            data.get('app_vill_pref2'), data.get('app_apt_pref2'), data.get('app_vill_pref3'), data.get('app_apt_pref3'), data.get('telephone')
        ))
        conn.commit()
        return jsonify({"status": "ok", "message": "Applicant added"})
    except mysql.connector.Error as e:
        app.logger.error(f"Database error in add_applicant: {e}")  # NEW: Logging
        return jsonify({"status": "error", "message": f"Database error: {str(e)}"}), 400
    except Exception as e:
        app.logger.error(f"General error in add_applicant: {e}")  # NEW: Logging
        return jsonify({"status": "error", "message": str(e)}), 400
    finally:
        cur.close()
        conn.close()

@app.route('/api/assign_resident', methods=['POST'])
def api_assign_resident():
    # protect API: only admin may call
    if not session.get('username') or session.get('role') != 'admin':
        return jsonify({"status":"error","message":"Unauthorized"}), 403

    data = request.get_json()
    app_id = data.get('app_id')
    app.logger.debug(f"Assigning resident for app_id: {app_id}")  # NEW: Logging
    try:
        conn = get_conn()
        cur = conn.cursor(dictionary=True)
        # Get applicant prefs
        cur.execute("SELECT * FROM Applicant WHERE app_id = %s", (app_id,))
        app = cur.fetchone()
        if not app:
            return jsonify({"status": "error", "message": "Applicant not found"}), 400
        # Find matching unoccupied apartment (prioritize pref1, then pref2, etc.)
        apt = None
        for pref in [(app['app_vill_pref1'], app['app_apt_pref1']), (app['app_vill_pref2'], app['app_apt_pref2']), (app['app_vill_pref3'], app['app_apt_pref3'])]:
            if pref[0] and pref[1]:
                cur.execute("""
                    SELECT apt_id FROM Apartment
                    WHERE occupied = FALSE AND vill_no = %s AND apt_no = %s
                    LIMIT 1
                """, (pref[0], pref[1]))
                apt = cur.fetchone()
                if apt:
                    break
        if not apt:
            return jsonify({"status": "error", "message": "No matching apartment available"}), 400
        # Assign: Insert Resident, update Apartment
        res_id = f"RES_{app_id}"
        cur.execute("INSERT INTO Resident (res_id, res_telephone, res_apt_id) VALUES (%s,%s,%s)",
                    (res_id, app['app_telephone'], apt['apt_id']))
        cur.execute("UPDATE Apartment SET occupied = TRUE WHERE apt_id = %s", (apt['apt_id'],))
        conn.commit()
        return jsonify({"status": "ok", "message": f"Assigned to {apt['apt_id']}"})
    except mysql.connector.Error as e:
        app.logger.error(f"Database error in assign_resident: {e}")  # NEW: Logging
        return jsonify({"status": "error", "message": f"Database error: {str(e)}"}), 400
    except Exception as e:
        app.logger.error(f"General error in assign_resident: {e}")  # NEW: Logging
        return jsonify({"status": "error", "message": str(e)}), 400
    finally:
        cur.close()
        conn.close()

@app.route('/api/add_maint', methods=['POST'])
def api_add_maint():
    data = request.get_json()
    app.logger.debug(f"Received data for add_maint: {data}")  # NEW: Logging
    try:
        conn = get_conn()
        cur = conn.cursor()
        # Insert into Maint_Req, then into Has_a (link resident->req)
        cur.execute("INSERT INTO Maint_Req (req_id, date_fix, sub_date, prob_desc) VALUES (%s,%s,%s,%s)",
                    (data.get('req_id'), data.get('date_fix'), data.get('sub_date'), data.get('prob_desc')))
        # link
        cur.execute("INSERT INTO Has_a (has_res_id, has_req_id) VALUES (%s,%s)",
                    (data.get('has_res_id'), data.get('req_id')))
        # optional For_an if apartment linkage provided
        if data.get('for_apt_id'):
            cur.execute("INSERT INTO For_an (for_apt_id, for_req_id) VALUES (%s,%s)",
                        (data.get('for_apt_id'), data.get('req_id')))
        conn.commit()
        return jsonify({"status": "ok", "message": "Maintenance added & linked"})
    except mysql.connector.Error as e:
        app.logger.error(f"Database error in add_maint: {e}")  # NEW: Logging

# Endpoint to return fresh HTML fragment (or JSON) for updating records via JS
@app.route('/api/records', methods=['GET'])
def api_records():
    conn = get_conn()
    cur = conn.cursor(dictionary=True)
    # Applicants
    cur.execute("""
    SELECT a.app_id, u.name, u.telephone, a.app_vill_pref1, a.app_apt_pref1, a.app_vill_pref2, a.app_apt_pref2, a.app_vill_pref3, a.app_apt_pref3
    FROM Applicant a
    LEFT JOIN User u ON a.app_telephone = u.telephone
    ORDER BY a.app_id
    """)
    applicants = cur.fetchall()
    # Residents
    cur.execute("""
    SELECT r.res_id, u.name, u.telephone, r.res_apt_id
    FROM Resident r
    LEFT JOIN User u ON r.res_telephone = u.telephone
    ORDER BY r.res_id
    """)
    residents = cur.fetchall()
    # Categories
    cur.execute("SELECT cat_no, ac_status, no_bed, f_status, dw_status FROM Category ORDER BY cat_no")
    categories = cur.fetchall()
    # Free Apartments
    cur.execute("SELECT apt_id, apt_no, vill_no, apt_cat_no FROM Apartment WHERE occupied = FALSE ORDER BY apt_id")
    freeApartments = cur.fetchall()
    # Apartments (for dropdowns)
    cur.execute("SELECT apt_id, apt_no, vill_no FROM Apartment")
    apartments = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify({"applicants": applicants, "residents": residents, "categories": categories, "freeApartments": freeApartments, "apartments": apartments})

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        users = load_users()
        user = users.get(username)
        if user and verify_password(user['password'], password):
            session['username'] = username
            session['role'] = user['role']
            flash('Logged in successfully.', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        # enforce applicant-only signups regardless of any client-sent value
        role = 'applicant'
        users = load_users()
        if username in users:
            flash('Username already exists. Please choose another.', 'danger')
        else:
            hashed_password = hash_password(password)
            save_user(username, role, hashed_password)
            flash('Account created successfully! You can now log in.', 'success')
            return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/admin/create', methods=['GET', 'POST'])
@login_required(role='admin')
def create_admin():
    """Admin-only page to create other admin accounts."""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if not username or not password:
            flash('Username and password are required.', 'danger')
            return render_template('admin_create.html')
        users = load_users()
        if username in users:
            flash('Username already exists. Choose another.', 'danger')
            return render_template('admin_create.html')
        # enforce admin role and only allow when current user is admin (decorator ensures)
        hashed_password = hash_password(password)
        save_user(username, 'admin', hashed_password)
        flash(f'Admin account "{username}" created.', 'success')
        return redirect(url_for('index'))
    return render_template('admin_create.html')

# ensure users file is present/seeded before app run
ensure_users_file()

if __name__ == '__main__':
    try:
        init_db()
    except mysql.connector.Error as err:
        print("DB init error:", err)
        raise
    app.run(debug=True)
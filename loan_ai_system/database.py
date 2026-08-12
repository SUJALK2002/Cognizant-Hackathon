import sqlite3
import bcrypt

def init_db():
    conn = sqlite3.connect('leads.db')
    cursor = conn.cursor()
    
    # 1. Users Table (Authentication & Roles)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 2. Captured Leads Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT,
            employment_type TEXT,
            monthly_income REAL,
            existing_emi REAL,
            loan_purpose TEXT,
            requested_amount REAL,
            tenure_years INT,
            recommended_product TEXT,
            calculated_emi REAL,
            status TEXT DEFAULT 'Pending Review',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    
    # 3. Loan Products Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS loan_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT,
            min_income REAL,
            interest_rate REAL,
            max_amount REAL,
            category TEXT,
            min_cibil INT
        )
    ''')

    # Seed Default Admin & Customer Accounts if empty
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        admin_pass = bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user_pass = bcrypt.hashpw("user123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        cursor.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", ("admin", admin_pass, "admin"))
        cursor.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", ("john_doe", user_pass, "customer"))

    # Seed Default Loan Products if empty
    cursor.execute("SELECT COUNT(*) FROM loan_products")
    if cursor.fetchone()[0] == 0:
        products = [
            ("Green EV Auto Loan", 30000, 7.5, 2500000, "EV Auto", 650),
            ("Flexible Home Loan", 50000, 8.4, 10000000, "Home", 700),
            ("Personal Flexi Credit", 25000, 11.5, 1000000, "Personal", 600),
            ("Business Express Line", 80000, 10.0, 5000000, "Business", 720)
        ]
        cursor.executemany("INSERT INTO loan_products (product_name, min_income, interest_rate, max_amount, category, min_cibil) VALUES (?, ?, ?, ?, ?, ?)", products)
        
    conn.commit()
    conn.close()

# Helper Functions for Auth
def create_user(username, password, role='customer'):
    conn = sqlite3.connect('leads.db')
    cursor = conn.cursor()
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    try:
        cursor.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", (username, password_hash, role))
        conn.commit()
        return True, "User registered successfully!"
    except sqlite3.IntegrityError:
        return False, "Username already exists."
    finally:
        conn.close()

def authenticate_user(username, password):
    conn = sqlite3.connect('leads.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, password_hash, role FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        user_id, stored_hash, role = row
        if bcrypt.checkpw(password.encode('utf-8'), stored_hash.encode('utf-8')):
            return {"id": user_id, "username": username, "role": role}
    return None

if __name__ == "__main__":
    init_db()
    print("Upgraded Database initialized with Auth and Roles!")
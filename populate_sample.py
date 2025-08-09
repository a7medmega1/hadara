import sqlite3, os
DB_FILE = os.path.join(os.path.dirname(__file__), 'hadara_foum_desktop.db')
conn = sqlite3.connect(DB_FILE)
c = conn.cursor()
# sample products
c.execute("INSERT INTO products (name,price,stock) VALUES ('مرتبة عادية', 1200.00, 10)")
c.execute("INSERT INTO products (name,price,stock) VALUES ('اسفنج ميموري', 2500.00, 5)")
# sample customers
c.execute("INSERT INTO customers (name,phone) VALUES ('عميل تجريبي','01000000000')")
conn.commit(); conn.close()
print('Sample data inserted')

import sys, os, sqlite3, datetime
from PyQt5 import QtWidgets, QtGui, QtCore
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import io
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

DB_FILE = os.path.join(os.path.dirname(__file__), 'hadara_foum_desktop.db')
COMPANY_NAME = 'حضارة فوم'
DEVELOPER_SIG = 'م / احمد 01044288553'

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT, price REAL, stock INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, name TEXT, phone TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY, customer_id INTEGER, date TEXT, total REAL, payment_type TEXT, paid_amount REAL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sale_items (id INTEGER PRIMARY KEY, sale_id INTEGER, product_id INTEGER, qty INTEGER, price REAL)''')
    conn.commit()
    conn.close()

class AddProductDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('إضافة منتج')
        self.setLayout(QtWidgets.QFormLayout())
        self.name = QtWidgets.QLineEdit()
        self.price = QtWidgets.QDoubleSpinBox(); self.price.setMaximum(1e9); self.price.setDecimals(2)
        self.stock = QtWidgets.QSpinBox(); self.stock.setMaximum(1_000_000)
        self.layout().addRow('اسم المنتج', self.name)
        self.layout().addRow('السعر', self.price)
        self.layout().addRow('المخزون', self.stock)
        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok|QtWidgets.QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        self.layout().addRow(btns)
    def get_data(self):
        return self.name.text().strip(), float(self.price.value()), int(self.stock.value())

class AddCustomerDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('إضافة عميل')
        self.setLayout(QtWidgets.QFormLayout())
        self.name = QtWidgets.QLineEdit()
        self.phone = QtWidgets.QLineEdit()
        self.layout().addRow('اسم العميل', self.name)
        self.layout().addRow('الهاتف', self.phone)
        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok|QtWidgets.QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        self.layout().addRow(btns)
    def get_data(self):
        return self.name.text().strip(), self.phone.text().strip()

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('حضارة فوم - نظام المبيعات')
        # set icon if exists
        icon_path = os.path.join(os.path.dirname(__file__), 'assets','logo.ico')
        if os.path.exists(icon_path):
            self.setWindowIcon(QtGui.QIcon(icon_path))
        self.conn = sqlite3.connect(DB_FILE)
        self.conn.row_factory = sqlite3.Row
        self.cart = []  # list of dicts {product_id, name, price, qty}
        self.init_ui()
        self.refresh_all()

    def init_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        v = QtWidgets.QVBoxLayout(central)
        # header
        header = QtWidgets.QHBoxLayout()
        logo = QtWidgets.QLabel(COMPANY_NAME)
        logo.setStyleSheet('font-size:20px; font-weight:700; color:#0d47a1;')
        header.addWidget(logo)
        header.addStretch()
        header.addWidget(QtWidgets.QLabel(DEVELOPER_SIG))
        v.addLayout(header)

        tabs = QtWidgets.QTabWidget()
        v.addWidget(tabs)

        # Dashboard tab
        self.tab_dashboard = QtWidgets.QWidget(); tabs.addTab(self.tab_dashboard, 'لوحة التحكم')
        self.build_dashboard()

        # Products tab
        self.tab_products = QtWidgets.QWidget(); tabs.addTab(self.tab_products, 'المنتجات')
        self.build_products_tab()

        # Customers tab
        self.tab_customers = QtWidgets.QWidget(); tabs.addTab(self.tab_customers, 'العملاء')
        self.build_customers_tab()

        # Cart tab
        self.tab_cart = QtWidgets.QWidget(); tabs.addTab(self.tab_cart, 'السلة / بيع')
        self.build_cart_tab()

        # Reports tab
        self.tab_reports = QtWidgets.QWidget(); tabs.addTab(self.tab_reports, 'تقارير')
        self.build_reports_tab()

        # Backup button
        hb = QtWidgets.QHBoxLayout(); v.addLayout(hb)
        backup_btn = QtWidgets.QPushButton('نسخ احتياطي لقاعدة البيانات')
        backup_btn.clicked.connect(self.backup_db)
        hb.addStretch(); hb.addWidget(backup_btn)

    def build_dashboard(self):
        layout = QtWidgets.QVBoxLayout(self.tab_dashboard)
        # top stats
        stats_layout = QtWidgets.QHBoxLayout()
        self.lbl_products_count = QtWidgets.QLabel('0'); self.lbl_customers_count = QtWidgets.QLabel('0'); self.lbl_total_sales = QtWidgets.QLabel('0.00')
        for title, lbl in [('المنتجات', self.lbl_products_count), ('العملاء', self.lbl_customers_count), ('إجمالي المبيعات', self.lbl_total_sales)]:
            card = QtWidgets.QFrame(); card.setFrameShape(QtWidgets.QFrame.StyledPanel); card.setStyleSheet('padding:12px; border-radius:8px; background:#fff;')
            card_layout = QtWidgets.QVBoxLayout(card)
            card_layout.addWidget(QtWidgets.QLabel(title)); card_layout.addWidget(lbl)
            stats_layout.addWidget(card)
        layout.addLayout(stats_layout)

        # charts area using matplotlib
        self.fig_sales = plt.Figure(figsize=(6,3))
        self.canvas_sales = FigureCanvas(self.fig_sales)
        layout.addWidget(self.canvas_sales)

    def build_products_tab(self):
        layout = QtWidgets.QVBoxLayout(self.tab_products)
        btns = QtWidgets.QHBoxLayout()
        add_btn = QtWidgets.QPushButton('إضافة منتج'); add_btn.clicked.connect(self.add_product)
        refresh_btn = QtWidgets.QPushButton('تحديث'); refresh_btn.clicked.connect(self.refresh_products)
        btns.addWidget(add_btn); btns.addWidget(refresh_btn); btns.addStretch()
        layout.addLayout(btns)
        self.tbl_products = QtWidgets.QTableWidget(0,5); self.tbl_products.setHorizontalHeaderLabels(['ID','اسم','السعر','المخزون','أوامر'])
        self.tbl_products.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_products)

    def build_customers_tab(self):
        layout = QtWidgets.QVBoxLayout(self.tab_customers)
        btns = QtWidgets.QHBoxLayout()
        add_btn = QtWidgets.QPushButton('إضافة عميل'); add_btn.clicked.connect(self.add_customer)
        btns.addWidget(add_btn); btns.addStretch()
        layout.addLayout(btns)
        self.tbl_customers = QtWidgets.QTableWidget(0,3); self.tbl_customers.setHorizontalHeaderLabels(['ID','اسم','هاتف'])
        self.tbl_customers.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_customers)

    def build_cart_tab(self):
        layout = QtWidgets.QVBoxLayout(self.tab_cart)
        # add product to cart area
        area = QtWidgets.QHBoxLayout()
        self.cmb_products = QtWidgets.QComboBox()
        self.spin_qty = QtWidgets.QSpinBox(); self.spin_qty.setMinimum(1); self.spin_qty.setMaximum(1000000)
        btn_add = QtWidgets.QPushButton('أضف للسلة'); btn_add.clicked.connect(self.cart_add)
        area.addWidget(QtWidgets.QLabel('المنتج')); area.addWidget(self.cmb_products); area.addWidget(QtWidgets.QLabel('الكمية')); area.addWidget(self.spin_qty); area.addWidget(btn_add)
        layout.addLayout(area)
        # cart table
        self.tbl_cart = QtWidgets.QTableWidget(0,4); self.tbl_cart.setHorizontalHeaderLabels(['اسم','سعر','كمية','مجموع'])
        self.tbl_cart.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_cart)
        # checkout area
        hb = QtWidgets.QHBoxLayout()
        self.cmb_customers = QtWidgets.QComboBox(); self.cmb_customers.addItem('--- عميل نقدي ---', 0)
        self.cmb_payment = QtWidgets.QComboBox(); self.cmb_payment.addItems(['كاش','آجل'])
        self.spin_paid = QtWidgets.QDoubleSpinBox(); self.spin_paid.setMaximum(1e9); self.spin_paid.setDecimals(2)
        btn_checkout = QtWidgets.QPushButton('إنهاء و إنشاء فاتورة'); btn_checkout.clicked.connect(self.checkout)
        hb.addWidget(QtWidgets.QLabel('العميل')); hb.addWidget(self.cmb_customers); hb.addWidget(QtWidgets.QLabel('نوع الدفع')); hb.addWidget(self.cmb_payment); hb.addWidget(QtWidgets.QLabel('دُفع الآن')); hb.addWidget(self.spin_paid); hb.addWidget(btn_checkout)
        layout.addLayout(hb)

    def build_reports_tab(self):
        layout = QtWidgets.QVBoxLayout(self.tab_reports)
        btn_refresh = QtWidgets.QPushButton('تحديث التقارير'); btn_refresh.clicked.connect(self.refresh_reports)
        layout.addWidget(btn_refresh)
        # top products chart
        self.fig_top = plt.Figure(figsize=(6,3))
        self.canvas_top = FigureCanvas(self.fig_top)
        layout.addWidget(self.canvas_top)
        # sales table
        self.tbl_sales = QtWidgets.QTableWidget(0,4); self.tbl_sales.setHorizontalHeaderLabels(['ID','التاريخ','العميل','المجموع'])
        self.tbl_sales.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        layout.addWidget(self.tbl_sales)

    def add_product(self):
        dlg = AddProductDialog(self)
        if dlg.exec_():
            name, price, stock = dlg.get_data()
            if not name: return
            cur = self.conn.cursor()
            cur.execute('INSERT INTO products (name,price,stock) VALUES (?,?,?)',(name,price,stock))
            self.conn.commit()
            self.refresh_products(); self.refresh_all()

    def refresh_products(self):
        cur = self.conn.cursor(); cur.execute('SELECT * FROM products'); rows = cur.fetchall()
        self.tbl_products.setRowCount(0)
        self.cmb_products.clear()
        for r in rows:
            row = self.tbl_products.rowCount(); self.tbl_products.insertRow(row)
            self.tbl_products.setItem(row,0, QtWidgets.QTableWidgetItem(str(r['id'])))
            self.tbl_products.setItem(row,1, QtWidgets.QTableWidgetItem(r['name']))
            self.tbl_products.setItem(row,2, QtWidgets.QTableWidgetItem(f"{r['price']:.2f}"))
            self.tbl_products.setItem(row,3, QtWidgets.QTableWidgetItem(str(r['stock'])))
            btn = QtWidgets.QPushButton('حذف'); btn.clicked.connect(lambda ch, pid=r['id']: self.delete_product(pid))
            self.tbl_products.setCellWidget(row,4, btn)
            self.cmb_products.addItem(f"{r['name']} (مخزن:{r['stock']})", r['id'])

    def delete_product(self, pid):
        cur = self.conn.cursor(); cur.execute('DELETE FROM products WHERE id=?',(pid,)); self.conn.commit(); self.refresh_products(); self.refresh_all()

    def add_customer(self):
        dlg = AddCustomerDialog(self)
        if dlg.exec_():
            name, phone = dlg.get_data()
            if not name: return
            cur = self.conn.cursor(); cur.execute('INSERT INTO customers (name,phone) VALUES (?,?)',(name,phone)); self.conn.commit(); self.refresh_customers(); self.refresh_all()

    def refresh_customers(self):
        cur = self.conn.cursor(); cur.execute('SELECT * FROM customers'); rows = cur.fetchall()
        self.tbl_customers.setRowCount(0); self.cmb_customers.clear(); self.cmb_customers.addItem('--- عميل نقدي ---', 0)
        for r in rows:
            row = self.tbl_customers.rowCount(); self.tbl_customers.insertRow(row)
            self.tbl_customers.setItem(row,0, QtWidgets.QTableWidgetItem(str(r['id'])))
            self.tbl_customers.setItem(row,1, QtWidgets.QTableWidgetItem(r['name']))
            self.tbl_customers.setItem(row,2, QtWidgets.QTableWidgetItem(r['phone']))
            self.cmb_customers.addItem(r['name'], r['id'])

    def cart_add(self):
        idx = self.cmb_products.currentIndex(); pid = self.cmb_products.itemData(idx)
        if not pid: return
        qty = int(self.spin_qty.value())
        cur = self.conn.cursor(); cur.execute('SELECT * FROM products WHERE id=?',(pid,)); p = cur.fetchone()
        if not p: return
        if p['stock'] < qty:
            QtWidgets.QMessageBox.warning(self, 'خطأ', 'الكمية أكبر من المخزون')
            return
        # add to cart or update qty
        for it in self.cart:
            if it['product_id']==pid:
                it['qty'] += qty; break
        else:
            self.cart.append({'product_id': pid, 'name': p['name'], 'price': p['price'], 'qty': qty})
        self.refresh_cart_view()

    def refresh_cart_view(self):
        self.tbl_cart.setRowCount(0)
        for it in self.cart:
            row = self.tbl_cart.rowCount(); self.tbl_cart.insertRow(row)
            self.tbl_cart.setItem(row,0, QtWidgets.QTableWidgetItem(it['name']))
            self.tbl_cart.setItem(row,1, QtWidgets.QTableWidgetItem(f"{it['price']:.2f}"))
            self.tbl_cart.setItem(row,2, QtWidgets.QTableWidgetItem(str(it['qty'])))
            self.tbl_cart.setItem(row,3, QtWidgets.QTableWidgetItem(f"{it['price']*it['qty']:.2f}"))

    def checkout(self):
        if not self.cart:
            QtWidgets.QMessageBox.information(self, 'معلومات', 'السلة فارغة'); return
        customer_id = self.cmb_customers.currentData()
        payment = self.cmb_payment.currentText()
        paid = float(self.spin_paid.value())
        # compute total and apply stock changes
        total = sum(it['price']*it['qty'] for it in self.cart)
        cur = self.conn.cursor()
        cur.execute('INSERT INTO sales (customer_id,date,total,payment_type,paid_amount) VALUES (?,?,?,?,?)', (customer_id, datetime.datetime.now().isoformat(), total, payment, paid))
        sale_id = cur.lastrowid
        for it in self.cart:
            cur.execute('INSERT INTO sale_items (sale_id,product_id,qty,price) VALUES (?,?,?,?)',(sale_id, it['product_id'], it['qty'], it['price']))
            # reduce stock
            cur.execute('UPDATE products SET stock = stock - ? WHERE id=?', (it['qty'], it['product_id']))
        self.conn.commit()
        # generate pdf invoice
        self.generate_invoice_pdf(sale_id)
        QtWidgets.QMessageBox.information(self, 'نجح', f'تم إنشاء الفاتورة رقم {sale_id}')
        self.cart = []; self.refresh_cart_view(); self.refresh_products(); self.refresh_all()

    def generate_invoice_pdf(self, sale_id):
        cur = self.conn.cursor(); cur.execute('SELECT * FROM sales WHERE id=?',(sale_id,)); sale = cur.fetchone()
        cur.execute('SELECT si.*, p.name FROM sale_items si JOIN products p ON p.id=si.product_id WHERE si.sale_id=?',(sale_id,)); items = cur.fetchall()
        pdf_path = os.path.join(os.path.dirname(__file__), f'invoice_{sale_id}.pdf')
        c = canvas.Canvas(pdf_path, pagesize=A4)
        c.setFont('Helvetica', 12)
        c.drawString(50, 800, f"{COMPANY_NAME} - فاتورة رقم {sale_id}")
        c.drawString(50, 785, f"التاريخ: {sale['date']}")
        y = 750
        for it in items:
            line = f"{it['name']} x{it['qty']}  @{it['price']:.2f}  = {it['qty']*it['price']:.2f}"
            c.drawString(50, y, line); y -= 18
            if y < 50:
                c.showPage(); y = 800
        c.drawString(50, y-10, f"الإجمالي: {sale['total']:.2f}")
        c.drawString(50, 30, DEVELOPER_SIG)
        c.save()
        # open the generated PDF using default system viewer
        try:
            if sys.platform.startswith('win'):
                os.startfile(pdf_path)
            else:
                import webbrowser; webbrowser.open('file://' + os.path.realpath(pdf_path))
        except Exception as e:
            print('Could not open PDF', e)

    def refresh_reports(self):
        # top products
        cur = self.conn.cursor()
        cur.execute('SELECT p.name, SUM(si.qty) as sold FROM sale_items si JOIN products p ON p.id=si.product_id GROUP BY p.id ORDER BY sold DESC LIMIT 10')
        rows = cur.fetchall()
        # draw bar chart
        names = [r['name'] for r in rows]; sold = [r['sold'] for r in rows]
        self.fig_top.clf(); ax = self.fig_top.subplots(); ax.barh(names[::-1], sold[::-1]); ax.set_title('أعلى المنتجات مبيعًا'); self.canvas_top.draw()
        # sales table
        cur.execute('SELECT * FROM sales ORDER BY date DESC LIMIT 100')
        sales = cur.fetchall(); self.tbl_sales.setRowCount(0)
        for s in sales:
            row = self.tbl_sales.rowCount(); self.tbl_sales.insertRow(row)
            self.tbl_sales.setItem(row,0, QtWidgets.QTableWidgetItem(str(s['id'])))
            self.tbl_sales.setItem(row,1, QtWidgets.QTableWidgetItem(str(s['date'])))
            # customer name
            cust = 'نقدي' if s['customer_id'] in (None,0) else ''
            if s['customer_id']:
                cur.execute('SELECT name FROM customers WHERE id=?',(s['customer_id'],)); r = cur.fetchone()
                if r: cust = r['name']
            self.tbl_sales.setItem(row,2, QtWidgets.QTableWidgetItem(cust))
            self.tbl_sales.setItem(row,3, QtWidgets.QTableWidgetItem(f"{s['total']:.2f}"))

    def refresh_all(self):
        cur = self.conn.cursor(); cur.execute('SELECT COUNT(*) as c FROM products'); self.lbl_products_count.setText(str(cur.fetchone()['c']))
        cur.execute('SELECT COUNT(*) as c FROM customers'); self.lbl_customers_count.setText(str(cur.fetchone()['c']))
        cur.execute('SELECT SUM(total) as s FROM sales'); r = cur.fetchone(); self.lbl_total_sales.setText(f"{(r['s'] or 0):.2f}")
        # sales chart last 30 days
        cur.execute("SELECT date(total), total FROM sales ORDER BY date DESC LIMIT 30")  # placeholder simple view
        # refresh products & customers & reports
        self.refresh_products(); self.refresh_customers(); self.refresh_reports()

    def backup_db(self):
        import shutil, time
        src = DB_FILE
        dest_dir = os.path.join(os.path.dirname(__file__), 'backups'); os.makedirs(dest_dir, exist_ok=True)
        fname = os.path.join(dest_dir, f'backup_{int(time.time())}.sqlite')
        shutil.copy2(src, fname)
        QtWidgets.QMessageBox.information(self, 'تم', 'تم عمل نسخة احتياطية: ' + fname)

def main():
    init_db()
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow(); w.resize(1100,700); w.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()

import pymysql
pymysql.install_as_MySQLdb()

from flask import Flask, request, jsonify, render_template, session, redirect
from flask_mysqldb import MySQL
import MySQLdb.cursors
import os, random, string
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
from functools import wraps

app = Flask(__name__)
app.secret_key = 'toyshop_secret_2025'

# ── MySQL ─────────────────────────────────────────────────────────────────────
app.config['MYSQL_HOST']        = 'localhost'
app.config['MYSQL_USER']        = 'root'
app.config['MYSQL_PASSWORD']    = 'San@0725'        # ← your MySQL password
app.config['MYSQL_DB']          = 'toyshop'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'
app.config['MYSQL_CHARSET']     = 'utf8mb4'

mysql = MySQL(app)

# ── File Upload ───────────────────────────────────────────────────────────────
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
ALLOWED_EXT   = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER']      = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
def db():
    return mysql.connection.cursor()

def commit():
    mysql.connection.commit()

def allowed_file(f):
    return '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXT

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            if request.is_json or request.method != 'GET':
                return jsonify({'success': False, 'error': 'Unauthorized'}), 401
            return redirect('/admin/login')
        return f(*args, **kwargs)
    return decorated

def is_setup_done():
    try:
        cur = db()
        cur.execute("SELECT COUNT(*) as cnt FROM admin_users")
        return cur.fetchone()['cnt'] > 0
    except:
        return False

def get_setting(key):
    try:
        cur = db()
        cur.execute("SELECT value FROM settings WHERE key_name=%s", (key,))
        row = cur.fetchone()
        return row['value'] if row else None
    except:
        return None

def set_setting(key, value):
    cur = db()
    cur.execute("INSERT INTO settings (key_name,value) VALUES (%s,%s) ON DUPLICATE KEY UPDATE value=%s",
                (key, value, value))
    commit()

# ════════════════════════════════════════════════════════════════════════════
#  PAGE ROUTES
# ════════════════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/admin/setup')
def setup_page():
    if is_setup_done():
        return redirect('/admin/login')
    return render_template('setup.html')

@app.route('/admin/login')
def login_page():
    if not is_setup_done():
        return redirect('/admin/setup')
    if session.get('admin_logged_in'):
        return redirect('/admin')
    return render_template('login.html')

@app.route('/admin')
@admin_required
def admin_page():
    return render_template('admin.html')

# ════════════════════════════════════════════════════════════════════════════
#  AUTH
# ════════════════════════════════════════════════════════════════════════════

@app.route('/api/admin/setup', methods=['POST'])
def admin_setup():
    if is_setup_done():
        return jsonify({'success': False, 'error': 'Already setup'}), 403
    data = request.json
    email = data.get('email', '').strip()
    pwd   = data.get('password', '').strip()
    if not email or not pwd or len(pwd) < 6:
        return jsonify({'success': False, 'error': 'Valid email and min 6 char password required'}), 400
    cur = db()
    cur.execute("INSERT INTO admin_users (email,password) VALUES (%s,%s)", (email, pwd))
    commit()
    return jsonify({'success': True})

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    cur  = db()
    cur.execute("SELECT * FROM admin_users WHERE email=%s AND password=%s",
                (data.get('email',''), data.get('password','')))
    if cur.fetchone():
        session.clear()
        session['admin_logged_in'] = True
        session['admin_email']     = data['email']
        session.permanent          = False
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Invalid email or password'}), 401

@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/admin/me')
@admin_required
def admin_me():
    return jsonify({'email': session.get('admin_email','')})

@app.route('/api/admin/change-password', methods=['POST'])
@admin_required
def change_password():
    data     = request.json
    new_pass = data.get('new_password','').strip()
    cur_pass = data.get('current_password','').strip()
    email    = session.get('admin_email')
    if len(new_pass) < 6:
        return jsonify({'success': False, 'error': 'Min 6 characters'}), 400
    cur = db()
    cur.execute("SELECT id FROM admin_users WHERE email=%s AND password=%s", (email, cur_pass))
    if not cur.fetchone():
        return jsonify({'success': False, 'error': 'Current password is wrong'}), 400
    cur.execute("UPDATE admin_users SET password=%s WHERE email=%s", (new_pass, email))
    commit()
    return jsonify({'success': True})

# ════════════════════════════════════════════════════════════════════════════
#  SETTINGS
# ════════════════════════════════════════════════════════════════════════════

@app.route('/api/settings')
def get_settings():
    return jsonify({
        'payment_qr':   get_setting('payment_qr'),
        'shop_name':    get_setting('shop_name') or 'ToyLand',
        'whatsapp':     get_setting('whatsapp') or '',
        'shop_address': get_setting('shop_address') or ''
    })

@app.route('/api/settings', methods=['POST'])
@admin_required
def update_settings():
    data = request.json
    for key in ['shop_name','whatsapp','shop_address']:
        if key in data:
            set_setting(key, data[key])
    return jsonify({'success': True})

@app.route('/api/settings/qr', methods=['POST'])
@admin_required
def upload_qr():
    if 'qr' not in request.files:
        return jsonify({'success': False, 'error': 'No file'}), 400
    file = request.files['qr']
    if not file or not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file type'}), 400
    filename = secure_filename('payment_qr_' + file.filename)
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    qr_path = f'/static/uploads/{filename}'
    set_setting('payment_qr', qr_path)
    return jsonify({'success': True, 'path': qr_path})

# ════════════════════════════════════════════════════════════════════════════
#  PRODUCTS
# ════════════════════════════════════════════════════════════════════════════

@app.route('/api/products')
def get_products():
    category = request.args.get('category','')
    featured = request.args.get('featured','')
    cur = db()
    if featured:
        cur.execute("SELECT * FROM products WHERE available=1 AND featured=1 ORDER BY created_at DESC")
    elif category and category != 'all':
        cur.execute("SELECT * FROM products WHERE available=1 AND category=%s ORDER BY created_at DESC", (category,))
    else:
        cur.execute("SELECT * FROM products WHERE available=1 ORDER BY created_at DESC")
    items = cur.fetchall()
    for i in items:
        i['price'] = float(i['price'])
        if i.get('old_price'): i['old_price'] = float(i['old_price'])
        if i.get('created_at'): i['created_at'] = str(i['created_at'])
    return jsonify(items)

@app.route('/api/products/all')
@admin_required
def get_all_products():
    cur = db()
    cur.execute("SELECT * FROM products ORDER BY created_at DESC")
    items = cur.fetchall()
    for i in items:
        i['price'] = float(i['price'])
        if i.get('old_price'): i['old_price'] = float(i['old_price'])
        if i.get('created_at'): i['created_at'] = str(i['created_at'])
    return jsonify(items)

@app.route('/api/products', methods=['POST'])
@admin_required
def add_product():
    name     = request.form.get('name','').strip()
    category = request.form.get('category','').strip()
    price    = request.form.get('price',0)
    old_price= request.form.get('old_price','').strip()
    desc     = request.form.get('desc','').strip()
    stock    = request.form.get('stock',0)
    featured = request.form.get('featured','0')
    if not name or not category or not price:
        return jsonify({'success': False, 'error': 'Name, Category and Price required'}), 400
    image_path = None
    if 'image' in request.files:
        file = request.files['image']
        if file and file.filename and allowed_file(file.filename):
            filename   = secure_filename(f"{name.replace(' ','_')}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_path = f'/static/uploads/{filename}'
    cur = db()
    cur.execute(
        "INSERT INTO products (name,category,price,old_price,description,image,stock,featured,available) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1)",
        (name, category, price, old_price or None, desc, image_path, stock, 1 if featured=='1' else 0)
    )
    commit()
    return jsonify({'success': True, 'id': cur.lastrowid})

@app.route('/api/products/<int:pid>', methods=['PUT'])
@admin_required
def update_product(pid):
    is_mp  = request.content_type and 'multipart' in request.content_type
    data   = request.form if is_mp else (request.json or {})
    cur    = db()
    fields, vals = [], []
    for f in ['name','category','description']:
        if f in data: fields.append(f'`{f}`=%s'); vals.append(data[f])
    if 'price'     in data: fields.append('price=%s');     vals.append(float(data['price']))
    if 'old_price' in data: fields.append('old_price=%s'); vals.append(float(data['old_price']) if data['old_price'] else None)
    if 'stock'     in data: fields.append('stock=%s');     vals.append(int(data['stock']))
    if 'available' in data: fields.append('available=%s'); vals.append(int(data['available']))
    if 'featured'  in data: fields.append('featured=%s');  vals.append(int(data['featured']))
    if request.files and 'image' in request.files:
        file = request.files['image']
        if file and file.filename and allowed_file(file.filename):
            fn = secure_filename(f"prod{pid}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], fn))
            fields.append('image=%s'); vals.append(f'/static/uploads/{fn}')
    if not fields:
        return jsonify({'success': False, 'error': 'Nothing to update'}), 400
    vals.append(pid)
    cur.execute(f"UPDATE products SET {', '.join(fields)} WHERE id=%s", vals)
    commit()
    return jsonify({'success': True})

@app.route('/api/products/<int:pid>', methods=['DELETE'])
@admin_required
def delete_product(pid):
    cur = db()
    cur.execute("SELECT image FROM products WHERE id=%s", (pid,))
    row = cur.fetchone()
    if row and row['image']:
        try:
            path = os.path.join(os.path.dirname(__file__), row['image'].lstrip('/'))
            if os.path.exists(path): os.remove(path)
        except: pass
    cur.execute("DELETE FROM products WHERE id=%s", (pid,))
    commit()
    return jsonify({'success': True})

# ════════════════════════════════════════════════════════════════════════════
#  ORDERS
# ════════════════════════════════════════════════════════════════════════════

@app.route('/api/orders', methods=['POST'])
def place_order():
    data = request.json
    cur  = db()
    cur.execute(
        """INSERT INTO orders (customer_name,customer_phone,customer_email,customer_address,
           payment_method,transaction_id,total,status,payment_status,notes)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (data['name'], data['phone'], data.get('email',''),
         data['address'], data.get('payment_method','COD'),
         data.get('transaction_id',''),
         data['total'],
         'Pending',
         'Paid' if data.get('payment_method')=='UPI' else 'COD',
         data.get('notes',''))
    )
    order_id = cur.lastrowid
    for item in data['items']:
        cur.execute(
            "INSERT INTO order_items (order_id,product_id,name,category,image,price,quantity) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (order_id, item.get('id'), item['name'], item.get('category',''),
             item.get('image',''), item['price'], item['qty'])
        )
    commit()
    return jsonify({'success': True, 'id': order_id})

@app.route('/api/orders')
@admin_required
def get_orders():
    cur = db()
    cur.execute("SELECT * FROM orders ORDER BY created_at DESC")
    orders = cur.fetchall()
    for o in orders:
        o['total'] = float(o['total'])
        if o.get('created_at'): o['created_at'] = str(o['created_at'])
        cur.execute("SELECT * FROM order_items WHERE order_id=%s", (o['id'],))
        items = cur.fetchall()
        for i in items: i['price'] = float(i['price'])
        o['items'] = items
    return jsonify(orders)

@app.route('/api/orders/<int:oid>', methods=['PUT'])
@admin_required
def update_order(oid):
    data = request.json
    cur  = db()
    cur.execute("UPDATE orders SET status=%s WHERE id=%s", (data['status'], oid))
    commit()
    return jsonify({'success': True})

# ════════════════════════════════════════════════════════════════════════════
#  DASHBOARD
# ════════════════════════════════════════════════════════════════════════════

@app.route('/api/dashboard')
@admin_required
def dashboard():
    cur = db()
    cur.execute("SELECT COUNT(*) as cnt, COALESCE(SUM(total),0) as rev FROM orders WHERE status='Delivered'")
    row = cur.fetchone(); completed = int(row['cnt']); revenue = float(row['rev'])

    cur.execute("SELECT COUNT(*) as cnt FROM orders WHERE status NOT IN ('Cancelled')")
    total_orders = int(cur.fetchone()['cnt'])

    cur.execute("SELECT COUNT(*) as cnt FROM orders WHERE status='Pending'")
    pending = int(cur.fetchone()['cnt'])

    cur.execute("SELECT COUNT(*) as total, SUM(available) as active FROM products")
    m = cur.fetchone(); total_prod = int(m['total'] or 0); active_prod = int(m['active'] or 0)

    cur.execute("""SELECT DATE(created_at) as day, SUM(total) as rev FROM orders
        WHERE status='Delivered' AND created_at >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
        GROUP BY DATE(created_at)""")
    rev_by_day = {str(r['day']): float(r['rev']) for r in cur.fetchall()}

    cur.execute("""SELECT oi.category, SUM(oi.quantity) as qty FROM order_items oi
        JOIN orders o ON o.id=oi.order_id WHERE o.status='Delivered' GROUP BY oi.category""")
    cat_data = {r['category']: int(r['qty']) for r in cur.fetchall()}

    cur.execute("""SELECT oi.name, oi.image, SUM(oi.quantity) as qty,
        SUM(oi.quantity*oi.price) as revenue, oi.category
        FROM order_items oi JOIN orders o ON o.id=oi.order_id
        WHERE o.status='Delivered'
        GROUP BY oi.name,oi.image,oi.category ORDER BY revenue DESC LIMIT 10""")
    top_products = cur.fetchall()
    for i in top_products: i['qty']=int(i['qty']); i['revenue']=float(i['revenue'])

    return jsonify({
        'revenue': revenue, 'completed': completed,
        'total_orders': total_orders, 'pending': pending,
        'total_prod': total_prod, 'active_prod': active_prod,
        'rev_by_day': rev_by_day, 'cat_data': cat_data,
        'top_products': top_products
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)

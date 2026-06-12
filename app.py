from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from pymongo import MongoClient, DESCENDING
from bson import ObjectId
from datetime import datetime, date, timedelta
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'shopquanao-secret-2024')

MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client[os.environ.get('DB_NAME', 'shopbanhang')]

customers_col = db['customers']
orders_col = db['orders']

_indexes_created = False

def ensure_indexes():
    global _indexes_created
    if _indexes_created:
        return
    try:
        customers_col.create_index([('phone', 1)])
        customers_col.create_index([('name', 'text'), ('phone', 'text'), ('address', 'text')])
        _indexes_created = True
    except Exception:
        pass


def fmt_currency(amount):
    try:
        return f"{int(amount or 0):,}đ"
    except (TypeError, ValueError):
        return "0đ"


app.jinja_env.filters['currency'] = fmt_currency


@app.route('/health')
def health():
    try:
        client.admin.command('ping')
        return jsonify({'status': 'ok', 'mongodb': 'connected', 'python': os.sys.version})
    except Exception as e:
        return jsonify({'status': 'error', 'mongodb': str(e)}), 500


def serialize(doc):
    if doc is None:
        return None
    doc['_id'] = str(doc['_id'])
    return doc


# ---------- Dashboard ----------
@app.route('/')
def index():
    ensure_indexes()
    today = date.today().isoformat()
    first_day_month = date.today().replace(day=1).isoformat()
    first_day_week = (date.today() - timedelta(days=date.today().weekday())).isoformat()

    pipeline_today = [
        {'$match': {'order_date': today}},
        {'$group': {'_id': None, 'total': {'$sum': '$total_amount'}, 'count': {'$sum': 1}}}
    ]
    pipeline_month = [
        {'$match': {'order_date': {'$gte': first_day_month}}},
        {'$group': {'_id': None, 'total': {'$sum': '$total_amount'}, 'count': {'$sum': 1}}}
    ]
    pipeline_week = [
        {'$match': {'order_date': {'$gte': first_day_week}}},
        {'$group': {'_id': None, 'count': {'$sum': 1}}}
    ]

    res_today = list(orders_col.aggregate(pipeline_today))
    res_month = list(orders_col.aggregate(pipeline_month))
    res_week = list(orders_col.aggregate(pipeline_week))

    stats = {
        'orders_today': res_today[0]['count'] if res_today else 0,
        'revenue_today': res_today[0]['total'] if res_today else 0,
        'orders_this_week': res_week[0]['count'] if res_week else 0,
        'orders_this_month': res_month[0]['count'] if res_month else 0,
        'revenue_this_month': res_month[0]['total'] if res_month else 0,
        'total_customers': customers_col.count_documents({}),
    }

    recent_orders = []
    for o in orders_col.find().sort('created_at', DESCENDING).limit(10):
        o['_id'] = str(o['_id'])
        cust = customers_col.find_one({'_id': ObjectId(o['customer_id'])})
        o['customer'] = cust
        recent_orders.append(o)

    return render_template('index.html', stats=stats, recent_orders=recent_orders, now=datetime.now())


# ---------- Orders ----------
@app.route('/orders')
def orders():
    search = request.args.get('search', '').strip()
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')

    match = {}
    if date_from:
        match.setdefault('order_date', {})['$gte'] = date_from
    if date_to:
        match.setdefault('order_date', {})['$lte'] = date_to

    # Search by customer name/phone/address
    customer_ids = None
    if search:
        found = list(customers_col.find({
            '$or': [
                {'name': {'$regex': search, '$options': 'i'}},
                {'phone': {'$regex': search, '$options': 'i'}},
                {'address': {'$regex': search, '$options': 'i'}},
            ]
        }, {'_id': 1}))
        customer_ids = [str(c['_id']) for c in found]
        match['customer_id'] = {'$in': customer_ids}

    result = []
    for o in orders_col.find(match).sort([('order_date', DESCENDING), ('created_at', DESCENDING)]):
        o['_id'] = str(o['_id'])
        cust = customers_col.find_one({'_id': ObjectId(o['customer_id'])})
        o['customer'] = cust
        result.append(o)

    return render_template('orders.html', orders=result, search=search,
                           date_from=date_from, date_to=date_to)


@app.route('/orders/new', methods=['GET'])
def new_order():
    return render_template('order_new.html', today=date.today().isoformat())


@app.route('/orders/create', methods=['POST'])
def create_order():
    data = request.get_json()

    customer_id = data.get('customer_id')
    if customer_id:
        # Update address if changed
        update = {}
        if data.get('customer_address'):
            update['address'] = data['customer_address']
        if data.get('customer_note'):
            update['note'] = data['customer_note']
        if update:
            customers_col.update_one({'_id': ObjectId(customer_id)}, {'$set': update})
    else:
        new_cust = {
            'name': data['customer_name'].strip(),
            'phone': data['customer_phone'].strip(),
            'address': data.get('customer_address', '').strip(),
            'note': data.get('customer_note', '').strip(),
            'created_at': datetime.utcnow(),
        }
        result = customers_col.insert_one(new_cust)
        customer_id = str(result.inserted_id)

    items = []
    total = 0
    for it in data.get('items', []):
        qty = int(it.get('quantity', 1))
        price = float(it.get('price', 0))
        items.append({
            'product_name': it['product_name'].strip(),
            'size': it.get('size', '').strip(),
            'color': it.get('color', '').strip(),
            'quantity': qty,
            'price': price,
        })
        total += qty * price

    order = {
        'customer_id': customer_id,
        'order_date': data['order_date'],
        'total_amount': total,
        'note': data.get('note', '').strip(),
        'status': data.get('status', 'completed'),
        'items': items,
        'created_at': datetime.utcnow(),
    }
    ins = orders_col.insert_one(order)
    return jsonify({'success': True, 'order_id': str(ins.inserted_id)})


@app.route('/orders/<order_id>')
def order_detail(order_id):
    order = orders_col.find_one({'_id': ObjectId(order_id)})
    if not order:
        flash('Không tìm thấy đơn hàng.', 'danger')
        return redirect(url_for('orders'))
    order['_id'] = str(order['_id'])
    customer = customers_col.find_one({'_id': ObjectId(order['customer_id'])})
    return render_template('order_detail.html', order=order, customer=customer)


@app.route('/orders/<order_id>/delete', methods=['POST'])
def delete_order(order_id):
    orders_col.delete_one({'_id': ObjectId(order_id)})
    flash('Đã xóa đơn hàng!', 'success')
    return redirect(url_for('orders'))


@app.route('/orders/<order_id>/edit', methods=['GET'])
def edit_order(order_id):
    order = orders_col.find_one({'_id': ObjectId(order_id)})
    if not order:
        flash('Không tìm thấy đơn hàng.', 'danger')
        return redirect(url_for('orders'))
    order['_id'] = str(order['_id'])
    customer = customers_col.find_one({'_id': ObjectId(order['customer_id'])})
    customer['_id'] = str(customer['_id'])
    return render_template('order_edit.html', order=order, customer=customer,
                           today=date.today().isoformat())


@app.route('/orders/<order_id>/update', methods=['POST'])
def update_order(order_id):
    data = request.get_json()

    update_cust = {}
    if data.get('customer_address'):
        update_cust['address'] = data['customer_address']
    if data.get('customer_note') is not None:
        update_cust['note'] = data['customer_note']
    if update_cust:
        customers_col.update_one({'_id': ObjectId(data['customer_id'])}, {'$set': update_cust})

    items = []
    total = 0
    for it in data.get('items', []):
        qty = int(it.get('quantity', 1))
        price = float(it.get('price', 0))
        items.append({
            'product_name': it['product_name'].strip(),
            'size': it.get('size', '').strip(),
            'color': it.get('color', '').strip(),
            'quantity': qty,
            'price': price,
        })
        total += qty * price

    orders_col.update_one({'_id': ObjectId(order_id)}, {'$set': {
        'order_date': data['order_date'],
        'note': data.get('note', '').strip(),
        'status': data.get('status', 'completed'),
        'items': items,
        'total_amount': total,
    }})
    return jsonify({'success': True, 'order_id': order_id})


# ---------- Customers ----------
@app.route('/customers')
def customers():
    search = request.args.get('search', '').strip()
    query = {}
    if search:
        query = {
            '$or': [
                {'name': {'$regex': search, '$options': 'i'}},
                {'phone': {'$regex': search, '$options': 'i'}},
                {'address': {'$regex': search, '$options': 'i'}},
            ]
        }
    custs = list(customers_col.find(query).sort('created_at', DESCENDING))
    for c in custs:
        c['_id'] = str(c['_id'])
        c['order_count'] = orders_col.count_documents({'customer_id': c['_id']})
        total_spent = list(orders_col.aggregate([
            {'$match': {'customer_id': c['_id']}},
            {'$group': {'_id': None, 'total': {'$sum': '$total_amount'}}}
        ]))
        c['total_spent'] = total_spent[0]['total'] if total_spent else 0
    return render_template('customers.html', customers=custs, search=search)


@app.route('/customers/<customer_id>')
def customer_detail(customer_id):
    customer = customers_col.find_one({'_id': ObjectId(customer_id)})
    if not customer:
        flash('Không tìm thấy khách hàng.', 'danger')
        return redirect(url_for('customers'))
    customer['_id'] = str(customer['_id'])
    cust_orders = list(orders_col.find({'customer_id': customer_id})
                       .sort('order_date', DESCENDING))
    for o in cust_orders:
        o['_id'] = str(o['_id'])
    return render_template('customer_detail.html', customer=customer, orders=cust_orders)


@app.route('/customers/<customer_id>/edit', methods=['POST'])
def edit_customer(customer_id):
    data = request.get_json()
    customers_col.update_one({'_id': ObjectId(customer_id)}, {'$set': {
        'name': data['name'].strip(),
        'phone': data['phone'].strip(),
        'address': data.get('address', '').strip(),
        'note': data.get('note', '').strip(),
    }})
    return jsonify({'success': True})


# ---------- API ----------
@app.route('/api/customers/search')
def api_search_customers():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    found = list(customers_col.find({
        '$or': [
            {'name': {'$regex': q, '$options': 'i'}},
            {'phone': {'$regex': q, '$options': 'i'}},
        ]
    }).limit(8))
    return jsonify([{
        'id': str(c['_id']),
        'name': c['name'],
        'phone': c['phone'],
        'address': c.get('address', ''),
        'note': c.get('note', ''),
    } for c in found])


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=os.environ.get('FLASK_ENV') == 'development', host='0.0.0.0', port=port)

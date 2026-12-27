import json, math, os, secrets, hashlib, time, uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from db import db

DATA = Path(__file__).resolve().parent.parent / 'data'
CITY_CENTERS = {
 'Bengaluru': (12.9716,77.5946), 'Mumbai': (19.0760,72.8777), 'Delhi': (28.6139,77.2090),
 'Hyderabad': (17.3850,78.4867), 'Chennai': (13.0827,80.2707), 'Pune': (18.5204,73.8567)
}
STATUSES = ['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED']

def seed():
    with db() as c:
        if c.execute('SELECT COUNT(*) n FROM restaurants').fetchone()['n']:
            return
        restaurants=json.loads((DATA/'restaurants.json').read_text())
        dishes=json.loads((DATA/'dishes.json').read_text())
        c.executemany('INSERT INTO restaurants VALUES (?,?,?,?,?,?,?,?,?,?,?)', [
          (r['id'],r['name'],r['city'],r['cuisine'],r['description'],r['lat'],r['lng'],r['rating'],r['open_hours'],int(r['is_open']),r['price_band']) for r in restaurants])
        c.executemany('INSERT INTO dishes VALUES (?,?,?,?,?,?,?,?,?,?)', [
          (d['id'],d['restaurant_id'],d['name'],d['veg_type'],int(d['jain_friendly']),d['spice_level'],json.dumps(d.get('allergens',[])),d['price'],d['prep_minutes'],d['rating']) for d in dishes])

def is_open_now(r):
    if not bool(r['is_open']): return False
    hours=r['open_hours'] or '00:00-23:59'
    try:
        start_s,end_s=hours.split('-',1)
        current=datetime.now(ZoneInfo('Asia/Kolkata'))
        now=current.hour*60+current.minute
        sh,sm=map(int,start_s.split(':')); eh,em=map(int,end_s.split(':'))
        start=sh*60+sm; end=eh*60+em
        return start<=now<end if start<end else (now>=start or now<end)
    except Exception:
        return bool(r['is_open'])

def haversine_km(a,b):
    lat1,lon1=a; lat2,lon2=b
    p=math.pi/180
    x=math.sin((lat2-lat1)*p/2)**2+math.cos(lat1*p)*math.cos(lat2*p)*math.sin((lon2-lon1)*p/2)**2
    return 6371*2*math.asin(math.sqrt(x))

def user_row(user_id):
    with db() as c: return c.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()

def profile_dict(u):
    return {'id':u['id'],'name':u['name'],'email':u['email'],'city':u['city'],'diet':u['diet'],
      'allergens':json.loads(u['allergens']),'budget':u['budget'],'address':u['address'],'lat':u['lat'],'lng':u['lng']}

def allowed_dish(d,u):
    allergens=set(json.loads(u['allergens']))
    if allergens.intersection(json.loads(d['allergens'])): return False
    diet=u['diet']
    if diet=='veg' and d['veg_type']!='veg': return False
    if diet=='jain' and (d['veg_type']!='veg' or not d['jain_friendly']): return False
    if diet=='eggetarian' and d['veg_type']=='nonveg': return False
    return True

def get_eta(r,d,u):
    origin=(u['lat'],u['lng']) if u['lat'] is not None and u['lng'] is not None else CITY_CENTERS.get(u['city'],CITY_CENTERS['Delhi'])
    distance=haversine_km(origin,(r['lat'],r['lng']))
    travel=max(5,math.ceil(distance/0.35)) # conservative urban average: 21 km/h
    return int(d['prep_minutes'])+travel

def search_restaurants(user_id, query='', cuisine=None, veg_only=False, max_price=None, min_rating=None, max_eta=None, limit=20):
    u=user_row(user_id)
    if not u: raise ValueError('Unknown user')
    # None, 0 or negative means use the user's saved budget.
    # Never interpret a missing model-generated price as ₹0.
    if max_price is None or int(max_price) <= 0:
     effective_max_price = int(u['budget'])
    else:
     effective_max_price = min(int(max_price), int(u['budget']))
    with db() as c:
        rows=c.execute('SELECT * FROM restaurants WHERE city=? AND is_open=1',(u['city'],)).fetchall()
        out=[]
        for r in rows:
            if not is_open_now(r): continue
            if cuisine and cuisine.lower() not in r['cuisine'].lower(): continue
            if query and query.lower() not in (r['name']+' '+r['cuisine']).lower(): continue
            if min_rating and r['rating']<min_rating: continue
            ds=c.execute('SELECT * FROM dishes WHERE restaurant_id=?',(r['id'],)).fetchall()
            valid=[d for d in ds if allowed_dish(d,u) and (not veg_only or d['veg_type']=='veg') and (d['price']<=effective_max_price)]
            if not valid: continue
            min_eta=min(get_eta(r,d,u) for d in valid)
            if max_eta is not None and min_eta>max_eta: continue
            out.append({'id':r['id'],'name':r['name'],'city':r['city'],'cuisine':r['cuisine'],'rating':r['rating'],
              'open':True,'min_price':min(d['price'] for d in valid),'min_eta_minutes':min_eta,
              'safe_dish_count':len(valid)})
        return sorted(out,key=lambda x:(x['min_eta_minutes'],-x['rating']))[:max(1,min(limit,50))]

def get_menu(user_id, restaurant_id):
    u=user_row(user_id)
    with db() as c:
        r=c.execute('SELECT * FROM restaurants WHERE id=?',(restaurant_id,)).fetchone()
        if not r: raise ValueError('Restaurant not found')
        dishes=c.execute('SELECT * FROM dishes WHERE restaurant_id=?',(restaurant_id,)).fetchall()
        return {'restaurant':{'id':r['id'],'name':r['name'],'city':r['city'],'cuisine':r['cuisine'],'rating':r['rating'],'is_open':is_open_now(r),'lat':r['lat'],'lng':r['lng']},
          'dishes':[{'id':d['id'],'name':d['name'],'veg_type':d['veg_type'],'jain_friendly':bool(d['jain_friendly']),
           'spice_level':d['spice_level'],'allergens':json.loads(d['allergens']),'price':d['price'],'prep_minutes':d['prep_minutes'],
           'rating':d['rating'],'safe_for_profile':allowed_dish(d,u)} for d in dishes]}

def ensure_cart(user_id):
    with db() as c:
        row=c.execute('SELECT id FROM carts WHERE user_id=?',(user_id,)).fetchone()
        if row: return row['id']
        cid=str(uuid.uuid4()); c.execute('INSERT INTO carts(id,user_id) VALUES(?,?)',(cid,user_id)); return cid

def _cart_data_conn(c,user_id):
    u=c.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: raise ValueError('Unknown user')
    cart_row=c.execute('SELECT id FROM carts WHERE user_id=?',(user_id,)).fetchone()
    if cart_row: cid=cart_row['id']
    else:
        cid=str(uuid.uuid4()); c.execute('INSERT INTO carts(id,user_id) VALUES(?,?)',(cid,user_id))
    rows=c.execute('''SELECT ci.dish_id,ci.restaurant_id,ci.quantity,d.name,d.price,d.veg_type,d.allergens,d.jain_friendly,d.prep_minutes,r.name restaurant_name,r.is_open,r.open_hours,r.lat,r.lng
          FROM cart_items ci JOIN dishes d ON d.id=ci.dish_id JOIN restaurants r ON r.id=ci.restaurant_id WHERE ci.cart_id=?''',(cid,)).fetchall()
    items=[]; total=0; eta=0
    for x in rows:
        d=dict(x)
        if not allowed_dish(d,u): raise ValueError('Cart contains an item that violates the current diet or allergen profile')
        if not is_open_now({'is_open':d['is_open'],'open_hours':d['open_hours']}): raise ValueError(f"{d['restaurant_name']} is closed and cannot accept orders")
        line=d['price']*d['quantity']; total+=line
        eta=max(eta,get_eta({'lat':d['lat'],'lng':d['lng']},{'prep_minutes':d['prep_minutes']},u))
        items.append({'dish_id':d['dish_id'],'restaurant_id':d['restaurant_id'],'restaurant':d['restaurant_name'],
          'name':d['name'],'quantity':d['quantity'],'unit_price':d['price'],'line_total':line})
    return {'cart_id':cid,'items':items,'subtotal':total,'delivery_fee':0,'total':total,'eta_minutes':eta}

def cart_data(user_id):
    with db() as c: return _cart_data_conn(c,user_id)

def add_to_cart(user_id,dish_id,quantity=1):
    if quantity<1 or quantity>50: raise ValueError('Quantity must be between 1 and 50')
    u=user_row(user_id); cid=ensure_cart(user_id)
    with db() as c:
        d=c.execute('SELECT * FROM dishes WHERE id=?',(dish_id,)).fetchone()
        if not d: raise ValueError('Dish not found')
        r=c.execute('SELECT * FROM restaurants WHERE id=?',(d['restaurant_id'],)).fetchone()
        if not is_open_now(r): raise ValueError('Restaurant is closed and cannot accept orders')
        if r['city']!=u['city']: raise ValueError('Restaurant is outside your delivery city')
        if not allowed_dish(d,u): raise ValueError('BLOCKED: dish violates your diet or allergen profile')
        existing=c.execute('SELECT quantity FROM cart_items WHERE cart_id=? AND dish_id=?',(cid,dish_id)).fetchone()
        if existing: c.execute('UPDATE cart_items SET quantity=? WHERE cart_id=? AND dish_id=?',(existing['quantity']+quantity,cid,dish_id))
        else: c.execute('INSERT INTO cart_items(cart_id,dish_id,restaurant_id,quantity) VALUES(?,?,?,?)',(cid,dish_id,d['restaurant_id'],quantity))
    return cart_data(user_id)

def remove_from_cart(user_id,dish_id,quantity=None):
    cid=ensure_cart(user_id)
    with db() as c:
        row=c.execute('SELECT quantity FROM cart_items WHERE cart_id=? AND dish_id=?',(cid,dish_id)).fetchone()
        if not row: return cart_data(user_id)
        if quantity and quantity<row['quantity']: c.execute('UPDATE cart_items SET quantity=quantity-? WHERE cart_id=? AND dish_id=?',(quantity,cid,dish_id))
        else: c.execute('DELETE FROM cart_items WHERE cart_id=? AND dish_id=?',(cid,dish_id))
    return cart_data(user_id)

def _cart_hash(cart,u):
    snapshot={'cart':cart,'delivery_address':u['address'],'city':u['city'],'lat':u['lat'],'lng':u['lng']}
    return hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest()

def preview_order(user_id, high_value_ack=False):
    cart=cart_data(user_id)
    if not cart['items']: raise ValueError('Your cart is empty')
    if cart['total']>2000 and not high_value_ack: raise ValueError('TOTAL_OVER_2000: explicit second approval is required before previewing this order')
    u=user_row(user_id)
    if not u['address']: raise ValueError('Please add a delivery address before ordering')
    cid=secrets.token_urlsafe(24); expires=time.time()+300
    with db() as c: c.execute('INSERT INTO confirmations(id,user_id,cart_hash,total,expires_at,high_value_approved) VALUES(?,?,?,?,?,?)',(cid,user_id,_cart_hash(cart,u),cart['total'],expires,int(high_value_ack)))
    return {'confirmation_id':cid,'expires_in_seconds':300,'total':cart['total'],'eta_minutes':cart['eta_minutes'],
      'delivery_address':u['address'],'items':cart['items'],'requires_explicit_confirmation':True}

def place_order(user_id,confirmation_id):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        u=c.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()
        if not u: raise ValueError('Unknown user')
        cart=_cart_data_conn(c,user_id)
        conf=c.execute('SELECT * FROM confirmations WHERE id=? AND user_id=?',(confirmation_id,user_id)).fetchone()
        if not conf: raise ValueError('Invalid confirmation ID for this user')
        if conf['used']: raise ValueError('Confirmation ID has already been used')
        if conf['expires_at']<time.time(): raise ValueError('Confirmation ID has expired; preview the cart again')
        if conf['cart_hash']!=_cart_hash(cart,u) or conf['total']!=cart['total']: raise ValueError('Cart changed after preview; generate a new confirmation')
        if cart['total']>2000 and not conf['high_value_approved']: raise ValueError('Orders above ₹2,000 require a second explicit approval')
        if not u['address']: raise ValueError('Please add a delivery address before ordering')
        oid='TWG-'+secrets.token_hex(4).upper(); now=time.time()
        updated=c.execute('UPDATE confirmations SET used=1 WHERE id=? AND user_id=? AND used=0 AND expires_at>?',(confirmation_id,user_id,now))
        if updated.rowcount!=1: raise ValueError('Confirmation ID is no longer valid')
        c.execute('INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?)',(oid,user_id,'PLACED',cart['total'],u['address'],json.dumps(cart['items']),cart['eta_minutes'],now,now))
        c.execute('DELETE FROM cart_items WHERE cart_id=?',(cart['cart_id'],))
    return track_order(user_id,oid)

def track_order(user_id,order_id):
    with db() as c:
        o=c.execute('SELECT * FROM orders WHERE id=? AND user_id=?',(order_id,user_id)).fetchone()
        if not o: raise ValueError('Order not found for this user')
        return {'order_id':o['id'],'status':o['status'],'total':o['total'],'address':o['address'],
          'items':json.loads(o['items_json']),'eta_minutes':o['eta_minutes'],'created_at':o['created_at']}

def cancel_order(user_id,order_id):
    with db() as c:
        o=c.execute('SELECT * FROM orders WHERE id=? AND user_id=?',(order_id,user_id)).fetchone()
        if not o: raise ValueError('Order not found for this user')
        if o['status'] not in ('PLACED','ACCEPTED'): raise ValueError('This order can no longer be cancelled')
        c.execute("UPDATE orders SET status='CANCELLED',updated_at=? WHERE id=?",(time.time(),order_id))
    return track_order(user_id,order_id)

def advance_orders():
    with db() as c:
        rows=c.execute("SELECT id,status,created_at,updated_at FROM orders WHERE status NOT IN ('DELIVERED','CANCELLED')").fetchall()
        now=time.time()
        for o in rows:
            elapsed=now-o['created_at']
            idx=min(4,int(elapsed//12))
            c.execute('UPDATE orders SET status=?,updated_at=? WHERE id=?',(STATUSES[idx],now,o['id']))

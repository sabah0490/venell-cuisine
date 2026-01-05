import os
import json
from flask import Flask, render_template, request, redirect, url_for
import firebase_admin
from firebase_admin import credentials, firestore
from werkzeug.utils import secure_filename  # FIX 1: Missing Import

app = Flask(__name__)

# --- CONFIGURATION ---
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# Ensure the upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# --- PRODUCTION DATABASE CONNECTION ---
if not firebase_admin._apps:
    # Option A: Local Development (Uses file)
    if os.path.exists('firebase_key.json'):
        cred = credentials.Certificate('firebase_key.json')
    
    # Option B: Production (Uses Environment Variable)
    else:
        # On Render, go to Dashboard -> Environment -> Add Environment Variable
        # Key: FIREBASE_KEY | Value: (Paste your entire JSON content here)
        fb_key = os.environ.get('FIREBASE_KEY')
        if fb_key:
            key_dict = json.loads(fb_key)
            cred = credentials.Certificate(key_dict)
        else:
            raise ValueError("No Firebase Key found. Add FIREBASE_KEY to Render Environment Variables.")
            
    firebase_admin.initialize_app(cred)

db = firestore.client()

# --- ROUTES ---

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/daily')
def daily_menu():
    menu_ref = db.collection('menu_items')
    query = menu_ref.where('available_today', '==', True).stream()
    
    daily_items = []
    for doc in query:
        item = doc.to_dict()
        item['id'] = doc.id
        daily_items.append(item)

    return render_template('daily.html', menu=daily_items)

@app.route('/catering')
def catering():
    return render_template('catering.html')

# --- ADMIN SECTION ---

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST':
        name = request.form['name']
        desc = request.form['description']
        category = request.form['category']
        
        image_url = "" 
        
        if 'image_file' in request.files:
            file = request.files['image_file']
            if file.filename != '':
                filename = secure_filename(file.filename)
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                image_url = url_for('static', filename='uploads/' + filename)

        variant_names = request.form.getlist('variant_name[]')
        variant_prices = request.form.getlist('variant_price[]')
        
        variants = []
        for v_name, v_price in zip(variant_names, variant_prices):
            if v_name and v_price:
                variants.append({
                    'name': v_name,
                    'price': float(v_price)
                })

        new_item = {
            'name': name,
            'description': desc,
            'image_url': image_url,
            'category': category,
            'variants': variants,
            'available_today': False
        }
        
        db.collection('menu_items').add(new_item)
        return redirect(url_for('admin'))

    docs = db.collection('menu_items').stream()
    items = []
    for doc in docs:
        item = doc.to_dict()
        item['id'] = doc.id
        items.append(item)

    return render_template('admin.html', items=items)

@app.route('/toggle_status/<item_id>')
def toggle_status(item_id):
    ref = db.collection('menu_items').document(item_id)
    doc = ref.get()
    if doc.exists:
        current = doc.to_dict().get('available_today', False)
        ref.update({'available_today': not current})
    return redirect(url_for('admin'))

@app.route('/delete_item/<item_id>')
def delete_item(item_id):
    db.collection('menu_items').document(item_id).delete()
    return redirect(url_for('admin'))

if __name__ == '__main__':
    # Use environment port for Render compatibility
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)




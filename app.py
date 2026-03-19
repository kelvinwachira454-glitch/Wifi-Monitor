# app.py
from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///wifi_monitor.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Database Models
class NetworkDevice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    device_type = db.Column(db.String(50), nullable=False)  # 'router', 'fat', 'closure'
    ip_address = db.Column(db.String(15))
    status = db.Column(db.String(20), default='active')
    parent_id = db.Column(db.Integer, db.ForeignKey('network_device.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship for tree structure
    children = db.relationship('NetworkDevice', backref=db.backref('parent', remote_side=[id]))

# Create tables
with app.app_context():
    db.create_all()

def is_valid_connection(child_type, parent_type):
    """Validate if connection between device types is allowed"""
    valid_connections = {
        'router': ['fat', 'closure'],  # Router can connect from FAT or Closure
        'fat': ['fat', 'closure', 'router'],  # FAT can connect from FAT, Closure, or Router
        'closure': ['closure', 'fat', 'router']  # Closure can connect from Closure, FAT, or Router
    }
    
    if parent_type is None:  # Root device (no parent)
        return child_type == 'router'  # Only router can be root
    
    return parent_type in valid_connections.get(child_type, [])

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/devices', methods=['GET'])
def get_devices():
    devices = NetworkDevice.query.all()
    return jsonify([{
        'id': d.id,
        'name': d.name,
        'type': d.device_type,
        'ip': d.ip_address,
        'status': d.status,
        'parent_id': d.parent_id
    } for d in devices])

@app.route('/api/device', methods=['POST'])
def add_device():
    data = request.json
    
    # Get parent device type if parent_id is provided
    parent_type = None
    if data.get('parent_id'):
        parent = NetworkDevice.query.get(data['parent_id'])
        if parent:
            parent_type = parent.device_type
    
    # Validate connection
    if not is_valid_connection(data['device_type'], parent_type):
        return jsonify({
            'success': False, 
            'error': f'Invalid connection: {data["device_type"]} cannot connect to {parent_type or "root"}'
        }), 400
    
    new_device = NetworkDevice(
        name=data['name'],
        device_type=data['device_type'],
        ip_address=data.get('ip_address'),
        parent_id=data.get('parent_id')
    )
    db.session.add(new_device)
    db.session.commit()
    return jsonify({'success': True, 'id': new_device.id})

@app.route('/api/device/<int:device_id>', methods=['DELETE'])
def delete_device(device_id):
    device = NetworkDevice.query.get_or_404(device_id)
    db.session.delete(device)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/device/<int:device_id>/status', methods=['PUT'])
def update_status(device_id):
    device = NetworkDevice.query.get_or_404(device_id)
    data = request.json
    device.status = data['status']
    db.session.commit()
    return jsonify({'success': True})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
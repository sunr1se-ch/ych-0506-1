import os
import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
CORS(app)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
REEFS_CSV = os.path.join(DATA_DIR, 'reefs.csv')
SAMPLES_CSV = os.path.join(DATA_DIR, 'samples.csv')

def load_reefs():
    return pd.read_csv(REEFS_CSV)

def load_samples():
    df = pd.read_csv(SAMPLES_CSV)
    df['sampled_at'] = pd.to_datetime(df['sampled_at'])
    return df

def calculate_settlement_rate(reef_samples):
    reef_samples = reef_samples.sort_values('sampled_at').copy()
    reef_samples['prev_turbidity'] = reef_samples['turbidity_ntu'].shift(1)
    reef_samples['prev_date'] = reef_samples['sampled_at'].shift(1)
    reef_samples['delta_ntu'] = reef_samples['prev_turbidity'] - reef_samples['turbidity_ntu']
    reef_samples['days_diff'] = (reef_samples['sampled_at'] - reef_samples['prev_date']).dt.total_seconds() / 86400
    reef_samples['ntu_per_day'] = reef_samples.apply(
        lambda row: row['delta_ntu'] / row['days_diff'] 
        if pd.notna(row['delta_ntu']) and row['delta_ntu'] > 0 and row['days_diff'] > 0 
        else 0,
        axis=1
    )
    return reef_samples

@app.route('/api/reefs', methods=['GET'])
def get_reefs():
    reefs_df = load_reefs()
    samples_df = load_samples()
    
    reefs_data = []
    for _, reef in reefs_df.iterrows():
        reef_samples = samples_df[samples_df['reef_id'] == reef['id']]
        if len(reef_samples) >= 2:
            reef_samples = calculate_settlement_rate(reef_samples)
            avg_settlement = reef_samples['ntu_per_day'].mean()
        else:
            avg_settlement = 0
        
        reefs_data.append({
            'id': reef['id'],
            'lat': reef['lat'],
            'lon': reef['lon'],
            'area_ha': reef['area_ha'],
            'avg_settlement_rate': round(avg_settlement, 4),
            'sample_count': len(reef_samples)
        })
    
    return jsonify(reefs_data)

@app.route('/api/reefs/<reef_id>/series', methods=['GET'])
def get_reef_series(reef_id):
    reefs_df = load_reefs()
    if reef_id not in reefs_df['id'].values:
        return jsonify({'error': 'Reef not found'}), 404
    
    reef = reefs_df[reefs_df['id'] == reef_id].iloc[0]
    samples_df = load_samples()
    reef_samples = samples_df[samples_df['reef_id'] == reef_id].copy()
    
    if len(reef_samples) == 0:
        return jsonify({
            'reef_id': reef_id,
            'lat': reef['lat'],
            'lon': reef['lon'],
            'area_ha': reef['area_ha'],
            'series': [],
            'avg_settlement_rate': 0
        })
    
    reef_samples = calculate_settlement_rate(reef_samples)
    
    series = []
    for _, row in reef_samples.iterrows():
        item = {
            'sampled_at': row['sampled_at'].strftime('%Y-%m-%d'),
            'turbidity_ntu': row['turbidity_ntu'],
            'salinity_psu': row['salinity_psu']
        }
        if pd.notna(row['ntu_per_day']):
            item['ntu_per_day'] = round(row['ntu_per_day'], 4)
        series.append(item)
    
    avg_settlement = reef_samples['ntu_per_day'].mean()
    
    return jsonify({
        'reef_id': reef_id,
        'lat': reef['lat'],
        'lon': reef['lon'],
        'area_ha': reef['area_ha'],
        'series': series,
        'avg_settlement_rate': round(avg_settlement, 4)
    })

@app.route('/api/import/samples', methods=['POST'])
def import_samples():
    try:
        data = request.get_json(silent=True)
        
        if data is None:
            return jsonify({'error': 'Invalid JSON format in request body'}), 400
        
        if isinstance(data, dict):
            data = [data]
        
        if not isinstance(data, list):
            return jsonify({'error': 'Invalid data format, expected list or object'}), 400
        
        reefs_df = load_reefs()
        valid_reef_ids = set(reefs_df['id'].values)
        
        new_samples = []
        for item in data:
            required_fields = ['reef_id', 'sampled_at', 'turbidity_ntu', 'salinity_psu']
            for field in required_fields:
                if field not in item:
                    return jsonify({'error': f'Missing required field: {field}'}), 400
            
            if item['reef_id'] not in valid_reef_ids:
                return jsonify({'error': f"Invalid reef_id: {item['reef_id']}. Must be one of: {sorted(valid_reef_ids)}"}), 400
            
            try:
                datetime.strptime(item['sampled_at'], '%Y-%m-%d')
            except ValueError:
                return jsonify({'error': 'Invalid date format, expected YYYY-MM-DD'}), 400
            
            try:
                float(item['turbidity_ntu'])
                float(item['salinity_psu'])
            except (ValueError, TypeError):
                return jsonify({'error': 'turbidity_ntu and salinity_psu must be numbers'}), 400
            
            new_samples.append({
                'reef_id': item['reef_id'],
                'sampled_at': item['sampled_at'],
                'turbidity_ntu': float(item['turbidity_ntu']),
                'salinity_psu': float(item['salinity_psu'])
            })
        
        new_df = pd.DataFrame(new_samples)
        
        if os.path.exists(SAMPLES_CSV):
            existing_df = pd.read_csv(SAMPLES_CSV)
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)
        else:
            combined_df = new_df
        
        combined_df.to_csv(SAMPLES_CSV, index=False)
        
        return jsonify({
            'message': 'Samples imported successfully',
            'imported_count': len(new_samples)
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)

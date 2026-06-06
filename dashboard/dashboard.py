import os
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output, State, callback
from datetime import datetime, date
from io import StringIO

app = Dash(__name__)
server = app.server

API_BASE_URL = os.environ.get('API_BASE_URL', 'http://localhost:5000')

def fetch_reefs():
    try:
        response = requests.get(f'{API_BASE_URL}/api/reefs', timeout=10)
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"Error fetching reefs: {e}")
    return []

def fetch_reef_series(reef_id):
    try:
        response = requests.get(f'{API_BASE_URL}/api/reefs/{reef_id}/series', timeout=10)
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"Error fetching reef series for {reef_id}: {e}")
    return None

def get_all_series_data(selected_reefs, start_date, end_date):
    all_data = []
    for reef_id in selected_reefs:
        series_data = fetch_reef_series(reef_id)
        if series_data and 'series' in series_data:
            for item in series_data['series']:
                sample_date = datetime.strptime(item['sampled_at'], '%Y-%m-%d').date()
                if start_date <= sample_date <= end_date:
                    all_data.append({
                        'reef_id': reef_id,
                        'sampled_at': item['sampled_at'],
                        'turbidity_ntu': item['turbidity_ntu'],
                        'salinity_psu': item['salinity_psu'],
                        'ntu_per_day': item.get('ntu_per_day', 0),
                        'lat': series_data.get('lat'),
                        'lon': series_data.get('lon'),
                        'area_ha': series_data.get('area_ha')
                    })
    return pd.DataFrame(all_data)

app.layout = html.Div([
    html.H1('牡蛎礁区浊度沉降效率对比仪表板', style={'textAlign': 'center', 'marginBottom': '30px'}),
    
    html.Div([
        html.Div([
            html.Label('选择礁区：', style={'fontWeight': 'bold'}),
            dcc.Dropdown(
                id='reef-selector',
                options=[],
                value=[],
                multi=True,
                placeholder='请选择礁区...',
                style={'width': '100%'}
            )
        ], style={'width': '48%', 'display': 'inline-block', 'padding': '10px'}),
        
        html.Div([
            html.Label('时间范围：', style={'fontWeight': 'bold'}),
            dcc.DatePickerRange(
                id='date-range',
                display_format='YYYY-MM-DD',
                style={'width': '100%'}
            )
        ], style={'width': '48%', 'display': 'inline-block', 'padding': '10px', 'float': 'right'})
    ], style={'marginBottom': '20px', 'backgroundColor': '#f8f9fa', 'padding': '20px', 'borderRadius': '10px'}),
    
    html.Div([
        html.Button('导出筛选数据 CSV', id='export-btn', n_clicks=0, 
                   style={'backgroundColor': '#007bff', 'color': 'white', 'padding': '10px 20px', 
                          'border': 'none', 'borderRadius': '5px', 'cursor': 'pointer'}),
        dcc.Download(id='download-dataframe-csv'),
    ], style={'marginBottom': '20px'}),
    
    html.Div([
        html.H3('各礁区平均沉降率对比', style={'textAlign': 'center'}),
        dcc.Graph(id='bar-chart')
    ], style={'marginBottom': '30px'}),
    
    html.Div([
        html.H3('礁区地理位置分布', style={'textAlign': 'center'}),
        dcc.Graph(id='map-chart')
    ], style={'marginBottom': '30px'}),
    
    html.Div([
        html.H3('浊度时间序列变化', style={'textAlign': 'center'}),
        dcc.Graph(id='time-series-chart')
    ]),
    
    dcc.Interval(
        id='interval-component',
        interval=60000,
        n_intervals=0
    )
], style={'maxWidth': '1400px', 'margin': '0 auto', 'padding': '20px'})

@callback(
    Output('reef-selector', 'options'),
    Output('date-range', 'min_date_allowed'),
    Output('date-range', 'max_date_allowed'),
    Output('date-range', 'start_date'),
    Output('date-range', 'end_date'),
    Input('interval-component', 'n_intervals'),
    State('date-range', 'start_date'),
    State('date-range', 'end_date'),
    prevent_initial_call=False
)
def update_reef_options(n, current_start, current_end):
    reefs = fetch_reefs()
    options = [{'label': f"{r['id']} (面积: {r['area_ha']} ha)", 'value': r['id']} for r in reefs]
    
    all_dates = []
    for reef in reefs:
        series_data = fetch_reef_series(reef['id'])
        if series_data and 'series' in series_data:
            for item in series_data['series']:
                all_dates.append(datetime.strptime(item['sampled_at'], '%Y-%m-%d').date())
    
    if all_dates:
        min_date = min(all_dates)
        max_date = max(all_dates)
    else:
        min_date = date(2024, 1, 1)
        max_date = date(2024, 12, 31)
    
    if n == 0 or current_start is None or current_end is None:
        return options, min_date, max_date, min_date, max_date
    else:
        return options, min_date, max_date, current_start, current_end

@callback(
    Output('bar-chart', 'figure'),
    Input('reef-selector', 'value'),
    Input('date-range', 'start_date'),
    Input('date-range', 'end_date')
)
def update_bar_chart(selected_reefs, start_date, end_date):
    if not selected_reefs:
        reefs = fetch_reefs()
        selected_reefs = [r['id'] for r in reefs]
    
    if not selected_reefs:
        return go.Figure().update_layout(title='暂无礁区数据')
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    df = get_all_series_data(selected_reefs, start, end)
    
    if df.empty:
        return go.Figure().update_layout(title='所选时间范围内无数据')
    
    avg_settlement = df.groupby('reef_id')['ntu_per_day'].mean().reset_index()
    avg_settlement.columns = ['reef_id', 'avg_ntu_per_day']
    avg_settlement = avg_settlement.sort_values('avg_ntu_per_day', ascending=False)
    
    fig = px.bar(avg_settlement, x='reef_id', y='avg_ntu_per_day',
                 labels={'reef_id': '礁区ID', 'avg_ntu_per_day': '平均沉降率 (NTU/天)'},
                 title='各礁区平均沉降率对比',
                 color='avg_ntu_per_day',
                 color_continuous_scale='Viridis',
                 text_auto='.3f')
    
    fig.update_traces(textposition='outside')
    fig.update_layout(showlegend=False)
    
    return fig

@callback(
    Output('map-chart', 'figure'),
    Input('reef-selector', 'value'),
    Input('date-range', 'start_date'),
    Input('date-range', 'end_date')
)
def update_map_chart(selected_reefs, start_date, end_date):
    reefs = fetch_reefs()
    
    if not selected_reefs:
        selected_reefs = [r['id'] for r in reefs]
    
    reefs_df = pd.DataFrame(reefs)
    reefs_df = reefs_df[reefs_df['id'].isin(selected_reefs)]
    
    if reefs_df.empty:
        return go.Figure().update_layout(title='请选择礁区')
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    avg_rates = []
    for reef_id in selected_reefs:
        df = get_all_series_data([reef_id], start, end)
        if not df.empty:
            avg_rate = df['ntu_per_day'].mean()
        else:
            avg_rate = 0
        avg_rates.append(avg_rate)
    
    reefs_df['avg_settlement_rate'] = avg_rates
    
    fig = px.scatter_mapbox(reefs_df, lat='lat', lon='lon',
                            size='area_ha',
                            color='avg_settlement_rate',
                            hover_name='id',
                            hover_data={'area_ha': True, 'avg_settlement_rate': ':.3f'},
                            labels={'area_ha': '面积 (ha)', 'avg_settlement_rate': '平均沉降率 (NTU/天)'},
                            title='礁区地理位置分布（点大小=面积，颜色=沉降率）',
                            color_continuous_scale='Viridis',
                            size_max=30,
                            zoom=8,
                            mapbox_style='open-street-map')
    
    return fig

@callback(
    Output('time-series-chart', 'figure'),
    Input('reef-selector', 'value'),
    Input('date-range', 'start_date'),
    Input('date-range', 'end_date')
)
def update_time_series(selected_reefs, start_date, end_date):
    if not selected_reefs:
        reefs = fetch_reefs()
        selected_reefs = [r['id'] for r in reefs]
    
    if not selected_reefs:
        return go.Figure().update_layout(title='暂无礁区数据')
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    df = get_all_series_data(selected_reefs, start, end)
    
    if df.empty:
        return go.Figure().update_layout(title='所选时间范围内无数据')
    
    fig = px.line(df, x='sampled_at', y='turbidity_ntu', color='reef_id',
                  labels={'sampled_at': '采样日期', 'turbidity_ntu': '浊度 (NTU)', 'reef_id': '礁区ID'},
                  title='浊度时间序列变化',
                  markers=True)
    
    fig.update_layout(hovermode='x unified')
    
    return fig

@callback(
    Output('download-dataframe-csv', 'data'),
    Input('export-btn', 'n_clicks'),
    State('reef-selector', 'value'),
    State('date-range', 'start_date'),
    State('date-range', 'end_date'),
    prevent_initial_call=True
)
def export_csv(n_clicks, selected_reefs, start_date, end_date):
    if not selected_reefs:
        reefs = fetch_reefs()
        selected_reefs = [r['id'] for r in reefs]
    
    if not selected_reefs:
        return None
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    df = get_all_series_data(selected_reefs, start, end)
    
    if df.empty:
        return None
    
    export_df = df[['reef_id', 'sampled_at', 'turbidity_ntu', 'salinity_psu', 'ntu_per_day', 'lat', 'lon', 'area_ha']]
    export_df.columns = ['礁区ID', '采样日期', '浊度(NTU)', '盐度(PSU)', '沉降率(NTU/天)', '纬度', '经度', '面积(ha)']
    
    return dcc.send_data_frame(export_df.to_csv, f"reef_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv", index=False, encoding='utf-8-sig')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8050, debug=True)

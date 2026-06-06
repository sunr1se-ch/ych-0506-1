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

API_BASE_URL = os.environ.get('API_BASE_URL', 'http://localhost:5001')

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

def calculate_effective_settlement_median(df, reef_id):
    reef_df = df[df['reef_id'] == reef_id]
    positive_settlement = reef_df[reef_df['ntu_per_day'] > 0]['ntu_per_day']
    if len(positive_settlement) == 0:
        return None
    return positive_settlement.median()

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
    
    dcc.Store(id='focused-reef', data=None),
    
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
    Output('focused-reef', 'data'),
    Input('bar-chart', 'clickData'),
    State('focused-reef', 'data'),
    State('reef-selector', 'value'),
    prevent_initial_call=True
)
def handle_bar_click(click_data, current_focus, selected_reefs):
    if click_data is None or 'points' not in click_data or len(click_data['points']) == 0:
        return None
    
    clicked_reef = click_data['points'][0].get('x')
    
    if not clicked_reef:
        return None
    
    effective_selected = selected_reefs if selected_reefs else [r['id'] for r in fetch_reefs()]
    if clicked_reef not in effective_selected:
        return current_focus
    
    if current_focus == clicked_reef:
        return None
    else:
        return clicked_reef

@callback(
    Output('bar-chart', 'figure'),
    Input('reef-selector', 'value'),
    Input('date-range', 'start_date'),
    Input('date-range', 'end_date'),
    Input('focused-reef', 'data')
)
def update_bar_chart(selected_reefs, start_date, end_date, focused_reef):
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
    
    colors = avg_settlement['avg_ntu_per_day'].tolist()
    opacities = [1.0 if (focused_reef is None or r == focused_reef) else 0.3 for r in avg_settlement['reef_id']]
    
    text_values = []
    for _, row in avg_settlement.iterrows():
        reef_id = row['reef_id']
        if focused_reef and reef_id == focused_reef:
            median_val = calculate_effective_settlement_median(df, reef_id)
            if median_val is not None:
                text_values.append(f"{row['avg_ntu_per_day']:.3f}<br>中位数: {median_val:.3f}")
            else:
                text_values.append(f"{row['avg_ntu_per_day']:.3f}<br>中位数: —")
        else:
            text_values.append(f"{row['avg_ntu_per_day']:.3f}")
    
    fig = go.Figure(data=[
        go.Bar(
            x=avg_settlement['reef_id'],
            y=avg_settlement['avg_ntu_per_day'],
            marker=dict(
                color=colors,
                colorscale='Viridis',
                opacity=opacities
            ),
            text=text_values,
            textposition='outside',
            hovertemplate='礁区ID: %{x}<br>平均沉降率: %{y:.3f} NTU/天<extra></extra>'
        )
    ])
    
    fig.update_layout(
        title='各礁区平均沉降率对比' + (f'（聚焦: {focused_reef}）' if focused_reef else ''),
        xaxis_title='礁区ID',
        yaxis_title='平均沉降率 (NTU/天)',
        showlegend=False
    )
    
    if focused_reef:
        fig.add_annotation(
            x=focused_reef,
            y=max(avg_settlement['avg_ntu_per_day']) * 1.1,
            text='▲ 聚焦中',
            showarrow=False,
            font=dict(color='red', size=14, weight='bold')
        )
    
    return fig

@callback(
    Output('map-chart', 'figure'),
    Input('reef-selector', 'value'),
    Input('date-range', 'start_date'),
    Input('date-range', 'end_date'),
    Input('focused-reef', 'data')
)
def update_map_chart(selected_reefs, start_date, end_date, focused_reef):
    reefs = fetch_reefs()
    
    if not reefs:
        return go.Figure().update_layout(title='暂无礁区数据')
    
    if not selected_reefs:
        selected_reefs = [r['id'] for r in reefs]
    
    reefs_df = pd.DataFrame(reefs)
    reefs_df = reefs_df[reefs_df['id'].isin(selected_reefs)]
    
    if reefs_df.empty:
        return go.Figure().update_layout(title='请选择礁区')
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    avg_rates = []
    opacities = []
    sizes = []
    for reef_id in selected_reefs:
        df = get_all_series_data([reef_id], start, end)
        if not df.empty:
            avg_rate = df['ntu_per_day'].mean()
        else:
            avg_rate = 0
        avg_rates.append(avg_rate)
        
        reef_info = reefs_df[reefs_df['id'] == reef_id].iloc[0]
        base_size = reef_info['area_ha']
        
        if focused_reef:
            if reef_id == focused_reef:
                opacities.append(1.0)
                sizes.append(base_size * 2.5)
            else:
                opacities.append(0.3)
                sizes.append(base_size)
        else:
            opacities.append(1.0)
            sizes.append(base_size)
    
    reefs_df['avg_settlement_rate'] = avg_rates
    reefs_df['opacity'] = opacities
    reefs_df['display_size'] = sizes
    
    fig = go.Figure()
    
    for _, row in reefs_df.iterrows():
        is_focused = focused_reef and row['id'] == focused_reef
        fig.add_trace(go.Scattermapbox(
            lat=[row['lat']],
            lon=[row['lon']],
            mode='markers',
            marker=go.scattermapbox.Marker(
                size=row['display_size'],
                color=row['avg_settlement_rate'],
                colorscale='Viridis',
                showscale=True,
                opacity=row['opacity'],
                cmin=min(avg_rates),
                cmax=max(avg_rates) if avg_rates else 1
            ),
            text=f"礁区ID: {row['id']}<br>面积: {row['area_ha']} ha<br>平均沉降率: {row['avg_settlement_rate']:.3f} NTU/天",
            hoverinfo='text',
            name=row['id'],
            showlegend=False
        ))
    
    zoom_level = 8
    center_lat = reefs_df['lat'].mean()
    center_lon = reefs_df['lon'].mean()
    
    if focused_reef and focused_reef in reefs_df['id'].values:
        focused_row = reefs_df[reefs_df['id'] == focused_reef].iloc[0]
        zoom_level = 12
        center_lat = focused_row['lat']
        center_lon = focused_row['lon']
    
    fig.update_layout(
        title='礁区地理位置分布（点大小=面积，颜色=沉降率）' + (f'（聚焦: {focused_reef}）' if focused_reef else ''),
        mapbox=dict(
            style='open-street-map',
            zoom=zoom_level,
            center=dict(lat=center_lat, lon=center_lon)
        ),
        coloraxis=dict(
            colorscale='Viridis',
            cmin=min(avg_rates),
            cmax=max(avg_rates) if avg_rates else 1,
            colorbar=dict(title='平均沉降率 (NTU/天)')
        ),
        margin=dict(l=0, r=0, t=40, b=0)
    )
    
    return fig

@callback(
    Output('time-series-chart', 'figure'),
    Input('reef-selector', 'value'),
    Input('date-range', 'start_date'),
    Input('date-range', 'end_date'),
    Input('focused-reef', 'data')
)
def update_time_series(selected_reefs, start_date, end_date, focused_reef):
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
    
    fig = go.Figure()
    
    color_palette = px.colors.qualitative.Plotly
    reef_colors = {reef_id: color_palette[i % len(color_palette)] 
                   for i, reef_id in enumerate(selected_reefs)}
    
    for reef_id in selected_reefs:
        reef_df = df[df['reef_id'] == reef_id].sort_values('sampled_at')
        
        if reef_df.empty:
            continue
        
        is_focused = focused_reef and reef_id == focused_reef
        is_non_focused_selected = focused_reef and reef_id != focused_reef
        
        if is_focused:
            line_style = dict(width=3)
            opacity = 1.0
            marker_size = 8
        elif is_non_focused_selected:
            line_style = dict(width=2, dash='dash')
            opacity = 0.4
            marker_size = 6
        else:
            line_style = dict(width=2)
            opacity = 1.0
            marker_size = 6
        
        fig.add_trace(go.Scatter(
            x=reef_df['sampled_at'],
            y=reef_df['turbidity_ntu'],
            mode='lines+markers',
            name=reef_id + (' (聚焦)' if is_focused else ''),
            line=dict(color=reef_colors[reef_id], **line_style),
            marker=dict(color=reef_colors[reef_id], size=marker_size, opacity=opacity),
            opacity=opacity,
            hovertemplate=f'礁区: {reef_id}<br>日期: %{{x}}<br>浊度: %{{y:.2f}} NTU<extra></extra>'
        ))
    
    fig.update_layout(
        title='浊度时间序列变化' + (f'（聚焦: {focused_reef}）' if focused_reef else ''),
        xaxis_title='采样日期',
        yaxis_title='浊度 (NTU)',
        hovermode='x unified',
        legend_title='礁区ID'
    )
    
    return fig

@callback(
    Output('download-dataframe-csv', 'data'),
    Input('export-btn', 'n_clicks'),
    State('reef-selector', 'value'),
    State('date-range', 'start_date'),
    State('date-range', 'end_date'),
    State('focused-reef', 'data'),
    prevent_initial_call=True
)
def export_csv(n_clicks, selected_reefs, start_date, end_date, focused_reef):
    if not selected_reefs:
        reefs = fetch_reefs()
        selected_reefs = [r['id'] for r in reefs]
    
    if not selected_reefs:
        return None
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    export_reefs = [focused_reef] if focused_reef else selected_reefs
    
    df = get_all_series_data(export_reefs, start, end)
    
    if df.empty:
        return None
    
    export_df = df[['reef_id', 'sampled_at', 'turbidity_ntu', 'salinity_psu', 'ntu_per_day', 'lat', 'lon', 'area_ha']]
    export_df.columns = ['礁区ID', '采样日期', '浊度(NTU)', '盐度(PSU)', '沉降率(NTU/天)', '纬度', '经度', '面积(ha)']
    
    if focused_reef:
        filename = f"reef_data_{focused_reef}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    else:
        filename = f"reef_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return dcc.send_data_frame(export_df.to_csv, filename, index=False, encoding='utf-8-sig')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8051, debug=True)

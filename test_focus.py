import os
import sys
import requests
import pandas as pd
from datetime import datetime

API_BASE_URL = 'http://localhost:5001'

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

print("=" * 60)
print("测试图表交叉聚焦功能")
print("=" * 60)

# 测试1: 获取礁区列表
print("\n1. 测试获取礁区列表...")
reefs = fetch_reefs()
print(f"   获取到 {len(reefs)} 个礁区")
for r in reefs:
    print(f"   - {r['id']}: 面积 {r['area_ha']} ha, 平均沉降率 {r['avg_settlement_rate']}")

# 测试2: 获取时间范围内的数据
print("\n2. 测试获取时间序列数据...")
selected_reefs = [r['id'] for r in reefs]
start_date = datetime.strptime('2024-01-15', '%Y-%m-%d').date()
end_date = datetime.strptime('2024-02-26', '%Y-%m-%d').date()

df = get_all_series_data(selected_reefs, start_date, end_date)
print(f"   获取到 {len(df)} 条记录")
print(f"   数据列: {list(df.columns)}")

# 测试3: 计算有效沉降率中位数
print("\n3. 测试计算有效沉降率中位数...")
for reef_id in selected_reefs:
    median = calculate_effective_settlement_median(df, reef_id)
    print(f"   {reef_id}: 中位数 = {median if median is not None else '—'}")

# 测试4: 测试柱状图聚焦逻辑
print("\n4. 测试柱状图聚焦逻辑...")
focused_reef = 'R001'
avg_settlement = df.groupby('reef_id')['ntu_per_day'].mean().reset_index()
avg_settlement.columns = ['reef_id', 'avg_ntu_per_day']
avg_settlement = avg_settlement.sort_values('avg_ntu_per_day', ascending=False)

opacities = [1.0 if (focused_reef is None or r == focused_reef) else 0.3 for r in avg_settlement['reef_id']]
print(f"   聚焦礁区: {focused_reef}")
for i, (_, row) in enumerate(avg_settlement.iterrows()):
    print(f"   {row['reef_id']}: 平均沉降率 {row['avg_ntu_per_day']:.3f}, 透明度 {opacities[i]}")

# 测试5: 测试聚焦点击逻辑
print("\n5. 测试聚焦点击逻辑...")
test_cases = [
    ('R001', None, 'R001'),      # 点击R001，当前无聚焦 -> 聚焦R001
    ('R001', 'R001', None),      # 再次点击R001 -> 取消聚焦
    ('R002', 'R001', 'R002'),    # 点击R002，当前聚焦R001 -> 切换到R002
    ('INVALID', 'R001', 'R001'), # 点击不在列表中的礁区 -> 保持原聚焦
]

for clicked, current, expected in test_cases:
    effective_selected = selected_reefs
    result = None
    if clicked in effective_selected:
        if current == clicked:
            result = None
        else:
            result = clicked
    else:
        result = current
    
    status = "OK" if result == expected else "FAIL"
    print(f"   [{status}] 点击{clicked}, 当前{current} -> 预期{expected}, 实际{result}")

# 测试6: CSV导出文件名
print("\n6. 测试CSV导出文件名...")
now = datetime.now().strftime('%Y%m%d_%H%M%S')
normal_filename = f"reef_data_{now}.csv"
focused_filename = f"reef_data_{focused_reef}_{now}.csv"
print(f"   普通导出: {normal_filename}")
print(f"   聚焦导出: {focused_filename}")

print("\n" + "=" * 60)
print("所有测试完成!")
print("=" * 60)

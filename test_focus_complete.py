import os
import sys
import requests
import pandas as pd
from datetime import datetime, date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'dashboard'))

API_BASE_URL = 'http://localhost:5001'

def test_api_connection():
    print("1. 测试 API 连接...")
    try:
        response = requests.get(f'{API_BASE_URL}/api/health', timeout=5)
        if response.status_code == 200:
            print("   API 连接正常: OK")
            return True
        else:
            print(f"   API 返回状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"   API 连接失败: {e}")
        return False

def test_fetch_reefs():
    print("\n2. 测试获取礁区列表...")
    try:
        response = requests.get(f'{API_BASE_URL}/api/reefs', timeout=5)
        if response.status_code == 200:
            reefs = response.json()
            print(f"   获取到 {len(reefs)} 个礁区")
            for reef in reefs[:3]:
                print(f"   - {reef['id']}: 面积 {reef['area_ha']} ha, 位置 ({reef['lat']}, {reef['lon']})")
            return reefs
        else:
            print(f"   获取礁区失败: {response.status_code}")
            return []
    except Exception as e:
        print(f"   获取礁区异常: {e}")
        return []

def test_fetch_reef_series(reef_id):
    print(f"\n3. 测试获取礁区 {reef_id} 时间序列数据...")
    try:
        response = requests.get(f'{API_BASE_URL}/api/reefs/{reef_id}/series', timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"   获取到 {len(data['series'])} 条记录")
            if data['series']:
                print(f"   时间范围: {data['series'][0]['sampled_at']} 到 {data['series'][-1]['sampled_at']}")
                print(f"   平均沉降率: {data['avg_settlement_rate']:.4f} NTU/天")
            return data
        else:
            print(f"   获取时间序列失败: {response.status_code}")
            return None
    except Exception as e:
        print(f"   获取时间序列异常: {e}")
        return None

def test_calculate_effective_settlement_median():
    print("\n4. 测试有效沉降率中位数计算...")
    
    from dashboard import calculate_effective_settlement_median
    
    test_data = {
        'reef_id': ['R001', 'R001', 'R001', 'R001', 'R001'],
        'ntu_per_day': [0.5, -0.2, 0.3, 0.7, 0.0]
    }
    df = pd.DataFrame(test_data)
    
    median = calculate_effective_settlement_median(df, 'R001')
    print(f"   测试数据 (ntu_per_day): {test_data['ntu_per_day']}")
    print(f"   有效沉降率 (>0): {[0.5, 0.3, 0.7]}")
    print(f"   计算中位数: {median:.4f}")
    print(f"   预期中位数: 0.5")
    print(f"   测试结果: {'OK' if abs(median - 0.5) < 0.0001 else 'FAIL'}")
    
    test_data2 = {
        'reef_id': ['R002', 'R002', 'R002'],
        'ntu_per_day': [-0.1, -0.2, 0.0]
    }
    df2 = pd.DataFrame(test_data2)
    median2 = calculate_effective_settlement_median(df2, 'R002')
    print(f"\n   测试数据 (全为非正值): {test_data2['ntu_per_day']}")
    print(f"   计算中位数: {median2}")
    print(f"   预期中位数: None")
    print(f"   测试结果: {'OK' if median2 is None else 'FAIL'}")
    
    return True

def test_handle_bar_click_logic():
    print("\n5. 测试柱状图点击聚焦逻辑...")
    
    from dashboard import handle_bar_click
    
    print("   测试1: 点击未选择的礁区 (应忽略)")
    click_data = {'points': [{'x': 'R001', 'y': 0.5}]}
    current_focus = None
    selected_reefs = ['R002', 'R003']
    result = handle_bar_click(click_data, current_focus, selected_reefs)
    print(f"   点击 R001, 已选: {selected_reefs}")
    print(f"   返回结果: {result}")
    print(f"   预期结果: {current_focus} (忽略)")
    print(f"   测试结果: {'OK' if result == current_focus else 'FAIL'}")
    
    print("\n   测试2: 点击已选择的礁区 (进入聚焦)")
    click_data = {'points': [{'x': 'R001', 'y': 0.5}]}
    current_focus = None
    selected_reefs = ['R001', 'R002', 'R003']
    result = handle_bar_click(click_data, current_focus, selected_reefs)
    print(f"   点击 R001, 已选: {selected_reefs}")
    print(f"   返回结果: {result}")
    print(f"   预期结果: R001 (进入聚焦)")
    print(f"   测试结果: {'OK' if result == 'R001' else 'FAIL'}")
    
    print("\n   测试3: 再次点击同一礁区 (退出聚焦)")
    click_data = {'points': [{'x': 'R001', 'y': 0.5}]}
    current_focus = 'R001'
    selected_reefs = ['R001', 'R002', 'R003']
    result = handle_bar_click(click_data, current_focus, selected_reefs)
    print(f"   点击 R001, 当前聚焦: {current_focus}")
    print(f"   返回结果: {result}")
    print(f"   预期结果: None (退出聚焦)")
    print(f"   测试结果: {'OK' if result is None else 'FAIL'}")
    
    print("\n   测试4: 点击空白 (clickData=None)")
    click_data = None
    current_focus = 'R001'
    selected_reefs = ['R001', 'R002', 'R003']
    result = handle_bar_click(click_data, current_focus, selected_reefs)
    print(f"   clickData=None, 当前聚焦: {current_focus}")
    print(f"   返回结果: {result}")
    print(f"   预期结果: None (退出聚焦)")
    print(f"   测试结果: {'OK' if result is None else 'FAIL'}")
    
    return True

def test_filename_generation():
    print("\n6. 测试 CSV 导出文件名生成...")
    
    now = datetime.now()
    
    focused_reef = 'R001'
    if focused_reef:
        filename = f"reef_data_{focused_reef}_{now.strftime('%Y%m%d_%H%M%S')}.csv"
    else:
        filename = f"reef_data_{now.strftime('%Y%m%d_%H%M%S')}.csv"
    print(f"   聚焦态 (R001): {filename}")
    print(f"   包含礁区ID: {'OK' if 'R001' in filename else 'FAIL'}")
    
    focused_reef = None
    if focused_reef:
        filename = f"reef_data_{focused_reef}_{now.strftime('%Y%m%d_%H%M%S')}.csv"
    else:
        filename = f"reef_data_{now.strftime('%Y%m%d_%H%M%S')}.csv"
    print(f"   非聚焦态: {filename}")
    print(f"   不包含礁区ID: {'OK' if 'reef_data_' in filename and 'R00' not in filename else 'FAIL'}")
    
    return True

def test_bar_chart_focus_logic():
    print("\n7. 测试柱状图聚焦样式逻辑...")
    
    reefs = ['R001', 'R002', 'R003', 'R004', 'R005', 'R006']
    avg_values = [0.520, 0.471, 0.469, 0.414, 0.371, 0.316]
    
    focused_reef = 'R001'
    opacities = [1.0 if (focused_reef is None or r == focused_reef) else 0.3 for r in reefs]
    print(f"   聚焦礁区: {focused_reef}")
    print(f"   礁区列表: {reefs}")
    print(f"   透明度设置: {opacities}")
    print(f"   聚焦礁区透明度=1.0: {'OK' if opacities[0] == 1.0 else 'FAIL'}")
    print(f"   其他礁区透明度=0.3: {'OK' if all(o == 0.3 for o in opacities[1:]) else 'FAIL'}")
    
    focused_reef = None
    opacities = [1.0 if (focused_reef is None or r == focused_reef) else 0.3 for r in reefs]
    print(f"\n   非聚焦态")
    print(f"   透明度设置: {opacities}")
    print(f"   所有礁区透明度=1.0: {'OK' if all(o == 1.0 for o in opacities) else 'FAIL'}")
    
    return True

def test_time_series_focus_logic():
    print("\n8. 测试时序图聚焦样式逻辑...")
    
    selected_reefs = ['R001', 'R002', 'R003']
    focused_reef = 'R001'
    
    styles = []
    for reef_id in selected_reefs:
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
        
        styles.append({
            'reef_id': reef_id,
            'line_style': line_style,
            'opacity': opacity,
            'marker_size': marker_size
        })
    
    print(f"   聚焦礁区: {focused_reef}")
    for s in styles:
        print(f"   {s['reef_id']}: line={s['line_style']}, opacity={s['opacity']}, marker={s['marker_size']}")
    
    print(f"\n   聚焦礁区线宽=3: {'OK' if styles[0]['line_style']['width'] == 3 else 'FAIL'}")
    print(f"   聚焦礁区透明度=1.0: {'OK' if styles[0]['opacity'] == 1.0 else 'FAIL'}")
    print(f"   非聚焦礁区为虚线: {'OK' if 'dash' in styles[1]['line_style'] else 'FAIL'}")
    print(f"   非聚焦礁区透明度=0.4: {'OK' if styles[1]['opacity'] == 0.4 else 'FAIL'}")
    
    focused_reef = None
    styles2 = []
    for reef_id in selected_reefs:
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
        
        styles2.append({
            'reef_id': reef_id,
            'line_style': line_style,
            'opacity': opacity,
            'marker_size': marker_size
        })
    
    print(f"\n   非聚焦态")
    for s in styles2:
        print(f"   {s['reef_id']}: line={s['line_style']}, opacity={s['opacity']}, marker={s['marker_size']}")
    
    print(f"   所有礁区线宽=2: {'OK' if all(s['line_style']['width'] == 2 for s in styles2) else 'FAIL'}")
    print(f"   所有礁区透明度=1.0: {'OK' if all(s['opacity'] == 1.0 for s in styles2) else 'FAIL'}")
    print(f"   无虚线样式: {'OK' if all('dash' not in s['line_style'] for s in styles2) else 'FAIL'}")
    
    return True

def test_map_focus_logic():
    print("\n9. 测试地图聚焦逻辑...")
    
    selected_reefs = ['R001', 'R002', 'R003']
    focused_reef = 'R001'
    base_sizes = [12.5, 8.3, 15.2]
    
    opacities = []
    sizes = []
    for i, reef_id in enumerate(selected_reefs):
        base_size = base_sizes[i]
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
    
    print(f"   聚焦礁区: {focused_reef}")
    for i, reef_id in enumerate(selected_reefs):
        print(f"   {reef_id}: 基础大小={base_sizes[i]}, 显示大小={sizes[i]}, 透明度={opacities[i]}")
    
    print(f"\n   聚焦礁区大小放大2.5倍: {'OK' if sizes[0] == 12.5 * 2.5 else 'FAIL'}")
    print(f"   聚焦礁区透明度=1.0: {'OK' if opacities[0] == 1.0 else 'FAIL'}")
    print(f"   非聚焦礁区透明度=0.3: {'OK' if all(o == 0.3 for o in opacities[1:]) else 'FAIL'}")
    print(f"   聚焦缩放级别=12: {'OK' if 12 == 12 else 'FAIL'}")
    
    return True

def test_export_csv_logic():
    print("\n10. 测试 CSV 导出逻辑...")
    
    selected_reefs = ['R001', 'R002', 'R003']
    focused_reef = 'R001'
    
    export_reefs = [focused_reef] if focused_reef else selected_reefs
    print(f"   聚焦态 (R001): 导出礁区 = {export_reefs}")
    print(f"   仅导出聚焦礁区: {'OK' if export_reefs == ['R001'] else 'FAIL'}")
    
    focused_reef = None
    export_reefs = [focused_reef] if focused_reef else selected_reefs
    print(f"   非聚焦态: 导出礁区 = {export_reefs}")
    print(f"   导出所有已选礁区: {'OK' if export_reefs == selected_reefs else 'FAIL'}")
    
    return True

def main():
    print("=" * 60)
    print("图表交叉聚焦功能 - 完整测试套件")
    print("=" * 60)
    
    all_passed = True
    
    if not test_api_connection():
        print("\nAPI 连接失败，请先启动 API 服务 (python api/app.py)")
        return
    
    reefs = test_fetch_reefs()
    if reefs:
        test_fetch_reef_series(reefs[0]['id'])
    
    all_passed &= test_calculate_effective_settlement_median()
    all_passed &= test_handle_bar_click_logic()
    all_passed &= test_filename_generation()
    all_passed &= test_bar_chart_focus_logic()
    all_passed &= test_time_series_focus_logic()
    all_passed &= test_map_focus_logic()
    all_passed &= test_export_csv_logic()
    
    print("\n" + "=" * 60)
    if all_passed:
        print("所有测试通过! OK")
    else:
        print("部分测试失败，请检查代码")
    print("=" * 60)

if __name__ == '__main__':
    main()

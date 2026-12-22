"""Deterministic, inspectable fusion of upstream features. No raw video inference."""
from datetime import datetime
from pathlib import Path
import json
import math

MC = json.loads((Path(__file__).parent / 'samples/MC-001.json').read_text('utf-8'))
MODEL = 'feature-rules/1.0'
MODES = {'mmwave': '毫米波雷达', 'vision': '视觉', 'inertial': '惯性'}
SCENES = {'sleep': '安稳入睡', 'awake': '清醒活动', 'climb': '床栏翻爬',
          'knee': '单膝抬高', 'blocked': '画面遮挡', 'conflict': '信号冲突'}


def number(n, lo, hi, name):
    if type(n) not in (int, float) or not lo <= n <= hi or not math.isfinite(n):
        raise ValueError(f'{name} 需在 {lo} 到 {hi} 之间')
    return n


def timestamp(s):
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None and 2000 <= dt.year < 2100:
            return dt.timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    raise ValueError('时间需为带时区的 ISO 8601 格式（2000—2099 年）')


def scenario(name):
    if name not in SCENES:
        raise ValueError('未知场景')
    f = json.loads(json.dumps(MC['input']))
    if name in ('sleep', 'awake', 'knee', 'conflict'):
        f['mmwave'].update(vertical_velocity_mps=0.01, body_height_change_m=0.01)
    if name in ('sleep', 'awake', 'knee'):
        f['inertial'].update(posture_change='still', vertical_accel_peak_g=0.02)
    if name in ('sleep', 'awake'):
        f['vision'].update(knee_above_rail=False, torso_verticality=0.12)
    if name == 'sleep':
        f['subject']['activity_state'] = 'asleep'
    if name == 'blocked':
        f['context']['visual_occlusion_ratio'] = 0.92
    return f


def analyze(f):
    if not isinstance(f, dict):
        raise ValueError('需要一个特征对象')
    t = timestamp(f.get('timestamp'))
    for key in ('subject', 'context', 'environment', *MODES):
        if not isinstance(f.get(key, {}), dict):
            raise ValueError(f'{key} 应为对象')
    if f.get('subject', {}).get('activity_state', 'unknown') not in ('awake', 'asleep', 'unknown'):
        raise ValueError('activity_state 应为 awake、asleep 或 unknown')
    env = f.get('environment', {})
    for item, bounds in [('temperature', (-50, 80)), ('humidity', (0, 100))]:
        if item in env:
            number(env[item], *bounds, item)
    occ = number(f.get('context', {}).get('visual_occlusion_ratio', 0), 0, 1, '遮挡比例')
    evidence, issues, detail = [], [], {}
    score = conf = 0.
    weights = {'mmwave': (0.40, 0.55), 'vision': (0.35, 0.30), 'inertial': (0.16, 0.15)}
    for key, label in MODES.items():
        x = f.get(key)
        if not x:
            issues.append(label + '缺失')
            continue
        confidence = number(x.get('confidence'), 0, 1, label + '置信度')
        offset = abs(timestamp(x.get('timestamp', f['timestamp'])) - t)
        if offset > .5:
            issues.append(label + '时间偏差超过 500 ms，未参与融合')
            continue
        if key == 'mmwave':
            v = number(x.get('vertical_velocity_mps'), -20, 20, '上升速度')
            h = number(x.get('body_height_change_m'), -5, 5, '高度差')
            if type(x.get('target_detected')) is not bool:
                raise ValueError('target_detected 应为布尔值')
            if not x['target_detected']:
                issues.append('雷达未检测到目标')
                continue
            signal = v >= .2 and h >= .15
            msg = '重心明显上移' if signal else '未见明显上移'
            summary = f'垂直速度 {v:g} m/s · 高度变化 {h:g} m'
        elif key == 'vision':
            if any(type(x.get(k)) is not bool for k in ('child_detected', 'crib_rail_detected', 'knee_above_rail')):
                raise ValueError('视觉检测标志应为布尔值')
            if not x['child_detected'] or not x['crib_rail_detected']:
                issues.append('视觉未定位儿童或床栏')
                continue
            signal = x['knee_above_rail']
            msg = '膝部越过床栏线' if signal else '未见膝部越线'
            summary = f'画面遮挡 {occ:.0%}'
            if occ >= .5:
                issues.append('视觉遮挡过多，已降低视觉权重')
                confidence *= 1 - occ
        else:
            g = number(x.get('vertical_accel_peak_g'), 0, 50, '加速度峰值')
            if not isinstance(x.get('posture_change'), str):
                raise ValueError('需要姿态变化描述')
            signal = g >= .12 and x['posture_change'] == 'upright_climb'
            msg = '出现攀爬动作' if signal else '未见攀爬动作'
            summary = f'纵向加速度峰值 {g:g} g'
        valid = confidence >= .55
        detail[key] = dict(label=label, positive=signal, valid=valid, message=msg,
                           summary=summary, confidence=round(confidence, 3))
        if not valid:
            issues.append(label + '可信度不足')
            continue
        conf += weights[key][1] * confidence
        if signal:
            score += weights[key][0]
            evidence.append(label + ' · ' + msg)

    if not detail and not any(f.get(key) for key in MODES):
        raise ValueError('请提供至少一类传感器特征')
    high = score >= .74  # requires both radar ascent AND reliable visual crossing
    level = 'high' if high else 'medium' if score else 'observe' if issues else 'normal'
    if level == 'medium' and 'vision' in detail and 'mmwave' in detail:
        if detail['vision']['positive'] != detail['mmwave']['positive']:
            issues.append('视觉和雷达结论不一致')
    kind = 'crib_climbing' if high else 'climb_suspected' if score else 'sensor_check' if issues else 'normal'
    title = {'high': '床栏翻爬风险', 'medium': '疑似攀爬动作', 'observe': '感知信号异常',
             'normal': '未触发风险规则'}[level]
    return dict(model_version=MODEL, event_type=kind, title=title, risk_level=level,
                risk_score=round(score, 2), confidence=round(conf, 2), evidence=evidence,
                details=detail, issues=issues, status='requires_human_confirmation' if level != 'normal' else 'normal',
                recommended_actions=['请成人立即到床边查看宝宝，确认周围环境。', '现场处理后继续观察 15 秒，再确认处理结果。'] if level != 'normal' else [],
                companion_action=dict(enabled=high, mode='voice_soothing', message='宝宝，安抚兔在这里陪你。'),
                disclaimer='仅用于原型测试，不替代成人现场看护或医疗判断。')

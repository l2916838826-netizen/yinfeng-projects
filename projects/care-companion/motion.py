"""Validate event summaries from the local pose tracker. No frames or joint arrays."""
from fusion import number

RULES = {
    # Event type, display name, severity, minimum continuous duration (milliseconds)
    'fall': ('possible_fall', '疑似跌倒', 'high', 400),
    'climb': ('crib_climbing', '疑似翻爬床栏', 'high', 500),
    'zone': ('danger_zone', '进入标记区域', 'high', 550),
    'mouth': ('hand_to_mouth', '手持续靠近口部', 'medium', 1600),
    'lost': ('tracking_lost', '姿态跟踪中断', 'observe', 3000)
}
PARTS = {'hip': '髋部', 'wrist': '手腕', 'ankle': '脚踝'}
REASONS = {'absent': '未见人体', 'multiple': '多人入镜', 'occluded': '躯干关键点缺失'}


def choice(value, values):
    if not isinstance(value, str) or value not in values:
        raise ValueError('未知的动作或数据来源')
    return value


def motion_event(data, demo):
    source = choice(data.get('source'), ('camera','file','sample') if demo else ('camera','file'))
    kind = choice(data.get('kind'), RULES)
    event_type, title, level, minimum = RULES[kind]
    duration = number(data.get('duration_ms'), minimum, 86400000, '连续时长')
    count = number(data.get('frames'), 3, 2000000, '帧数')
    quality = number(data.get('visibility'), 0 if kind=='lost' else .55, 1, '关键点可见度')
    if type(duration) is not int or type(count) is not int:
        raise ValueError('时长和帧数必须是整数')
    metrics = data.get('metrics')
    if not isinstance(metrics, dict):
        raise ValueError('缺少动作证据')
    kept = {}

    def read(name, lo, hi):
        value = number(metrics.get(name), lo, hi, name)
        kept[name] = value
        return value

    if kind == 'fall':
        drop = read('drop',.85,20)
        angle = read('tilt',58,123)
        read('hip_drop',.16,20)
        elapsed = read('transition_ms',180,1150)
        evidence = [f'{elapsed} ms 内肩部下降约 {drop:.2f} 倍躯干长度',f'髋部同步下移，躯干偏离竖直方向 {angle:g}°']
    elif kind == 'climb':
        line = read('line',.05,.95)
        lift = read('lift',.38,20)
        rise = read('rise',.22,20)
        evidence = [f'膝部从下向上越过画面 {line:.0%} 处的床栏线',
                    f'抬膝 {lift:.2f} 倍躯干长度，髋部上移 {rise:.2f} 倍']
    elif kind == 'zone':
        part = kept['part'] = choice(metrics.get('part'), PARTS)
        zone = metrics.get('zone')
        if not isinstance(zone,dict):
            raise ValueError('缺少区域坐标')
        box = kept['zone'] = {k:number(zone.get(k),0,1,k) for k in ('left','right','top','bottom')}
        if box['right']-box['left'] < .04 or box['bottom']-box['top'] < .04:
            raise ValueError('标记区域过小')
        evidence = [f'{PARTS[part]}位于标记区域内', '依据画面中的二维位置判断，无法估计物体的实际距离']
    elif kind == 'mouth':
        distance = read('distance',0,.235)
        evidence = [f'手部与口部距离约为躯干长度的 {distance:.0%}', '请查看手中物品，动作本身无法证明误食']
    else:
        reason = kept['reason'] = choice(metrics.get('reason'),REASONS)
        evidence = [REASONS[reason], '无法可靠判断动作，请查看现场并检查机位']
    frame = dict(source=source, kind=kind, duration_ms=duration, frames=count,
                 visibility=quality, metrics=kept)
    if source != 'camera':
        frame['position_ms'] = number(data.get('position_ms'),0,604800000,'播放位置')
    result = dict(event_type=event_type, title=title, risk_level=level,
                  model_version=('synthetic' if source=='sample' else 'Pose Landmarker Lite')+' · motion/1.0',
                  source=source, evidence=evidence, status='requires_human_confirmation' if source=='camera' else 'review',
                  recommended_actions=['请成人立即到场查看，确认情况后再记录结果。'] if source=='camera'
                  else ['来自轨迹演示或本地视频回放，请核对识别结果。'],
                  companion_action=dict(enabled=False), issues=[],
                  disclaimer='姿态规则仅供测试，可能漏报或误报，不能替代成人现场看护。')
    return frame, result

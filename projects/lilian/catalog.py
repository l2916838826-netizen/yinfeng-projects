"""动作、器械与替换条件。仅按主训练部位累计组数。"""
from dataclasses import dataclass

MACHINE = '固定器械'
CABLE = '绳索'
FREE = ['徒手', '哑铃', '直杆杠铃', '曲杆', '壶铃']
GEAR = [MACHINE, CABLE] + FREE
GROUPS = ['胸部', '背部', '腿部', '臀部', '肩部', '肱二头肌', '肱三头肌']
LIMITS = ['深蹲', '俯身', '过顶推举', '弯举']
PARTS = ['直杆握把', '绳索握把', '低位滑轮', '高位滑轮', '双侧把手', '训练凳']
SPLITS = ['按推荐练', '全身 A / B / C', '推拉腿三分化', '上下肢二分化']
POWER = '力量举'
LIFTS = ('back', 'bench', 'dead')
GOALS = ['增肌增重', '力量提升', '日常健身', POWER]
FOCUS = ['全身均衡', '上肢优先', '下肢优先']
DAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

EQUIP = {
    'S01': ('直杆杠铃', '深蹲架与杠铃', '确认安全杆高度、杠铃片与保护条件'),
    'S02': ('直杆杠铃', '卧推架与杠铃', '确认保护杆、卧推凳与保护条件'),
    'S03': ('直杆杠铃', '硬拉台与杠铃', '确认地面稳定、杆端净空与杠铃片固定'),
    'E01': ('徒手', '自身体重', '留出活动空间'),
    'E02': ('哑铃', '哑铃', '两侧重量一致，留出活动空间'),
    'E03': ('曲杆', 'EZ 曲杆杠铃（含杠铃片）', '可控空杆，杆端净空'),
    'E04': ('直杆杠铃', '直杆杠铃（含杠铃片）', '确认杠铃片固定，杆端净空'),
    'E05': ('壶铃', '壶铃', '手柄干燥，活动范围内无遮挡'),
    'E12': (CABLE, '龙门架（可调滑轮绳索）', '核对滑轮位置与可用负荷'),
    'E20': (MACHINE, '坐姿推胸机', '调节座高，让握把对齐胸部'),
    'E21': (MACHINE, '坐姿划船机', '调整胸垫，双脚踩稳'),
    'E22': (MACHINE, '坐姿腿举机', '调节靠背与限位，脚掌贴稳踏板'),
    'E23': (MACHINE, '坐姿推肩机', '调节座高，让手柄接近肩部'),
    'E24': (MACHINE, '高位下拉机', '调节压腿垫，确认握把固定'),
    'E25': (MACHINE, '腿屈伸机', '膝部对齐转轴，滚垫位于小腿下方'),
    'E26': (MACHINE, '坐姿臂屈伸机', '调整座椅，双手握住两侧把手'),
    'E40': (MACHINE, '二头肌弯举机', '调节座椅，上臂贴住托垫，肘对齐转轴'),
}


@dataclass(frozen=True)
class Move:
    id: str
    name: str
    group: str
    code: str
    pose: str
    cue: str
    parts: tuple = ()
    avoid: tuple = ()

    @property
    def gear(self):
        return EQUIP[self.code][0]

    @property
    def device(self):
        return EQUIP[self.code][1]

    @property
    def setup(self):
        return '、'.join((EQUIP[self.code][2],) + self.parts)

    @property
    def load(self):
        return {'徒手': '额外负重', '哑铃': '单只哑铃', '直杆杠铃': '杠铃含杆总重',
                '曲杆': '杠铃含杆总重', '壶铃': '壶铃重量'}.get(self.gear, '器械阻力')

    @property
    def note(self):
        return NOTES[self.pose]


NOTES = {
    'dead': '保持杠铃靠近身体，避免靠后仰完成锁定。',
    'bench': '上背部保持稳定，控制触胸，避免在胸口反弹。',
    'leg': '保持背部接触靠垫，控制踏板回程，避免膝部突然伸直。',
    'squat': '双脚站稳，膝盖朝脚尖方向移动，控制下蹲幅度。',
    'extension': '保持臀部贴住座椅，控制小腿回落，避免甩动。',
    'bridge': '由臀部发力，保持躯干稳定，避免过度挺腰。',
    'press': '双肩保持稳定，双手同步前推，慢慢回到起点。',
    'floor': '上臂轻触地面后推起，避免用手肘撞击地面。',
    'pushup': '躯干和腿部保持一条直线，不要塌腰或耸肩。',
    'row': '避免身体前后摇晃，手肘沿身体两侧向后移动。',
    'bent': '保持背部平直，避免借助躯干摆动提起重量。',
    'pull': '握距舒适，手肘朝下移动，控制握把上升速度。',
    'shoulder': '收紧躯干，不要向后过度弯腰，控制下降幅度。',
    'curl': '不要借助身体后仰发力，缓慢放下，避免手腕过度弯折。',
    'ez': '握住弯曲部位，手腕与前臂保持自然对齐，避免身体摇摆。',
    'cablecurl': '肘部贴近躯干，避免耸肩，缓慢伸肘还原。',
    'triceps': '固定上臂，控制肘关节伸展，避免突然锁死。',
}
MOVES = {m.id: m for m in [
    Move('back', '杠铃深蹲', '腿部', 'S01', 'squat', '上背部稳住杠铃，屈髋屈膝，平稳站起。', (), ('深蹲',)),
    Move('bench', '杠铃卧推', '胸部', 'S02', 'bench', '脚踩实，上背贴凳，控制杠铃下降至胸前再推起。', ('训练凳',), ()),
    Move('dead', '传统硬拉', '臀部', 'S03', 'dead', '杠铃靠近小腿，伸髋伸膝站直，控制放下。', (), ('俯身',)),
    Move('leg', '坐姿腿举', '腿部', 'E22', 'leg', '双脚踩稳踏板，沿轨道推开，再缓慢屈膝。'),
    Move('extend', '坐姿腿屈伸', '腿部', 'E25', 'extension', '保持大腿贴住坐垫，伸膝抬起滚垫。'),
    Move('goblet', '哑铃高脚杯深蹲', '腿部', 'E02', 'squat', '双手将一只哑铃托在胸前，屈髋屈膝下蹲后站起。', (), ('深蹲',)),
    Move('squat', '徒手深蹲', '腿部', 'E01', 'squat', '双脚与肩同宽，屈髋屈膝下蹲后站起。', (), ('深蹲',)),
    Move('ksquat', '壶铃深蹲', '腿部', 'E05', 'squat', '双手在胸前握住壶铃，下蹲后稳稳站起。', (), ('深蹲',)),
    Move('bridge', '徒手臀桥', '臀部', 'E01', 'bridge', '仰卧屈膝，脚掌踩实，抬髋至躯干与大腿成一直线。'),
    Move('dbridge', '哑铃臀桥', '臀部', 'E02', 'bridge', '仰卧屈膝，双手扶稳髋部的哑铃，收臀抬髋。'),
    Move('press', '坐姿器械推胸', '胸部', 'E20', 'press', '背部贴垫，双手向前推，再有控制地收回。'),
    Move('cpress', '站姿绳索推胸', '胸部', 'E12', 'press', '前后站稳，双手从胸侧向前推出。', ('双侧把手',)),
    Move('floor', '哑铃地板卧推', '胸部', 'E02', 'floor', '屈膝仰卧，将哑铃从胸部两侧向上推。'),
    Move('pushup', '俯卧撑', '胸部', 'E01', 'pushup', '双手撑地，屈肘降低身体，再平稳推起。'),
    Move('row', '坐姿器械划船', '背部', 'E21', 'row', '胸部贴垫，手肘向后拉，握把靠近躯干。'),
    Move('pull', '高位下拉', '背部', 'E24', 'pull', '向下拉至上胸前方，缓慢伸臂还原。'),
    Move('crow', '坐姿绳索划船', '背部', 'E12', 'row', '双脚踩稳，收肩胛，将握把拉向腹部。', ('低位滑轮','绳索握把')),
    Move('bent', '俯身哑铃划船', '背部', 'E02', 'bent', '屈髋俯身，双肘向后拉至腰侧。', (), ('俯身',)),
    Move('brow', '杠铃俯身划船', '背部', 'E04', 'bent', '屈髋俯身，沿大腿前侧向腹部提拉杠铃。', (), ('俯身',)),
    Move('krow', '壶铃俯身划船', '背部', 'E05', 'bent', '双手握住手柄，屈髋俯身，向腹部提拉。', (), ('俯身',)),
    Move('shoulder', '坐姿器械推肩', '肩部', 'E23', 'shoulder', '背部贴住靠背，从肩部上方向上推。', (), ('过顶推举',)),
    Move('dshoulder', '站姿哑铃推肩', '肩部', 'E02', 'shoulder', '站稳后从肩部两侧同步向上推起哑铃。', (), ('过顶推举',)),
    Move('curl', '坐姿器械弯举', '肱二头肌', 'E40', 'curl', '上臂不动，屈肘将把手举向肩前。', (), ('弯举',)),
    Move('ccurl', '直杆绳索弯举', '肱二头肌', 'E12', 'cablecurl', '固定上臂，屈肘将握把拉向肩前。', ('直杆握把','低位滑轮'), ('弯举',)),
    Move('ez', '曲杆杠铃弯举', '肱二头肌', 'E03', 'ez', '同步弯举，保持手腕顺着握把。', (), ('弯举',)),
    Move('dcurl', '哑铃弯举', '肱二头肌', 'E02', 'cablecurl', '掌心向前，上臂贴近身体，屈肘举至肩前。', (), ('弯举',)),
    Move('bcurl', '直杆杠铃弯举', '肱二头肌', 'E04', 'cablecurl', '双手反握直杆，固定上臂，同步屈肘。', (), ('弯举',)),
    Move('kcurl', '壶铃弯举', '肱二头肌', 'E05', 'cablecurl', '双手握住手柄两侧，肘部靠近躯干向上弯举。', (), ('弯举',)),
    Move('dip', '坐姿器械臂屈伸', '肱三头肌', 'E26', 'triceps', '坐稳，屈肘握住两侧把手，向下推至手臂接近伸直。'),
    Move('rope', '绳索下压', '肱三头肌', 'E12', 'triceps', '上臂贴近身体，伸肘将绳索向下压。', ('高位滑轮','绳索握把')),
    Move('close', '窄距俯卧撑', '肱三头肌', 'E01', 'pushup', '双手约与肩同宽，手肘贴近躯干，屈伸双臂。'),
]}


def allowed(m, p):
    return (m.gear in p['gear']
            and not set(m.avoid).intersection(p['avoid']))


def candidates(session, free=None):
    """free 为 None 时查询器械，否则按现场选择的自由器材筛选。"""
    item = session['items'][session['index']]
    origin = MOVES[item['id']]
    choices = [MACHINE, CABLE] if free is None else free
    return [m for m in MOVES.values() if
            m.group == origin.group and m.id != item['current'] and m.id not in LIFTS
            and m.gear in choices and allowed(m, session['profile'])
            and m.code not in session['busy']
            and not set(m.parts).intersection(session['missing'])]


def contrast(old, m):
    if m.id == 'ez' and old == 'curl':
        return '保留双侧屈肘，由坐姿肘托改为站姿曲杆斜握。握角与阻力会变化，请先确认腕部舒适。'
    if m.id == 'ccurl':
        return '保留主要训练方向。请核对绳索直杆握把和低位滑轮。'
    return f'继续训练{m.group}，改用{m.gear}。请重新确认动作幅度和适合的负荷。'


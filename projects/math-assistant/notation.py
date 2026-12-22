"""Small, bounded grammar for real elementary expressions. No eval or parse_expr."""
import re
import sympy as s

class InputError(ValueError):
    pass

FUN = {'sin':s.sin, 'cos':s.cos, 'tan':s.tan, 'sqrt':s.sqrt, 'abs':s.Abs,
       'ln':s.log, 'log':s.log, 'exp':s.exp, 'asin':s.asin, 'acos':s.acos,
       'atan':s.atan, 'sinh':s.sinh, 'cosh':s.cosh}
REL = {'=':s.Eq, '!=':s.Ne, '>':s.Gt, '<':s.Lt, '>=':s.Ge, '<=':s.Le}
NAMES = sorted([*FUN, 'pi','theta','alpha','beta','gamma','delta'],key=len,reverse=True)
TOKEN = re.compile(r'\d+(?:\.\d+)?|\.\d+|'+ '|'.join(NAMES)+r'|[a-zA-Zπθαβγδ]|[()+*/^-]')
def var(t):
    t={'θ':'theta','α':'alpha','β':'beta','γ':'gamma','δ':'delta'}.get(t,t)
    if not re.fullmatch(r'[a-zA-Z]|theta|alpha|beta|gamma|delta',t) or t in ['e','E']:
        raise InputError('变量请使用一个字母，如 x、t 或 a。e 是自然常数。')
    return s.Symbol(t,real=True)

def clean(t):
    t=t.strip().strip('$').replace('**','^').replace('==','=')
    changes=[('≥','>='),('≤','<='),('≠','!='),('−','-'),('–','-'),('×','*'),('·','*'),
             ('÷','/'),('²','^2'),('³','^3'),('⁴','^4'),('√','sqrt'),('（','('),('）',')'),
             ('[','('),(']',')'),('Abs','abs'),('，',','),('；',';'),('。',''),
             (r'\left',''),(r'\right',''),(r'\cdot','*'),(r'\times','*'),(r'\geq','>='),
             (r'\leq','<='),(r'\ne','!='),(r'\ge','>='),(r'\le','<='),(r'\,','')]
    for a,b in changes:
        t=t.replace(a,b)
    for _ in range(6):
        u=re.sub(r'\\(?:d?frac)\s*\{([^{}]+)\}\s*\{([^{}]+)\}',r'((\1)/(\2))',t)
        if u==t: break
        t=u
    t=re.sub(r'\\([a-z]+)',lambda m:m[1] if m[1] in NAMES else m[0],t)
    t=t.replace('{','(').replace('}',')')
    t=re.sub(r'\|([^|]+)\|',r'abs(\1)',t)
    t=re.sub(r'\b(sin|cos|tan)\^(\d+)\s*(\([^()]+\)|[a-z])',r'(\1(\3))^\2',t)
    return t

class Parser:
    def __init__(self):
        self.guards=[]
        self.count=0

    def require(self,cond):
        if cond is s.false:
            raise InputError('在实数范围内，这个式子没有定义。请检查分母、根号或对数。')
        if cond is not s.true and cond not in self.guards:
            self.guards.append(cond)

    def expr(self,text):
        text=clean(text)
        if not text or len(text)>260: raise InputError('请填写一个完整的式子，长度不超过 260 个字符。')
        self.ts=[]
        for chunk in text.split():
            if re.search(r'[a-zA-Z]{4,}',chunk) and not any(n in chunk for n in NAMES):
                raise InputError('请用单字母表示变量，用 * 表示乘法。')
            tokens=TOKEN.findall(chunk)
            if ''.join(tokens)!=chunk: raise InputError('无法识别 “'+chunk+'”。请用 sin(x)、sqrt(x)、x^2 等写法。')
            self.ts.extend(tokens)
        self.count+=len(self.ts)
        if self.count>180: raise InputError('式子太长，请先分步输入。')
        self.ts.append('')
        self.i=0
        value=self.read(0)
        if self.peek(): raise InputError('多余的符号 “'+self.peek()+'”，请检查括号。')
        return value

    def peek(self):
        return self.ts[self.i]

    def pop(self):
        v=self.peek()
        if not v: raise InputError('式子尚未写完，请补全括号或运算符右侧的项。')
        self.i+=1
        return v

    def read(self,level,depth=0):
        if depth>20: raise InputError('括号或幂的嵌套太深。')
        t=self.pop()
        if t in ('+','-'):
            a=self.read(25,depth+1)
            if t=='-': a=-a
        elif t=='(':
            a=self.read(0,depth+1)
            if self.pop()!=')': raise InputError('请检查括号是否配对。')
        elif t in FUN:
            if self.peek()!='(':
                if t=='sqrt' and self.peek().isalpha():
                    arg=self.read(31,depth+1)
                else:
                    raise InputError('函数需要括号，例如 '+t+'(x)。')
            else:
                self.pop()
                arg=self.read(0,depth+1)
                if self.pop()!=')': raise InputError('请补上右括号。')
            if t=='sqrt': self.require(arg>=0)
            if t in ('ln','log'): self.require(arg>0)
            if t=='tan': self.require(s.Ne(s.cos(arg),0))
            if t in ('asin','acos'): self.require(s.Abs(arg)<=1)
            a=FUN[t](arg)
        elif t in ('pi','π'): a=s.pi
        elif t in ('e','E'): a=s.E
        elif t[0].isdigit() or t[0]=='.':
            if len(t)>16: raise InputError('数值太长。')
            a=s.Rational(t)
        elif t.isalpha(): a=var(t)
        else: raise InputError('请检查 “'+t+'” 附近的书写。')
        while self.peek() not in ('',')'):
            op=self.peek()
            implicit=op not in ('+','-','*','/','^')
            if implicit: op='*'
            p={'+':10,'-':10,'*':20,'/':20,'^':30}[op]
            if p<level: break
            if not implicit: self.pop()
            b=self.read(p if op=='^' else p+1,depth+1)
            if op=='+': a+=b
            elif op=='-': a-=b
            elif op=='*': a*=b
            elif op=='/':
                self.require(s.Ne(b,0))
                a/=b
            else:
                if b.is_Rational:
                    if abs(b.p)>60 or b.q>30: raise InputError('请使用较小的幂次。')
                    if b<=0: self.require(s.Ne(a,0))
                    if b.q!=1: self.require(a>=0)
                else:
                    self.require(a>0)
                a=a**b
            if a.has(s.nan,s.zoo,s.oo,-s.oo) or any(abs(int(x)).bit_length()>1024 for x in a.atoms(s.Integer)):
                raise InputError('数值溢出或式子无定义。')
        return a

    def relation(self,t):
        parts=re.split(r'(>=|<=|!=|=|>|<)',clean(t))
        if len(parts)==1: return self.expr(parts[0]),'',None
        if len(parts)!=3: raise InputError('当前公式只支持一个关系符。多个条件请填到已知条件栏。')
        return self.expr(parts[0]),parts[1],self.expr(parts[2])

    def facts(self,t):
        if len(t)>300: raise InputError('已知条件过长。')
        t=clean(t)
        # a,b,c>0 is a common classroom shorthand.
        t=re.sub(r'(?<![\w.])([a-zA-Z](?:\s*,\s*[a-zA-Z])+)\s*((?:>=|<=|!=|=|>|<)\s*-?\d+(?:\.\d+)?)(?=\s*(?:$|[,;]))',
                 lambda m:','.join(u.strip()+m[2] for u in m[1].split(',')),t)
        out=[]
        for part in re.split(r'[,;\n]',t):
            if not part.strip():continue
            seq=re.split(r'(>=|<=|!=|=|>|<)',part)
            if len(seq)==1: raise InputError('已知条件请写成 x>0、x!=1 或 0<x<1。')
            for i in range(1,len(seq),2):
                test=REL[seq[i]](self.expr(seq[i-1]),self.expr(seq[i+1]))
                if test is s.false: raise InputError('已知条件不成立。')
                if test is not s.true and test not in out: out.append(test)
        return out

def plain(x):
    return s.sstr(x).replace('**','^').replace('Abs(', 'abs(').replace('log(','ln(')

def condition(c):
    return plain(c.lhs)+('=' if c.rel_op=='==' else c.rel_op)+plain(c.rhs)

def pretty(x):
    return plain(x).replace('sqrt','√').replace('>=','≥').replace('<=','≤').replace('!=','≠').replace('*','·')


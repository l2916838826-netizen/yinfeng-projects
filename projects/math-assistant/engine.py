"""Theorem matcher. All variables are real; exact checks are distinct from hints."""
from itertools import product
import re
import sympy as s
from notation import Parser, InputError, plain, pretty, condition, var, REL, clean

from examples import GOALS, EXAMPLES

def tex(x):
    return s.latex(x,ln_notation=True).replace(r'\left','').replace(r'\right','').replace(r'\operatorname{','\\mathrm{')

def as_set(c,x):
    if c is s.true: return s.S.Reals
    if c is s.false:return s.S.EmptySet
    if c.free_symbols!={x}: return None
    val=c.lhs-c.rhs
    if not val.is_rational_function(x): return None
    try:
        if c.rel_op in ('==','!='):
            sol=s.solveset(val,x,domain=s.S.Reals)
            if sol.has(s.ConditionSet):return None
            return sol if c.rel_op=='==' else s.S.Reals-sol
        return s.solve_univariate_inequality(c,x,relational=False)
    except (ValueError,NotImplementedError,TypeError,PolynomialError):
        return None

PolynomialError=s.PolynomialError

def set_text(sol):
    if sol==s.S.Reals:return '全体实数'
    if sol==s.S.EmptySet:return '空集'
    if isinstance(sol,s.FiniteSet):return '{ '+', '.join(pretty(k) for k in sol)+' }'
    if isinstance(sol,s.Interval):
        def endpt(k):return pretty(k).replace('oo','∞')
        return ('(' if sol.left_open else '[')+endpt(sol.start)+', '+endpt(sol.end)+(')' if sol.right_open else ']')
    if isinstance(sol,s.Union):return ' ∪ '.join(set_text(x) for x in sol.args)
    return pretty(sol)

class Tutor:
    def __init__(self):
        self.cards=[]
        self.facts=[]
        self.domains={}
        self.status=''
        self.proof=False

    def add(self,name,why,step,rule='',tag='可尝试',next_expr='',result=''):
        self.cards.append(dict(name=name,why=why,step=step,rule=rule,tag=tag,
                               next=str(next_expr),result=result))

    def check(self,cond):
        if cond is s.true or cond in self.facts:return True
        if cond is s.false:return False
        if len(cond.free_symbols)==1:
            x=next(iter(cond.free_symbols))
            feasible=as_set(cond,x)
            if feasible is not None:
                return self.domains.get(x,s.S.Reals).is_subset(feasible) is True
        return False

    def sign(self,u,positive=False):
        test=s.Gt if positive else s.Ge
        if self.check(test(u,0)):return True
        if u.is_Pow and u.exp==s.S.Half and self.check(test(u.base,0)):return True
        if u.is_Mul and all(self.sign(q,positive) for q in u.args):return True
        if u.is_Add and all(self.sign(q) for q in u.args):
            return not positive or any(self.sign(q,True) for q in u.args)
        if u.is_Pow and u.exp.is_integer and u.exp.is_even and u.exp>0:
            return not positive or self.check(s.Ne(u.base,0))
        return False

    def prepare(self,formula,assumptions,goal,variable,point):
        p=Parser()
        if len(formula)>300:raise InputError('公式过长，请拆成几步。')
        formula=clean(formula)
        if not formula:raise InputError('请输入想分析的公式。')
        f=re.fullmatch(r'f\(([a-zA-Z])\)\s*=\s*(.+)',formula)
        if f:variable,formula=f.groups()
        a,op,b=p.relation(formula)
        self.left,self.right,self.op=a,b,op
        self.delta=a-b if op else a
        self.names=sorted(a.free_symbols|(b.free_symbols if op else set())|set().union(*(g.free_symbols for g in p.guards)),key=str)
        if len(self.names)>10:raise InputError('请将问题拆分为不超过十个变量的式子。')
        self.x=var(variable.strip()) if variable.strip() else (var('x') if var('x') in self.names else (self.names or [var('x')])[0])
        if goal=='自动判断':
            if not op:goal='化简'
            elif op=='=' and len(self.names)==1 and not self.delta.has(s.sin,s.cos,s.tan):goal='解方程 / 不等式'
            else:goal='证明'
        if goal not in GOALS:raise InputError('请选择一种目标。')
        if goal in ('求导','不定积分','极限','化简') and op:
            raise InputError('这个目标需要单个表达式。可输入 f(x)=… 或仅输入等号右侧。')
        if goal in ('证明','解方程 / 不等式') and not op:raise InputError('请补充关系符和右边的式子，例如 x²-5x+6=0。')
        if goal=='极限' and assumptions.strip():raise InputError('极限模式请清空已知条件。单侧极限可把趋近值写成 0+ 或 0-。')
        if goal in ('求导','不定积分','极限') and self.names and self.x not in self.names:
            raise InputError('式中没有变量 '+str(self.x)+'，请核对变量栏。')
        self.goal=goal
        known=p.facts(assumptions)
        self.guards=p.guards
        self.facts=list(dict.fromkeys(known+self.guards))
        self.unsolved=[]
        for c in self.facts:
            if len(c.free_symbols)==1:
                x=next(iter(c.free_symbols))
                r=as_set(c,x)
                if r is not None:
                    self.domains[x]=self.domains.get(x,s.S.Reals).intersect(r)
                    if self.domains[x]==s.S.EmptySet:raise InputError('已知条件与定义域冲突，没有同时满足它们的实数。')
                    continue
            self.unsolved.append(c)
        if any(s.Not(c) in self.facts for c in self.facts):
            raise InputError('已知条件互相矛盾。')
        self.domain=self.domains.get(self.x,s.S.Reals)
        self.domain_text='，'.join(condition(c) for c in self.guards)
        self.assumptions='; '.join(condition(c) for c in self.facts)
        self.latex=tex(REL[op](a,b,evaluate=False) if op else a)
        self.formula=formula
        if goal=='求导':self.latex=r'\frac{d}{d'+tex(self.x)+'}('+tex(a)+')'
        if goal=='不定积分':self.latex=r'\int '+tex(a)+r'\,d'+tex(self.x)
        self.point=point.strip()

    def finish(self):
        if not self.cards:
            self.add('从定义出发','当前规则没有识别出可直接使用的定理。','先把分式通分，或将待证关系拆成更简单的等价式，再逐步验证。')
        return dict(goal=self.goal,x=str(self.x),formula=self.formula,latex=self.latex,
                    guards=self.domain_text,assumptions=self.assumptions,cards=self.cards,
                    status=self.status or '已匹配推理方向，仍需检查各步条件。')

    def simplify(self):
        u,x=self.left,self.x
        best=s.trigsimp(u) if u.has(s.sin,s.cos,s.tan) else s.simplify(u)
        num,den=s.fraction(s.together(u))
        if self.guards and ('/' in self.formula or '^-' in self.formula):
            self.add('分式约分与定义域','约去公因式前须保留原分母的非零条件。','原式限制为 '+self.domain_text+'。在原定义域内可写为 '+pretty(best)+'。',r'\frac{AC}{BC}=\frac{A}{B},\quad BC\ne 0','等价变形',plain(best) if best!=u else '',tex(best))
        if best!=u and u.has(s.sin,s.cos,s.tan):
            self.add('三角恒等变换','原式含三角函数，可先把同角项合并。','在原定义域内得到 '+pretty(best)+'。',r'\sin^2 t+\cos^2 t=1','已化简',plain(best),'='+tex(best))
        if u.is_polynomial(x):
            fac=s.factor(u)
            if fac!=u:
                self.add('因式分解','多项式可能含有公因式或特殊乘积结构。','分解为 '+pretty(fac)+'，便于继续约分或判断符号。',tag='等价变形',next_expr=plain(fac),result=tex(fac))
            poly=s.Poly(u,x)
            if poly.degree()==2 and len(self.names)==1:
                A,B,C=poly.all_coeffs()
                v=-B/(2*A)
                h=s.simplify(u.subs(x,v))
                q=A*(x-v)**2+h
                self.add('配方法','二次式可以拆成平方项与常数项。','改写为 '+pretty(q)+'。'+('若顶点在允许范围内，' if self.facts else '')+str(x)+' = '+pretty(v)+' 时得到'+('最小' if A>0 else '最大')+'值 '+pretty(h)+'。',r'ax^2+bx+c=a(x+\frac{b}{2a})^2+c-\frac{b^2}{4a}','等价变形',plain(q) if q!=u else '',tex(q))
            if s.expand(u)!=u:
                self.add('分配律','若下一步需要合并同类项，可先展开括号。','展开得 '+pretty(s.expand(u))+'。',tag='等价变形',next_expr=plain(s.expand(u)),result=tex(s.expand(u)))
        if best.has(s.Abs):
            for ab in best.atoms(s.Abs):
                z=ab.args[0]
                if self.sign(z):best=best.subs(ab,z)
                elif self.sign(-z):best=best.subs(ab,-z)
            self.add('绝对值的定义','平方后开方只保留非负值。','依据当前条件写为 '+pretty(best)+'。未确定正负的项须分类讨论。',r'\sqrt{u^2}=|u|','等价变形',plain(best) if best!=u else '',tex(best))
        if best!=u and not self.cards:self.add('合并与化简','符号运算可减少式子的项数。','保留原定义域。',tag='等价变形',next_expr=plain(best),result=tex(best))
        if u.is_Pow and u.exp.is_Integer and 2<=u.exp<=12 and len(s.Add.make_args(u.base))==2:
            self.add('二项式定理','底数是两项之和，指数是正整数。','系数依次取杨辉三角中对应的一行。',r'(a+b)^n=\sum_{k=0}^n {n\choose k}a^{n-k}b^k','可使用')
        self.status='整理后为 '+pretty(best)+'。' if best!=u or not self.names else '可按后续目标选择变形方式。'
        if not self.cards:self.add('检查标准形式','输入已经过合并同类项和常量计算。','当前形式为 '+pretty(best)+'。如果需要研究变化趋势，可选择求导。',tag='已整理',result=tex(best))

    def counter(self):
        if len(self.names)>4 or not self.names:return ''
        if any(not c.free_symbols.issubset(set(self.names)) for c in self.facts):return ''
        values=[0,1,-1,2,-2,s.Rational(1,2)]
        for k,t in enumerate(product(values,repeat=len(self.names))):
            if k>=100:break
            m=dict(zip(self.names,t))
            try:
                if not all(g.subs(m)==s.true for g in self.facts):continue
                l,r=self.left.subs(m),self.right.subs(m)
                if l.is_real and r.is_real and REL[self.op](l,r)==s.false:
                    return '，'.join(str(x)+'='+pretty(y) for x,y in m.items())+' 时，左边为 '+pretty(l)+'，右边为 '+pretty(r)+'。'
            except (TypeError,ValueError):pass
        return ''

    def substitute(self,d,op):
        # Use an equality only when it eliminates a variable unconditionally.
        for c in self.facts:
            if c.rel_op!='==':continue
            for name in sorted(c.free_symbols & d.free_symbols,key=str):
                diff=s.expand(c.lhs-c.rhs)
                if not diff.is_polynomial(name):continue
                p=s.Poly(diff,name)
                if p.degree()!=1:continue
                k,m=p.all_coeffs()
                if k.is_zero is not False:continue
                value=s.simplify(-m/k)
                sub=s.factor(d.subs(name,value))
                if name in sub.free_symbols:continue
                ok=self.sign(sub,op in ('>','<')) if op in ('>','>=','<','<=') else self.check(REL[op](sub,0))
                relation='>' if op=='<' else '>=' if op=='<=' else op
                self.add('等量代换','由已知条件 '+condition(c)+' 可得 '+str(name)+' = '+pretty(value)+'。',
                         '对原式作差，再代入。'+('所得关系已满足。' if ok else '继续判断代入后的关系。'),
                         tag='已验证' if ok else '等价变形',next_expr=plain(sub)+relation+'0' if not ok else '',
                         result=tex(REL[relation](sub,0,evaluate=False)))
                return ok
        return False

    def tangent_bound(self,a,b,strict):
        for fun in a.atoms(s.exp):
            z=fun.args[0]
            if s.simplify(a-b-fun+1+z)==0:
                self.add('凸函数的切线不等式','指数函数在实数轴上严格凸，且在零点的切线为 y=1+t。',
                         '取 t = '+pretty(z)+'。等号仅在 t=0 时成立。'+('还需排除等号。' if strict else ''),
                         r'e^t\geq 1+t','可使用')
                return not strict or self.check(s.Ne(z,0))
        for fun in b.atoms(s.log):
            z=fun.args[0]
            if self.sign(z,True) and s.simplify(a-b+fun-z+1)==0:
                self.add('凹函数的切线不等式','自然对数在正半轴上严格凹，图像不高于它在 t=1 处的切线。',
                         '取 t = '+pretty(z)+'。等号仅在 t=1 时成立。'+('还需排除等号。' if strict else ''),
                         r'\ln t\leq t-1,\quad t>0','可使用')
                return not strict or self.check(s.Ne(z,1))
        return False

    def prove(self):
        a,b,op=self.left,self.right,self.op
        d=self.delta
        if op in ('<','<='):a,b,d=b,a,-d
        q=s.factor(s.trigsimp(d))
        inequality=op in ('>=','<=','>','<')
        strict=op in ('>','<')
        self.proof=self.substitute(d,op)
        if inequality:
            if self.tangent_bound(a,b,strict):self.proof=True
            terms=s.Add.make_args(a)
            if len(terms)==2 and s.simplify(b**2-4*terms[0]*terms[1])==0 and self.sign(b):
                missing=[pretty(z)+' ≥ 0' for z in terms if not self.sign(z)]
                self.add('算术平均数与几何平均数不等式','较大的一侧可看作 '+pretty(terms[0])+' 与 '+pretty(terms[1])+' 的和。',
                     ('先确认 '+' 且 '.join(missing)+'。' if missing else '')+'两项非负时，其和至少是乘积平方根的两倍。等号在两项相等时成立。'+('严格不等式还需排除相等。' if strict else ''),
                     r'u+v\geq 2\sqrt{uv},\quad u,v\geq 0','需补条件' if missing else '可使用')
                if not missing and not strict:self.proof=True
            if len(self.names)==4 and q.is_Pow and q.exp==2 and len(s.Add.make_args(q.base))==2:
                from itertools import permutations
                for u,v,w,z in permutations(self.names):
                    if s.expand(a-(u*u+v*v)*(w*w+z*z))==0 and s.expand(b-(u*w+v*z)**2)==0:
                        self.add('柯西–施瓦茨不等式','找到了两个二维向量的模长平方和内积。','作差后恰好得到 '+pretty(q)+'，是一个实数的平方。'+('还要排除平方为零。' if strict else ''),
                        r'(u^2+v^2)(w^2+z^2)\geq (uw+vz)^2','可使用',result=tex(q)+r'\geq 0')
                        if not strict:self.proof=True
                        break
            if self.sign(q,strict):
                self.proof=True
                self.add('作差法与符号判断','用较大一侧减去较小一侧并因式分解。','结合定义域和已知条件，差式为'+('正数。' if strict else '非负数。'),r'A\geq B\ \Longleftrightarrow\ A-B\geq 0','已验证',result=tex(q)+(r'>0' if strict else r'\geq 0'))
            elif not self.proof:
                self.add('作差法','目标可以转化为判断一个式子的符号。','研究 '+pretty(q)+' 的符号，含分母时先分正负讨论。',tag='可尝试',next_expr=plain(q)+('>0' if strict else '>=0'),result=tex(q))
        elif op=='=':
            if q==0:
                self.proof=True
                trig=(a-b).has(s.sin,s.cos,s.tan) or a.has(s.sin,s.cos,s.tan) or b.has(s.sin,s.cos,s.tan)
                self.add('三角恒等式' if trig else '恒等变形','把右边移到左边。','化简后差式恒为 0，所以在原定义域内等式成立。',r'\sin^2t+\cos^2t=1' if trig else r'A=B\ \Longleftrightarrow\ A-B=0','已验证',result='0=0')
            elif not self.proof:
                self.add('证明等式的作差法','若能说明两侧的差恒等于零，结论即成立。','化简后的差为 '+pretty(q)+'。尝试利用已知条件代入。',tag='可尝试',next_expr=plain(q)+'=0',result=tex(q))
        else:
            if self.check(s.Ne(q,0)):self.proof=True
            self.add('反证法','要证明两个量不相等，可检查相等是否会产生矛盾。','尝试令 '+pretty(q)+' = 0，并与已知条件比较。')
        if not self.proof and len(self.names)==1:
            x=self.names[0]
            sol=as_set(REL[op](self.left,self.right),x)
            if sol is not None:
                allowed=self.domains.get(x,s.S.Reals)
                if allowed.is_subset(sol) is True:self.proof=True
                self.add('解集与集合包含','把成立的范围与已知条件允许的范围作比较。','在原式和条件的有理约束下，成立范围为 '+str(x)+' ∈ '+set_text(sol.intersect(allowed))+'。'+('还要核对非有理限制。' if self.unsolved else ''),tag='范围检验')
        if self.proof:self.status='在实数定义域及已知条件下，命题成立。'
        else:
            fail=self.counter()
            if fail:
                self.status='找到反例，命题并非恒成立。'
                self.cards.insert(0,dict(name='反例检验',why=fail,step='一个符合条件的反例就能否定全称命题。请检查题目中的符号或补充已知条件。',rule='',tag='反例',next='',result=''))
            else:self.status='尚未证明。下列方法只提供推理方向。'

    def solve(self):
        x,op,d=self.x,self.op,self.delta
        if len(self.names)>1 or (self.names and x not in self.names):
            self.add('选择主元','式中包含参数或不是当前指定的变量。','可将其他字母视作参数，先按首项系数是否为零进行分类。若需要判断恒成立，请选择“证明”。')
            return
        if not d.has(x):
            truth=REL[op](d,0)
            if truth is s.true or truth is s.false:
                self.status='原定义域内全部成立。' if truth is s.true else '原定义域内无解。'
                self.add('化为常量','移项后变量已消去。',self.status+' 请保留原式的全部限制。',tag='已验证',result=tex(d))
            return
        num,den=s.fraction(s.together(d))
        if den.has(x):
            self.add('等式同乘非零数' if op=='=' else '分式符号法','通分后分母为 '+pretty(den)+'。','必须保留 '+pretty(den)+' ≠ 0。'+('只需令分子等于零。' if op=='=' else '将分子和分母的零点排好序，逐段判断符号，不可直接乘未知正负的分母。'),tag='可使用',next_expr=plain(num)+'=0' if op=='=' else '',result=tex(num)+'=0' if op=='=' else tex(d))
        if op=='=' and num.is_polynomial(x):
            p=s.Poly(num,x)
            fac=s.factor(num)
            if p.degree()==1:
                A,B=p.all_coeffs()
                self.add('一元一次方程','移项后未知数只出现一次。','两侧同除以非零系数 '+pretty(A)+'。',r'ax+b=0\ \Longrightarrow\ x=-b/a','可使用',result=tex(x)+'='+tex(-B/A))
            if p.degree()>=2 and (fac.is_Pow or sum(bool(z.has(x)) for z in s.Mul.make_args(fac))>=2):
                self.add('零乘积定理','方程可分解成若干因式的乘积为零。','依次令每个含未知数的因式为零，再检查原式限制。',r'AB=0\ \Longleftrightarrow\ A=0\ \mathrm{or}\ B=0','可使用',plain(fac)+'=0' if fac!=num else '',tex(fac)+'=0')
            if p.degree()==2:
                A,B,C=p.all_coeffs()
                disc=s.simplify(B*B-4*A*C)
                note='有两个不同实根' if disc.is_positive else '有一个二重实根' if disc==0 else '无实根' if disc.is_negative else '需要判断其符号'
                self.add('一元二次方程求根公式','首项系数非零，可先计算判别式。','Δ = '+pretty(disc)+'，该二次方程'+note+'。所得根还须满足原条件。',r'x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}','可使用')
        if op=='=':
            for u,v in [(self.left,self.right),(self.right,self.left)]:
                if u.is_Pow and u.exp==s.S.Half:
                    self.add('根式方程的等价变形','根号已单独位于一侧。','先要求 '+pretty(v)+' ≥ 0，再平方得到 '+pretty(u.base)+' = '+pretty(v**2)+'。最后代回原式，剔除增根。',r'\sqrt{u}=v\ \Longleftrightarrow\ u=v^2,\ v\geq 0','可使用')
                if u.func==s.log:
                    self.add('指数与对数互逆','单个自然对数已被隔离。','在真数为正的条件下，两边取指数。',r'\ln u=v\ \Longleftrightarrow\ u=e^v','可使用',plain(u.args[0])+'=exp('+plain(v)+')')
                if u.func==s.Abs:
                    self.add('绝对值的定义','绝对值必非负。','先要求 '+pretty(v)+' ≥ 0，再讨论内部表达式等于右边或其相反数。',r'|u|=v\ \Longleftrightarrow\ u=\pm v,\ v\geq0','可使用')
        elif not den.has(x):
            self.add('数轴分区间法','先移项，把右侧化为零。','找出差式的零点和无定义点，分区间判断符号，最后检查端点。',tag='可使用',result=tex(s.factor(d))+tex(REL[op](x,0,evaluate=False))[1:] if str(x)=='x' else tex(d))
        if op=='=':
            sol=s.solveset(d,x,domain=s.S.Reals)
        else:
            sol=as_set(REL[op](self.left,self.right),x)
        if sol is None or sol.has(s.ConditionSet):
            self.status='尚未求出完整实数解集，可继续分步变形。'
            return
        sol=sol.intersect(self.domain)
        uncertain=bool(self.unsolved)
        if isinstance(sol,s.FiniteSet):
            valid=[]
            uncertain=False
            for root in sol:
                tests=[g.subs(x,root) for g in self.facts]
                if any(g is s.false for g in tests):continue
                if op=='=':
                    err=s.simplify(d.subs(x,root))
                    if err.is_zero is False:continue
                    if err!=0:uncertain=True
                if any(g is not s.true for g in tests):uncertain=True
                valid.append(root)
            sol=s.FiniteSet(*valid)
        if sol==s.S.EmptySet:uncertain=False
        self.status=('候选范围' if uncertain else '实数解集')+'为 '+set_text(sol)+'。'
        self.add('代入检验与取交集','将求得的解与原定义域、已知条件取交集。',self.status+('还有未化简的限制，请逐项检查。' if uncertain else ''),tag='需要核对' if uncertain else '已求解',result=tex(x)+r'\in '+tex(sol))

    def calculus(self):
        x,u=self.x,self.left
        num,den=s.fraction(u)
        if self.goal=='求导':
            if den.has(x) and num.has(x):
                self.add('商法则','分子、分母都含有待求导变量。','分别求导，注意分子中的减号；分母不能为零。',r"(u/v)'=\frac{u'v-uv'}{v^2}",'可使用')
            elif u.is_Mul and len([k for k in u.args if k.has(x)])>1:
                self.add('乘积法则','有多个因子随 '+str(x)+' 变化。','每次对一个因子求导，其余保持不变，再把各项相加。',r"(uv)'=u'v+uv'",'可使用')
            for f in s.preorder_traversal(u):
                if (f.is_Function or f.is_Pow) and f.args[0]!=x and f.args[0].has(x) and not (f.is_Pow and f.exp.has(x)):
                    z=f.args[0]
                    self.add('链式法则','发现复合结构，内层为 '+pretty(z)+'。','先对外层求导，再乘内层导数 '+pretty(s.diff(z,x))+'。',r"(f(g(x)))'=f'(g(x))g'(x)",'可使用')
                    break
            if u.has(s.sin,s.cos):
                self.add('三角函数求导','原函数含有正弦或余弦。','对复合角还要乘上内层的导数。',r"(\sin x)'=\cos x,\quad(\cos x)'=-\sin x",'可使用')
            if u.has(s.exp,s.log):
                self.add('指数与对数的导数','识别到指数或自然对数结构。','注意对数真数必须为正，复合函数结合链式法则。',r"(e^x)'=e^x,\quad(\ln x)'=\frac{1}{x}",'可使用')
            if not self.cards and u.is_polynomial(x):
                self.add('幂法则与求导的线性性','这是一个多项式。','逐项求导，常数项导数为零。',r"(x^n)'=nx^{n-1}",'可使用')
            out=s.simplify(s.diff(u,x))
            if out.has(s.Derivative):return
            self.status='在可导处，导数为 '+pretty(out)+'。'
            self.add('求导结果','已按变量 '+str(x)+' 做符号求导。','公式仅适用于可导处。根号端点、绝对值转折点和分母为零的点须另行检查。',tag='计算结果',result=tex(out))
        elif self.goal=='不定积分':
            if any(z.func in (s.exp,s.sin,s.cos,s.log) for z in u.atoms(s.Function)) and u.is_Mul:
                self.add('分部积分法','含三角、指数或对数函数的乘积可以考虑分部积分。','选择求导后变简单的部分作为 u，并让剩余部分 dv 易于积分。',r'\int u\,dv=uv-\int v\,du')
            for node in s.preorder_traversal(u):
                if (node.is_Function or node.is_Pow) and node.args[0].has(x) and node.args[0]!=x:
                    z=node.args[0]
                    self.add('换元积分法','可以把 '+pretty(z)+' 看作整体。','设 t = '+pretty(z)+'，检查是否能把剩余因子写成 dt，并消去原变量。',r'\int f(g(x))g\prime(x)\,dx=F(g(x))+C')
                    break
            if u.is_polynomial(x):self.add('幂函数积分公式','被积函数是多项式。','把每一项指数加一，再除以新指数。',r'\int x^n\,dx=\frac{x^{n+1}}{n+1}+C,\quad n\ne -1','可使用')
            if s.simplify(u*x)==1:
                self.status='在不穿过零点的区间上，原函数为 ln|'+str(x)+'| + C。'
                self.add('对数积分公式','分母是变量本身。','实数范围内应保留绝对值，不同连通区间上的常数可以不同。',r'\int\frac{dx}{x}=\ln|x|+C','计算结果',result=tex(s.log(s.Abs(x)))+'+C')
                return
            out=s.integrate(u,x)
            if out.has(s.Integral,s.Piecewise,s.I):
                self.status='尚未得到可直接使用的实值原函数，建议先分区间或换元。'
                return
            if out.has(s.log):
                for z in out.atoms(s.log):
                    arg=z.args[0]
                    if arg.is_real and not arg.is_positive:
                        out=out.subs(z,s.log(s.Abs(arg)))
            self.status='在表达式有定义且可导的区间，候选原函数为 '+pretty(out)+' + C。'
            self.add('微积分基本定理','对候选原函数求导，应当还原被积函数。','别漏掉积分常数 C。若存在间断点，请在各个区间上分别检验。',tag='候选结果',result=tex(out)+'+C')
        else:
            point=self.point.replace('∞','oo').replace('inf','oo')
            side=point[-1:] if len(point)>1 and point[-1:] in ('+','-') else ''
            if side:point=point[:-1]
            if point in ('oo','+oo','-oo'):
                z=-s.oo if point.startswith('-') else s.oo
                side='+' if z<0 else '-'
            else:
                z=Parser().expr(point)
                if z.free_symbols or z.is_real is not True:raise InputError('趋近值必须为实常量或 ±∞。')
            self.latex=tex(s.Limit(u,x,z,dir=side or '+-'))
            for g in self.guards:
                if g.free_symbols and g.free_symbols!={x}:raise InputError('带参极限请先确定参数范围。')
                if as_set(g,x) is None:raise InputError('暂时不能核对该极限的定义域，请先化简。')
            if any(n!=x for n in self.names):raise InputError('极限计算请先给参数赋具体值。')
            dirs=[side] if side else ['-','+']
            def available(direction):
                if z in (s.oo,-s.oo):
                    return self.domain.sup==s.oo if z==s.oo else self.domain.inf==-s.oo
                half=s.Interval.open(-s.oo,z) if direction=='-' else s.Interval.open(z,s.oo)
                return self.domain.intersect(half).closure.contains(z) is s.true
            if not all(available(k) for k in dirs):
                raise InputError('趋近方向不在定义域内。请明确单侧，例如 0+ 表示从右侧趋近。')
            if den.has(x):
                for direction in dirs:
                    m,n=s.limit(num,x,z,dir=direction),s.limit(den,x,z,dir=direction)
                    if (m==n==0) or (m in (s.oo,-s.oo) and n in (s.oo,-s.oo)):
                        self.add('洛必达法则','检测到 0/0 或无穷比无穷型。','逐侧确认去心邻域内两者可导、分母导数非零，且导数比的极限存在或趋于无穷。分子、分母分别求导。',r'\lim \frac{f}{g}=\lim\frac{f\prime}{g\prime}','需核对条件',result=tex(s.diff(num,x)/s.diff(den,x)))
                        break
            for tr in u.atoms(s.sin):
                if all(s.limit(tr.args[0],x,z,dir=k)==0 for k in dirs):
                    self.add('第一重要极限','正弦函数的自变量趋于零。','把正弦项与它的自变量配成比值，注意其余因子。',r'\lim_{t\to0}\frac{\sin t}{t}=1','可尝试')
                    break
            limits=[s.limit(u,x,z,dir=k) for k in dirs]
            if any(r.has(s.Limit,s.AccumBounds,s.zoo,s.nan,s.I) for r in limits):
                self.status='未得到单一实数或无穷极限，请检查振荡与定义域。'
                self.add('极限存在性','当前结果无法确定收敛值。','尝试取两列趋近点，比较函数值是否趋向不同结果。')
            elif len(limits)==2 and limits[0]!=limits[1]:
                self.status='左右极限不同，双侧极限不存在。'
                self.add('左右极限判别','双侧极限存在需要左右极限相等。','左侧为 '+pretty(limits[0]).replace('oo','∞')+'，右侧为 '+pretty(limits[1]).replace('oo','∞')+'。',tag='已验证')
            else:
                self.status='极限为 '+pretty(limits[0]).replace('oo','∞')+'。'
                self.add('左右极限判别' if len(limits)==2 else '单侧或无穷远极限','两侧的极限相同。' if len(limits)==2 else '已按指定方向计算。',self.status,tag='计算结果',result=tex(limits[0]))

def analyze(formula,assumptions='',goal='自动判断',variable='',point='0'):
    t=Tutor()
    t.prepare(formula,assumptions,goal,variable,point)
    try:
        if t.goal=='证明':t.prove()
        elif t.goal=='化简':t.simplify()
        elif t.goal=='解方程 / 不等式':t.solve()
        else:t.calculus()
    except (NotImplementedError,TypeError,PolynomialError,ZeroDivisionError):
        t.status='符号计算未完成。请简化公式或分步推理。'
    return t.finish()


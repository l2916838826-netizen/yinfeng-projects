import unittest
from engine import analyze, InputError, EXAMPLES

class FormulaTests(unittest.TestCase):
    def test_examples(self):
        for name,*args in EXAMPLES:
            with self.subTest(name=name):
                self.assertTrue(analyze(*args)['cards'])

    def test_typed_input(self):
        d=analyze(r'\frac{x^2-1}{x-1}')
        self.assertIn('x - 1!=0',d['guards'])
        self.assertIn('x + 1',d['status'])

    def test_proofs(self):
        for f,c in [('a² + b² ≥ 2ab',''),('a²+b²>=1/2','a+b=1'),
                    ('ln(x)<=x-1','x>0'),('exp(x)>=1+x',''),('sin²(x)+cos²(x)=1',''),
                    ('(x-1)^2>0','x!=1'),('(a+b)/2>=sqrt(ab)','a,b>=0'),
                    ('x+1/x>=2','x>0'),('x^2<=x','0<x<1')]:
            with self.subTest(f=f):
                self.assertIn('命题成立',analyze(f,c,'证明')['status'])

    def test_reject(self):
        for invalid in ('1/0','sqrt(-2)','x^10000000','(x+2','x.__class__',
                        '__import__("os")','x//2','x<=','x+1=5=0','ln(-3)'):
            with self.subTest(invalid=invalid),self.assertRaises(InputError):
                analyze(invalid)
        with self.assertRaises(InputError):analyze('x^2','x<0,x>0')
        with self.assertRaises(InputError):analyze('sqrt(x)','x<0')
        with self.assertRaises(InputError):analyze('x/x=1','x=0')

    def test_counter(self):
        for f in ('x+1/x>=2','(a+b)/2>=sqrt(ab)','x^2>0','(a+b)^2=a^2+b^2'):
            with self.subTest(f=f):
                self.assertIn('反例',analyze(f,'','证明')['status'])

    def test_solutions(self):
        for f,c,item in [('sqrt(x+2)=x','','{ 2 }'),('x^2=4','x<0','{ -2 }'),
                         ('(x^2-1)/(x-1)=2','','空集'),('x^2<9','','(-3, 3)'),
                         ('1/x>0','','(0, ∞)'),('x^2+1=0','','空集')]:
            with self.subTest(f=f):
                self.assertIn(item,analyze(f,c,'解方程 / 不等式')['status'])

    def test_carry_guards(self):
        d=analyze('(x^2-1)/(x-1)')
        nxt=d['cards'][0]['next']
        self.assertTrue(nxt)
        self.assertIn('空集',analyze(nxt+'=2',d['assumptions'])['status'])

    def test_calculus(self):
        for f,goal,point,text in [('x^2','求导','0','2·x'),
           ('sin(3x)/x','极限','0','极限为 3'),('1/x','极限','0','不存在'),
           ('1/x','极限','0+','∞'),('sqrt(x)','极限','0+','极限为 0'),
           ('1/x','不定积分','0','ln|x|'),('1/x','极限','∞','极限为 0')]:
            with self.subTest(f=f,goal=goal):
                self.assertIn(text,analyze(f,'',goal,'x',point)['status'])
        with self.assertRaises(InputError):analyze('sqrt(x)','','极限','x','0-')

if __name__=='__main__': unittest.main()


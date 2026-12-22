# 明理 · 数学推理助手

这是一个可离线运行的 Python 桌面程序。公开源码仓库不包含虚拟环境、打包产物和可执行文件，请按下方「使用 Python 源码」从源码启动。程序运行时不连接网络，也不需要账号或 API 密钥。

## 从一道题开始

1. 在「当前公式」输入 x + 1/x >= 2，目标选择「证明」，清空已知条件，按 Enter。
2. 程序会给出反例，并提示均值不等式的非负条件。点击「查看结论」检查整体判断。
3. 在已知条件中输入 x>0，再按 Enter。比较两次结果。此时可以应用均值不等式，也可以判断差式 (x-1)^2/x 的符号。
4. 点击左侧的「一元二次方程」，在零乘积定理下选择「带入下一步」查看分解式。点击「上一步」返回。
5. 「复制推理」复制完整结果，包含结论。记录只在本次程序运行期间保留。

## 可输入的例子

| 公式 | 已知条件 | 目标 | 变量或趋近值 |
| --- | --- | --- | --- |
| a²+b² ≥ 2ab | | 证明 | |
| a²+b² ≥ 1/2 | a+b=1 | 证明 | |
| (a+b)/2 ≥ sqrt(ab) | a,b>=0 | 证明 | |
| (a²+b²)(c²+d²) ≥ (ac+bd)² | | 证明 | |
| x²-5x+6=0 | x>2 | 解方程 / 不等式 | x |
| (x²-1)/(x-1) | | 化简 | x |
| sqrt(x+2)=x | | 解方程 / 不等式 | x |
| x²<9 | x>0 | 解方程 / 不等式 | x |
| sin(x²)*exp(x) | | 求导 | x |
| x*cos(x) | | 不定积分 | x |
| sin(3x)/x | | 极限 | x 趋近 0 |
| 1/x | | 极限 | x 趋近 0+ |

一条公式只写一个关系符。条件可以输入 0<x<1，也可以用逗号或分号分隔。数学变量默认是实数。未指定变量时优先 x，再按字母顺序选择。自动判断对大多数一元等式求解，对不等式侧重证明。需要求不等式的解集时，请手动选择「解方程 / 不等式」。

## 输入约定

- 使用单字母变量、theta、alpha、beta、gamma 或 delta。pi、π 和 e 是常数。xy 表示 x 与 y 的积。
- 支持 + - * / ^，也可写 2x、x²、x³。分母包含乘积或和时加括号，如 1/(2x)。
- 支持 sin、cos、tan、asin、acos、atan、sinh、cosh、ln、log、exp、abs、sqrt。函数参数请用圆括号。log 和 ln 均指自然对数，三角函数使用弧度。
- 可粘贴部分常用 LaTeX 片段，如 \frac{x^2-1}{x-1} 和 \sqrt{x}。没有实现完整 LaTeX 语法。
- 求导、积分和极限请写单个表达式。极限趋近值可写 0、0+、0-、pi、∞ 或 -∞。极限模式请清空已知条件。
- 有理数非整数次幂按非负底数处理。一般变量指数幂限定正底数，0^0 视为无定义。

## 能力范围

基于本地数学规则与 SymPy 做符号演算，适合常见实数初等代数、一元方程与有理不等式、部分恒等式和微积分。「可尝试」及「需核对条件」是思路提示；候选原函数请在各可导区间求导核验。程序会尝试代入简单反例，未找到反例不代表命题已证明。有参数或复杂多变量约束时可能只能给出方向，无法完全判定条件的一致性。暂不支持几何图形、自然语言题干、方程组或任意形式化证明。复杂计算超过 20 秒可拆分输入。

## 使用 Python 源码

已在 Windows 及 Python 3.13 环境测试。请使用带 Tk 的 Python，在源码目录运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

单元测试可用 `.\.venv\Scripts\python.exe -m unittest -v test_engine`。程序入口是 app.py，规则在 engine.py，输入语法在 notation.py，示例在 examples.py。可用以下方式在其他 Python 项目中获取建议。

```python
from engine import analyze
result = analyze('x+1/x >= 2', 'x>0', '证明', 'x')
print(result['status'])
for card in result['cards']:
    print(card['name'], card['why'], card['step'])
```

如需重新打包，可在虚拟环境中安装 pyinstaller 并运行 `python -m PyInstaller --onefile --windowed --name MathCoach --icon sigma.png --add-data "sigma.png;." app.py`。


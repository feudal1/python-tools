"""格林公式·偏心圆上的曲线积分 · 板书。句子下标 at 必须和 script.json 对齐。

纯公式板用 token ("t", tex, color)，mathtext fontset=cm。
第 03 章积分计算用 build 板整块累积（见 MATH_VIDEO.md「build 板书」）。

手核记录：
  P = e^x sin y - y³，Q = e^x cos y + x³
  ∂Q/∂x = e^x cos y + 3x²，∂P/∂y = e^x cos y - 3y² → 差 = 3(x²+y²)
  e^x sin y dx + e^x cos y dy = d(e^x sin y)，闭曲线贡献 0，与上面一致。
  D：(x-1)²+y² ≤ 1，极坐标 r ≤ 2cosθ，θ ∈ [-π/2, π/2]（半周期！）
  I = 3∫∫ r³ dr dθ = 3∫ 4cos⁴θ dθ = 12·(3π/8) = 9π/2   ← 题面真实值
  交叉验证：∬x² = π/4+π = 5π/4，∬y² = π/4 → 3·(3π/2) = 9π/2（sympy 同）
  参考解析的 9π = 把 ∫cos⁴θ 按整周期 3π/4 算（θ 范围翻倍的经典错）。
  变式（系数 ±2）：I = 6∬(x²+y²) = 6·3π/2 = 9π → 选 C。
  变式 x²+y²=2y（圆心 (0,1)）：同为 9π/2。
"""


def T(tex, color=None):
    return ("t", tex, color)


def build(m, CREAM, GOLD):
    RED = (232, 120, 112, 255)
    CYAN = (150, 214, 232, 255)
    return {
        "00": [
            {
                "at": 0,
                "step": "题目",
                "caption": "曲线积分 I，L：圆 x²+y²=2x 正向一周",
                "math": [
                    [T(r"I=\oint_L(e^{x}\sin y-y^{3})\,\mathrm{d}x+(e^{x}\cos y+x^{3})\,\mathrm{d}y")],
                    [T(r"3\pi,\quad 6\pi,\quad 9\pi,\quad 12\pi", GOLD)],
                ],
                "note": "参考答案标的是 C——先别信，算完再对",
            },
            {
                "at": 5,
                "step": "审题",
                "caption": "前半部分恰好是 e^x·sin y 的全微分",
                "math": [
                    [T(r"e^{x}\sin y\,\mathrm{d}x+e^{x}\cos y\,\mathrm{d}y=\mathrm{d}(e^{x}\sin y)")],
                    [T(r"\oint_L\mathrm{d}(e^{x}\sin y)=0", GOLD)],
                ],
                "note": "闭曲线上全微分积分为零——实际只剩 -y³dx + x³dy",
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "格林公式",
                "caption": "L 封闭、取正向，P、Q 光滑——直接用",
                "math": [
                    [T(r"\oint_L P\,\mathrm{d}x+Q\,\mathrm{d}y=\iint_D\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}x\mathrm{d}y", GOLD)],
                ],
                "note": "先 ∂Q/∂x 再减 ∂P/∂y，顺序不能反",
            },
            {
                "at": 2,
                "step": "算偏导",
                "caption": "两个偏导分别算，注意公共项",
                "rows": [
                    ("Q 对 x", [T(r"\dfrac{\partial Q}{\partial x}=e^{x}\cos y+3x^{2}")]),
                    ("P 对 y", [T(r"\dfrac{\partial P}{\partial y}=e^{x}\cos y-3y^{2}")]),
                ],
                "note": "e^x·cos y 是公共项",
            },
            {
                "at": 4,
                "step": "抵消",
                "caption": "公共项相消，剩下纯多项式",
                "math": [
                    [T(r"\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}=3x^{2}+3y^{2}", GOLD)],
                    [T(r"I=3\iint_D(x^{2}+y^{2})\,\mathrm{d}x\mathrm{d}y")],
                ],
                "note": "和「全微分积分为零」的观察一致",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "区域 D",
                "caption": "圆改写：圆心 (1, 0)，半径 1",
                "diagram": "offset_circle",
                "math": [
                    [T(r"(x-1)^{2}+y^{2}\leq 1", GOLD)],
                ],
                "note": "正向 = 逆时针，区域始终在左手边",
            },
            {
                "at": 3,
                "step": "极坐标",
                "caption": "边界 r = 2cosθ——过原点的圆",
                "diagram": "offset_polar",
                "math": [
                    [T(r"x=r\cos\theta,\quad y=r\sin\theta")],
                    [T(r"r^{2}\leq 2r\cos\theta\ \Rightarrow\ 0\leq r\leq 2\cos\theta", GOLD)],
                ],
                "note": "r 非负，所以必须 cosθ ≥ 0",
            },
            {
                "at": 5,
                "step": "定界",
                "caption": "θ 只扫半周期——本题第一坑",
                "diagram": "offset_half",
                "math": [
                    [T(r"-\dfrac{\pi}{2}\leq\theta\leq\dfrac{\pi}{2},\quad 0\leq r\leq 2\cos\theta", GOLD)],
                ],
                "note": "cosθ<0 的方向上没有区域",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "设积分",
                "caption": "极坐标下逐层积分",
                "math": [
                    [T(r"I=3\int_{-\pi/2}^{\pi/2}\mathrm{d}\theta\int_{0}^{2\cos\theta}r^{3}\mathrm{d}r")],
                ],
                "note": "被积函数 x²+y² 变成 r²，dA 变成 r dr dθ",
            },
            {
                "at": 2,
                "step": "内层代入",
                "caption": "r⁴/4 代上限 2cosθ 得 4cos⁴θ",
                "math": [
                    [T(r"\left.\dfrac{r^{4}}{4}\right|_{0}^{2\cos\theta}=4\cos^{4}\theta")],
                    [T(r"I=12\int_{-\pi/2}^{\pi/2}\cos^{4}\theta\,\mathrm{d}\theta", GOLD)],
                ],
                "note": "内层积完只剩 θ",
            },
            {
                "at": 4,
                "step": "降幂",
                "caption": "半角公式用两次，展开 cos⁴θ",
                "math": [
                    [T(r"\cos^{4}\theta=\left(\dfrac{1+\cos 2\theta}{2}\right)^{2}")],
                    [T(r"=\dfrac{3+4\cos 2\theta+\cos 4\theta}{8}")],
                ],
                "note": "cos2θ、cos4θ 在对称区间上积分为零",
            },
            {
                "at": 7,
                "step": "θ 积分",
                "caption": "三项里只剩常数项 3/8",
                "math": [
                    [T(r"\int_{-\pi/2}^{\pi/2}\cos^{4}\theta\,\mathrm{d}\theta=\dfrac{3}{8}\times\pi=\dfrac{3\pi}{8}", GOLD)],
                ],
                "note": "是半周期——整周期才算得出 3π/4",
            },
            {
                "at": 8,
                "step": "答案",
                "caption": "12 乘 3π/8",
                "math": [
                    [T(r"I=12\times\dfrac{3\pi}{8}=\dfrac{9\pi}{2}", GOLD)],
                ],
                "note": "按题面算出 9π/2——下一节对答案",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "对答案",
                "caption": "算出 9π/2——四个选项都没有",
                "math": [
                    [T(r"I=\dfrac{9\pi}{2}", GOLD)],
                ],
                "note": "四个选项 3π · 6π · 9π · 12π——差恰好一倍，先怀疑 θ 的范围",
            },
            {
                "at": 2,
                "step": "错因",
                "caption": "解析最后一步把 θ 当整周期积分了",
                "rows": [
                    ("错 · 整周期", [T(r"\int_{0}^{2\pi}\cos^{4}\theta\,\mathrm{d}\theta=\dfrac{3\pi}{4}\ \Rightarrow\ I=9\pi", RED)]),
                    ("对 · 半周期", [T(r"\int_{-\pi/2}^{\pi/2}\cos^{4}\theta\,\mathrm{d}\theta=\dfrac{3\pi}{8}\ \Rightarrow\ I=\dfrac{9\pi}{2}", GOLD)]),
                ],
                "note": "θ 多扫一倍，答案就大一倍——9π 是这么来的",
            },
            {
                "at": 5,
                "step": "验算",
                "caption": "平移到圆心，换个方法再算 x²+y² 的积分",
                "rows": [
                    ("分项", [T(r"\iint_D x^{2}\,\mathrm{d}A=\dfrac{5\pi}{4},\quad \iint_D y^{2}\,\mathrm{d}A=\dfrac{\pi}{4}")]),
                    ("乘 3", [T(r"3\times\left(\dfrac{5\pi}{4}+\dfrac{\pi}{4}\right)=\dfrac{9\pi}{2}", GOLD)]),
                ],
                "note": "u²、y² 各积出 π/4，面积积出 π（单位圆盘）",
            },
            {
                "at": 7,
                "step": "结论",
                "caption": "题面算出 9π/2；C 属于系数 ±2 的版本",
                "rows": [
                    ("本题题面", [T(r"I=\dfrac{9\pi}{2}", GOLD)]),
                    ("系数 ±2", [T(r"I=6\iint_D(x^{2}+y^{2})\,\mathrm{d}A=9\pi\ \Rightarrow\ C", CYAN)]),
                ],
                "note": "选项和答案对的是「-2y³、+2x³」版本——题目疑似漏印系数 2",
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "变式",
                "caption": "若系数为 ±2：被积函数变成 6(x²+y²)",
                "math": [
                    [T(r"I=\oint_L(e^{x}\sin y-2y^{3})\mathrm{d}x+(e^{x}\cos y+2x^{3})\mathrm{d}y")],
                    [T(r"=6\iint_D(x^{2}+y^{2})\,\mathrm{d}A=6\times\dfrac{3\pi}{2}=9\pi", GOLD)],
                ],
                "note": "此时才选 C——很可能就是命题本意",
            },
            {
                "at": 2,
                "step": "收获",
                "caption": "这道题教会三件事",
                "bullets": [
                    ("1", "全微分", "e^x·sin y dx + e^x·cos y dy = d(e^x·sin y)，闭曲线为零"),
                    ("2", "θ 范围", "过原点的圆 r=2cosθ，θ 只有半周期"),
                    ("3", "验算", "答案差一倍时，先查积分限和周期"),
                ],
            },
            {
                "at": 4,
                "step": "收尾",
                "caption": "下一页是题目页，暂停自己动手",
                "bullets": [
                    ("做", "三道题", "本题、±2 变式、去掉 e 项的经典版"),
                ],
                "note": "答案都在视频里——做完回头对",
            },
        ],
    }

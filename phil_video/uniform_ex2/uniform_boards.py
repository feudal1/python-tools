"""均匀分布与平方期望 · 板书。句子下标 at 必须和 script.json 对齐。

纯公式板用 token ("t", tex, color)，mathtext fontset=cm。
计算过程用 build 板整块累积（见 MATH_VIDEO.md「build 板书」）。

主题题 1 X~U(0,1)：E[X]=1/2，E[X²]=1/3，D(X)=1/3-1/4=1/12。
主题题 2 X~U(-1,2)：f=1/3，E[X]=(-1+2)/2=1/2，E[X²]=(1/3)·(8/3+1/3)=1，
D(X)=1-1/4=3/4，与 (b-a)²/12=9/12 一致。陷阱：(E[X])²=1/4 ≠ E[X²]=1/3。
一般式 E[X²]=(a²+ab+b²)/3。数值均已精确分数核验（sympy 交叉验证）。
变式 U(-2,2)：E[X]=0 → E[X²]=D(X)=4/3；U(0,2)：E[X²]=4/3，D=1/3；
课后 U(1,3)：E[X²]=13/3，D=1/3；E[X(1-X)]=1/2-1/3=1/6。
"""


def T(tex, color=None):
    return ("t", tex, color)


def build(m, CREAM, GOLD):
    """m 兼容 gauss 样板签名；实际用 T token。"""
    RED = (232, 120, 112, 255)
    CYAN = (150, 214, 232, 255)
    return {
        "00": [
            {
                "at": 0,
                "step": "题目",
                "caption": "两道均匀分布：求期望、平方期望与方差",
                "rows": [
                    ("题 1", [T(r"X\sim U(0,\ 1)")]),
                    ("求", [T(r"E[X],\ E[X^{2}],\ D(X)")]),
                    ("题 2", [T(r"X\sim U(-1,\ 2)")]),
                    ("求", [T(r"E[X^{2}],\ D(X)", GOLD)]),
                ],
                "note": "一道标准区间，一道带负数区间",
            },
            {
                "at": 4,
                "step": "动笔之前",
                "caption": "建议暂停视频，自己先做一遍",
                "bullets": [
                    ("停", "先自己做", "两道都不难，定义积分就够，做完再对答案"),
                ],
            },
            {
                "at": 5,
                "step": "考点",
                "caption": "两题串四个考点",
                "bullets": [
                    ("1", "密度函数", "矩形，高 1/(b-a)，面积恒为 1"),
                    ("2", "期望定义", "区间上的积分"),
                    ("3", "平方期望", "先平方，再平均"),
                    ("4", "方差", "E[X²] 减去 (E[X])²"),
                ],
            },
            {
                "at": 6,
                "step": "顺序陷阱",
                "caption": "两种运算，顺序不能换",
                "math": [
                    [T(r"(E[X])^{2}\ \neq\ E[X^{2}]", GOLD)],
                ],
                "note": "先平均再平方 ≠ 先平方再平均——今天的主线",
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "密度函数",
                "caption": "区间上恒定，图像是矩形",
                "diagram": "pdf_rect",
                "math": [
                    [T(r"f(x)=\dfrac{1}{b-a},\quad a\leq x\leq b")],
                ],
                "note": "落点处处等可能 · 区间外密度为 0",
            },
            {
                "at": 3,
                "step": "归一条件",
                "caption": "概率就是面积，总面积必须是 1",
                "diagram": "pdf_unit",
                "math": [
                    [T(r"\int_{-\infty}^{\infty}f(x)\,\mathrm{d}x=1", GOLD)],
                ],
                "note": "高 × 宽 = 1/(b-a) × (b-a) = 1",
            },
            {
                "at": 5,
                "step": "题 1 的密度",
                "caption": "宽度 1，高度也是 1",
                "diagram": "pdf_unit",
                "math": [
                    [T(r"f(x)=1,\quad 0\leq x\leq 1", GOLD)],
                ],
                "note": "题 1 全程在这块高度为 1 的矩形里",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "期望定义",
                "caption": "x 乘密度，区间上积分",
                "build": [
                    {"at": 0, "math": [[T(r"E[X]=\int_{-\infty}^{\infty}x\,f(x)\,\mathrm{d}x")]]},
                    {"at": 2, "math": [[T(r"=\int_{0}^{1}x\times 1\,\mathrm{d}x")]]},
                    {"at": 3, "math": [[T(r"=\left[\dfrac{x^{2}}{2}\right]_{0}^{1}=\dfrac{1}{2}", GOLD)]]},
                ],
                "note": "题 1 答案：E[X] = 1/2",
            },
            {
                "at": 4,
                "step": "几何意义",
                "caption": "均匀分布的期望 = 区间中点",
                "diagram": "mid_point",
                "math": [
                    [T(r"E[X]=\dfrac{a+b}{2}", GOLD)],
                ],
                "note": "两端点的平均，以后可以直接用",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "平方期望定义",
                "caption": "把 x 换成 x²，其余不变",
                "build": [
                    {"at": 0, "math": [[T(r"E[X^{2}]=\int_{-\infty}^{\infty}x^{2}\,f(x)\,\mathrm{d}x")]]},
                    {"at": 2, "math": [[T(r"=\int_{0}^{1}x^{2}\times 1\,\mathrm{d}x")]]},
                    {"at": 4, "math": [[T(r"=\left[\dfrac{x^{3}}{3}\right]_{0}^{1}")]]},
                    {"at": 5, "math": [[T(r"E[X^{2}]=\dfrac{1}{3}", GOLD)]]},
                ],
                "note": "先平方，再平均——顺序在这里",
            },
            {
                "at": 6,
                "step": "顺序对比",
                "caption": "先平方再平均 ≠ 先平均再平方",
                "rows": [
                    ("先平方", [T(r"E[X^{2}]=\dfrac{1}{3}", GOLD)]),
                    ("先平均", [T(r"(E[X])^{2}=\dfrac{1}{4}", RED)]),
                ],
                "note": "数值不同——考试最常见的一个坑",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "方差公式",
                "caption": "平方期望减去平均平方",
                "build": [
                    {"at": 0, "math": [[T(r"D(X)=E[X^{2}]-(E[X])^{2}")]]},
                    {"at": 2, "math": [[T(r"=\dfrac{1}{3}-\dfrac{1}{4}")]]},
                    {"at": 3, "math": [[T(r"=\dfrac{4}{12}-\dfrac{3}{12}=\dfrac{1}{12}", GOLD)]]},
                ],
                "note": "题 1 答案齐了：E[X]=1/2，E[X²]=1/3，D(X)=1/12",
            },
            {
                "at": 4,
                "step": "一般公式",
                "caption": "均匀分布方差：宽度的平方除以 12",
                "math": [
                    [T(r"D(X)=\dfrac{(b-a)^{2}}{12}", GOLD)],
                ],
                "note": "宽 1 → 1/12，与积分结果一致，选择填空直接用",
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "题 2 · 完整计算",
                "caption": "区间 [-1, 2]，带负数也不怕",
                "build_cols": 2,
                "build": [
                    {"at": 0, "math": [[T(r"f(x)=\dfrac{1}{3},\quad -1\leq x\leq 2")]]},
                    {"at": 2, "math": [[T(r"E[X]=\dfrac{-1+2}{2}=\dfrac{1}{2}")]]},
                    {"at": 5, "math": [[T(r"E[X^{2}]=\dfrac{1}{3}\int_{-1}^{2}x^{2}\,\mathrm{d}x")]]},
                    {"at": 7, "math": [[T(r"=\dfrac{1}{3}\left[\dfrac{x^{3}}{3}\right]_{-1}^{2}")]]},
                    {"at": 9, "math": [[T(r"=\dfrac{1}{3}\times\left(\dfrac{8}{3}+\dfrac{1}{3}\right)=\dfrac{1}{3}\times 3")]]},
                    {"at": 10, "math": [[T(r"E[X^{2}]=1", GOLD)]]},
                    {"at": 11, "math": [[T(r"D(X)=1-\dfrac{1}{4}=\dfrac{3}{4}", GOLD)]]},
                    {"at": 12, "math": [[T(r"\dfrac{(b-a)^{2}}{12}=\dfrac{9}{12}=\dfrac{3}{4}", CYAN)]]},
                ],
                "note": "平方之后没有负数——平方期望必为正，方差必为正",
            },
        ],
        "06": [
            {
                "at": 0,
                "step": "陷阱对比",
                "caption": "两个数，别再混",
                "rows": [
                    ("先平均再平方", [T(r"(E[X])^{2}=\dfrac{1}{4}", RED)]),
                    ("先平方再平均", [T(r"E[X^{2}]=\dfrac{1}{3}", GOLD)]),
                ],
                "note": "两者之差 1/12，恰好就是方差 D(X)",
            },
            {
                "at": 3,
                "step": "一般区间",
                "caption": "a 到 b 的平方期望，也是一次积分",
                "math": [
                    [T(r"E[X^{2}]=\dfrac{a^{2}+ab+b^{2}}{3}", GOLD)],
                ],
                "note": "配上方差 (b-a)²/12，均匀分布三件套齐了",
            },
            {
                "at": 7,
                "step": "对称区间",
                "caption": "区间关于 0 对称时",
                "math": [
                    [T(r"E[X]=0\ \Rightarrow\ D(X)=E[X^{2}]", CYAN)],
                ],
                "note": "期望为 0，平方期望直接就是方差",
            },
        ],
    }

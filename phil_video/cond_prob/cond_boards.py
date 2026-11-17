"""条件概率命题真假判定 · 板书。句子下标 at 必须和 script.json 对齐。

题目：A、B 为随机事件，0<P(B)<1，四个条件概率命题找假命题。
答案 D（A/B/C 真，D 假）。结论与恒等式均已穷举小样本空间精确分数核验：
- A: P(A|B)>P(A) ⟺ P(AB)>P(A)P(B) ⟹ P(Ā B̄)>P(Ā)P(B̄)（同乘正数 P(B̄)）
- B: 全概率移项，P(A)P(B̄)=P(A|B̄)P(B̄)，同除即得
- C: P(A|B)−P(A)=P(B̄)[P(A|B)−P(A|B̄)]>0（加权平均夹逼）
- D: 条件 ⟺ P(A)>P(B)−P(AB) ⟺ P(A)+P(AB)>P(B)，推不出 P(A)>P(B)；
  反例 A=B={正面}（均匀硬币）：条件 1>0 成立，P(A)=P(B)=1/2 结论假
对偶差恒等式：P(Ā B̄)−P(Ā)P(B̄)=P(AB)−P(A)P(B)（两次取补同号）；
P(A B̄)−P(A)P(B̄)=−[P(AB)−P(A)P(B)]（一次取补反号）。
变式：P(A|B)<P(A) 时写对偶不等式（答案不写入板书）。
"""


def T(tex, color=None):
    return ("t", tex, color)


def build(m, CREAM, GOLD):
    """m 兼容 gauss 样板签名；实际用 T token。"""
    RED = (232, 120, 112, 255)
    return {
        "00": [
            {
                "at": 0,
                "step": "题目",
                "caption": "A、B 为随机事件，只有一个假命题",
                "rows": [
                    ("设", [T(r"A,\ B:\ 0<P(B)<1")]),
                    ("A", [T(r"P(A\mid B)>P(A)\ \Rightarrow\ P(\bar{A}\mid\bar{B})>P(\bar{A})")]),
                    ("B", [T(r"P(A\mid B)=P(A)\ \Rightarrow\ P(A\mid\bar{B})=P(A)")]),
                    ("C", [T(r"P(A\mid B)>P(A\mid\bar{B})\ \Rightarrow\ P(A\mid B)>P(A)")]),
                    ("D", [T(r"P(A\mid A\cup B)>P(\bar{A}\mid A\cup B)\ \Rightarrow\ P(A)>P(B)")]),
                ],
                "note": "判真假，只需要定义和全概率",
            },
            {
                "at": 4,
                "step": "动笔之前",
                "caption": "建议暂停视频，自己先判断一遍",
                "bullets": [
                    ("停", "先自己做", "四个命题逐个判真假，假命题要给反例"),
                ],
            },
            {
                "at": 5,
                "step": "工具",
                "caption": "三件工具，全课反复用",
                "bullets": [
                    ("1", "条件概率", "交除以条件，分母 P(B) 恒为正"),
                    ("2", "全概率", "P(A) 拆成 B 与 B 补的两份加权和"),
                    ("3", "对立事件", "B 与 B 的补都能取条件：这就是 0<P(B)<1"),
                ],
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "定义",
                "caption": "条件概率 = 交的概率 ÷ 条件的概率",
                "math": [
                    [T(r"P(A\mid B)=\dfrac{P(AB)}{P(B)}")],
                ],
                "note": "0 < P(B) < 1：分母恒为正，分子分母都良定义",
            },
            {
                "at": 2,
                "step": "乘法保号",
                "caption": "比较大小，先化成乘积",
                "build": [
                    {"at": 2, "math": [[T(r"P(A\mid B)>P(A)")]]},
                    {"at": 3, "math": [[T(r"\Leftrightarrow\ P(AB)>P(A)\,P(B)", GOLD)]]},
                ],
                "note": "两边同乘正数 P(B)，不等号不改向",
            },
            {
                "at": 4,
                "step": "全概率",
                "caption": "按 B 与 B 的补拆成加权和",
                "build": [
                    {"at": 4, "math": [[T(r"P(A)=P(AB)+P(A\bar{B})")]]},
                    {"at": 5, "math": [[T(r"=P(A\mid B)P(B)+P(A\mid\bar{B})P(\bar{B})", GOLD)]]},
                ],
                "note": "权重 P(B) 与 P(B) 的补都严格在 0 与 1 之间——平均必落在两端之间",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "选项 A · 假设",
                "caption": "化成乘积，再看对立事件的交",
                "build": [
                    {"at": 0, "math": [[T(r"P(A\mid B)>P(A)")]]},
                    {"at": 1, "math": [[T(r"\Leftrightarrow\ P(AB)>P(A)\,P(B)", GOLD)]]},
                    {"at": 2, "math": [[T(r"P(\bar{A}\,\bar{B})=1-P(A\cup B)")]]},
                ],
                "note": "交的补 = 并的补（对偶律）；两边同乘正数 P(B) 不改向",
            },
            {
                "at": 4,
                "step": "选项 A · 推进",
                "caption": "展开、代入假设、因式分解",
                "build": [
                    {"at": 4, "math": [[T(r"P(\bar{A}\,\bar{B})=1-P(A)-P(B)+P(AB)")]]},
                    {"at": 5, "math": [[T(r">1-P(A)-P(B)+P(A)\,P(B)")]]},
                    {"at": 6, "math": [[T(r"=(1-P(A))(1-P(B))=P(\bar{A})\,P(\bar{B})")]]},
                    {"at": 7, "math": [[T(r"\Rightarrow\ P(\bar{A}\mid\bar{B})>P(\bar{A})", GOLD)]]},
                ],
                "note": "两边除以正数 P(B) 的补，即得结论",
            },
            {
                "at": 8,
                "step": "判定 A",
                "caption": "选项 A：真命题",
                "math": [
                    [T(r"P(AB)>P(A)\,P(B)\ \Rightarrow\ P(\bar{A}\mid\bar{B})>P(\bar{A})", GOLD)],
                ],
                "note": "B 促进 A，同一个差也促进 A 的补与 B 的补",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "选项 B · 证明",
                "caption": "代入全概率，移项后同除",
                "build": [
                    {"at": 0, "math": [[T(r"P(A\mid B)=P(A)\ \Leftrightarrow\ P(AB)=P(A)\,P(B)")]]},
                    {"at": 2, "math": [[T(r"P(A)=P(A)P(B)+P(A\mid\bar{B})P(\bar{B})")]]},
                    {"at": 3, "math": [[T(r"P(A)\,P(\bar{B})=P(A\mid\bar{B})P(\bar{B})")]]},
                    {"at": 4, "math": [[T(r"\Rightarrow\ P(A\mid\bar{B})=P(A)", GOLD)]]},
                ],
                "note": "移项合并出 P(A)×P(B) 的补，再同除正数 P(B) 的补",
            },
            {
                "at": 5,
                "step": "判定 B",
                "caption": "选项 B：真命题",
                "math": [
                    [T(r"P(A\mid B)=P(A)\ \Rightarrow\ P(A\mid\bar{B})=P(A)", GOLD)],
                ],
                "note": "一侧独立，另一侧也独立——B 不提供关于 A 的信息",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "选项 C · 作差",
                "caption": "作差，把全概率公式代进去",
                "build": [
                    {"at": 0, "math": [[T(r"P(A\mid B)>P(A\mid\bar{B})")]]},
                    {"at": 2, "math": [[T(r"P(A\mid B)-P(A)")], [T(r"=P(A\mid B)-P(A\mid B)P(B)-P(A\mid\bar{B})P(\bar{B})")]]},
                ],
                "note": "无条件概率 = 两个条件概率的加权和",
            },
            {
                "at": 3,
                "step": "选项 C · 提取",
                "caption": "提出公因式 P(B) 的补",
                "build": [
                    {"at": 3, "math": [[T(r"=P(\bar{B})\left[P(A\mid B)-P(A\mid\bar{B})\right]")]]},
                    {"at": 4, "math": [[T(r">0")]]},
                    {"at": 5, "math": [[T(r"\Rightarrow\ P(A\mid B)>P(A)", GOLD)]]},
                ],
                "note": "括号内为正（条件），P(B) 的补为正——正乘正为正",
            },
            {
                "at": 6,
                "step": "判定 C",
                "caption": "加权平均，被夹在两端之间",
                "math": [
                    [T(r"P(A\mid\bar{B})<P(A)<P(A\mid B)", GOLD)],
                ],
                "note": "选项 C：真命题——大的那头大过平均，小的那头小过平均",
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "选项 D · 条件",
                "caption": "并集内部：A 占一块，B 独占一块",
                "diagram": "venn_union",
                "math": [
                    [T(r"P(A\mid A\cup B)>P(\bar{A}\mid A\cup B)")],
                ],
                "note": "P(A∪B) ≥ P(B) > 0，两边同乘并集概率，不改向",
            },
            {
                "at": 3,
                "step": "条件化简",
                "caption": "右端是并集里 B 独有的那一块",
                "build": [
                    {"at": 3, "math": [[T(r"A\cap(A\cup B)=A,\quad \bar{A}\cap(A\cup B)=\bar{A}B")]]},
                    {"at": 5, "math": [[T(r"P(\bar{A}B)=P(B)-P(AB)")]]},
                    {"at": 6, "math": [[T(r"\Rightarrow\ P(A)>P(B)-P(AB)")]]},
                    {"at": 7, "math": [[T(r"\Leftrightarrow\ P(A)+P(AB)>P(B)", RED)]]},
                ],
                "note": "多出公共部分 AB 一项——撑不到 P(A) 大于 P(B)",
            },
            {
                "at": 8,
                "step": "反例",
                "caption": "掷一次均匀硬币，A 与 B 都取「正面」",
                "build": [
                    {"at": 8, "math": [[T(r"A=B=\{H\},\quad P(H)=\dfrac{1}{2}")]]},
                    {"at": 10, "math": [[T(r"P(A\mid A\cup B)=1>0=P(\bar{A}\mid A\cup B)")]]},
                    {"at": 11, "math": [[T(r"P(A)=P(B)=\dfrac{1}{2}", RED)]]},
                ],
                "note": "条件成立（1 大于 0），结论不成立（两边相等）",
            },
            {
                "at": 12,
                "step": "答案",
                "caption": "假命题是 D",
                "rows": [
                    ("条件", [T(r"P(A\mid A\cup B)>P(\bar{A}\mid A\cup B)", GOLD)]),
                    ("结论", [T(r"P(A)>P(B)", RED)]),
                ],
                "note": "反例一击致命：A 与 B 相同且概率居中时，条件恒真、结论恒假",
            },
        ],
        "06": [
            {
                "at": 0,
                "step": "四个判定",
                "caption": "答案：D",
                "bullets": [
                    ("A", "真", "乘积比较，对偶事件同样成立"),
                    ("B", "真", "一侧独立，另一侧也独立"),
                    ("C", "真", "加权平均被夹在中间"),
                    ("D", "假", "条件多出公共项；A=B 即反例"),
                ],
            },
            {
                "at": 5,
                "step": "本质",
                "caption": "同一个差，统治四条命题",
                "math": [
                    [T(r"P(AB)-P(A)\,P(B)", GOLD)],
                ],
                "note": "差为正 = B 的发生让 A 更容易（比独立更「亲」）",
            },
            {
                "at": 7,
                "step": "对偶差",
                "caption": "两次取补同号，一次取补反号",
                "rows": [
                    ("同号", [T(r"P(\bar{A}\,\bar{B})-P(\bar{A})P(\bar{B})=P(AB)-P(A)\,P(B)")]),
                    ("反号", [T(r"P(A\,\bar{B})-P(A)P(\bar{B})=-\left[P(AB)-P(A)\,P(B)\right]")]),
                ],
                "note": "选项 A 的证明，本质就是第一条恒等式",
            },
        ],
    }

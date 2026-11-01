"""矩阵基础·解矩阵方程 AX=B · 板书。句子下标 at 必须和 script.json 对齐。

mathtext 没有矩阵环境，矩阵用 token ("M", rows, color, delim) 表示，
由 make_clear.render_matrix 画括号；纯公式 token 是 ("t", tex, color)。

主题 A=[[2,1],[1,1]]，B=[[1,2],[3,4]]：X=A逆B=[[-2,-2],[5,6]]。
变式：右乘 BA逆=[[-1,3],[-1,5]]；XA=B 型 → X=BA逆。
课后一 A=[[1,2],[2,5]]（|A|=1）→ X=A逆B=[[-1,2],[1,0]]；
课后二 B=diag(2,3) → X=BA逆=[[2,-2],[-3,6]]。数值均已手核。
"""

A_M = [["2", "1"], ["1", "1"]]
B_M = [["1", "2"], ["3", "4"]]
AINV_M = [["1", "-1"], ["-1", "2"]]
X_M = [["-2", "-2"], ["5", "6"]]
BA_M = [["-1", "3"], ["-1", "5"]]


def T(tex, color=None):
    return ("t", tex, color)


def M(rows, color=None, delim="bracket"):
    return ("M", rows, color, delim)


def build(m, CREAM, GOLD):
    """m 兼容 gauss 样板签名；实际用 T/M token。"""
    RED = (232, 120, 112, 255)
    return {
        "00": [
            {
                "at": 0,
                "step": "题目",
                "caption": "给 A、B，求满足 AX=B 的矩阵 X",
                "math": [
                    [T(r"AX=B,"), M(A_M), T(","), M(B_M)],
                ],
                "note": "A、B 都是二阶方阵，X 是未知矩阵",
            },
            {
                "at": 2,
                "step": "动笔之前",
                "caption": "建议暂停视频，自己先做一遍",
                "bullets": [
                    ("停", "先自己做", "做完再回来对答案，印象最深"),
                ],
            },
            {
                "at": 3,
                "step": "考点",
                "caption": "一题串三个高频考点",
                "bullets": [
                    ("1", "行列式", "判断 A 是否可逆"),
                    ("2", "逆矩阵", "二阶十二字口诀"),
                    ("3", "矩阵乘法", "左行 × 右列"),
                ],
            },
            {
                "at": 4,
                "step": "易错点",
                "caption": "矩阵乘法不满足交换律",
                "math": [
                    [T(r"AX=B\ \Rightarrow\ X=A^{-1}B", GOLD)],
                ],
                "note": "两边同乘 A逆，且必须是左乘，不是右乘",
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "Step 1",
                "caption": "先算行列式：主对角相乘，减副对角相乘",
                "math": [
                    [T(r"|A|="), M(A_M, delim="det")],
                ],
                "note": "行列式是一个数，不是矩阵",
            },
            {
                "at": 2,
                "step": "代入",
                "caption": "2×1 − 1×1 = 1",
                "math": [
                    [T(r"|A|=2\times 1-1\times 1=1", GOLD)],
                ],
                "note": "主对角 2·1，副对角 1·1，相减",
            },
            {
                "at": 3,
                "step": "结论",
                "caption": "|A| = 1 ≠ 0：A 可逆",
                "rows": [
                    ("行列式", [T(r"|A|=1\neq 0", GOLD)]),
                    ("判断", [T(r"A^{-1}\ \mathrm{exists}")]),
                ],
                "note": "可逆 ⇒ 方程 AX=B 有唯一解",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "Step 2",
                "caption": "二阶求逆十二字诀",
                "bullets": [
                    ("1", "主对角互换", "a 与 d 换位置"),
                    ("2", "副对角变号", "b 与 c 添负号"),
                    ("3", "除以行列式", "整体除以 |A|"),
                ],
            },
            {
                "at": 3,
                "step": "代入",
                "caption": "主对角 (2,1)→(1,2)，副对角 (1,1)→(-1,-1)",
                "math": [
                    [T(r"A="), M(A_M), T(r"\longrightarrow"), M(AINV_M, GOLD)],
                ],
                "note": "|A| = 1，除以 1 结果不变",
            },
            {
                "at": 5,
                "step": "结果",
                "caption": "A 的逆矩阵",
                "math": [
                    [T(r"A^{-1}="), M(AINV_M, GOLD)],
                    [T(r"A\,A^{-1}=E")],
                ],
                "note": "可顺手验证：A 乘 A逆 等于单位矩阵",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "Step 3",
                "caption": "X = A逆B，左行乘右列",
                "math": [
                    [T(r"X=A^{-1}B="), M(AINV_M), M(B_M)],
                ],
                "note": "左矩阵的行 × 右矩阵的列",
            },
            {
                "at": 2,
                "step": "左上 x₁₁",
                "caption": "A逆 第 1 行 × B 第 1 列",
                "math": [
                    [T(r"x_{11}=1\times 1+(-1)\times 3=-2", GOLD)],
                ],
            },
            {
                "at": 3,
                "step": "右上 x₁₂",
                "caption": "A逆 第 1 行 × B 第 2 列",
                "math": [
                    [T(r"x_{12}=1\times 2+(-1)\times 4=-2", GOLD)],
                ],
            },
            {
                "at": 4,
                "step": "左下 x₂₁",
                "caption": "A逆 第 2 行 × B 第 1 列",
                "math": [
                    [T(r"x_{21}=(-1)\times 1+2\times 3=5", GOLD)],
                ],
            },
            {
                "at": 5,
                "step": "右下 x₂₂",
                "caption": "A逆 第 2 行 × B 第 2 列",
                "math": [
                    [T(r"x_{22}=(-1)\times 2+2\times 4=6", GOLD)],
                ],
            },
            {
                "at": 6,
                "step": "结果",
                "caption": "四个元素合起来",
                "math": [
                    [T(r"X="), M(X_M, GOLD)],
                ],
                "note": "每个元素 = 左行对应乘右列再相加",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "验算",
                "caption": "A 乘 X，逐元素核对",
                "math": [
                    [T(r"AX="), M(A_M), M(X_M), T(r"="), M([["-4+5", "-4+6"], ["-2+5", "-2+6"]])],
                ],
                "note": "别急着交卷，乘回去看等不等于 B",
            },
            {
                "at": 3,
                "step": "核对",
                "caption": "逐元素等于 B，验算通过",
                "math": [
                    [T(r"AX=B", GOLD)],
                ],
            },
            {
                "at": 4,
                "step": "陷阱",
                "caption": "右乘 BA逆 得到的是另一个矩阵",
                "rows": [
                    ("左乘", [M(X_M, GOLD)]),
                    ("右乘", [M(BA_M, RED)]),
                ],
                "note": "X=A逆B=[-2,-2;5,6]，BA逆=[-1,3;-1,5]，不相等",
            },
            {
                "at": 6,
                "step": "XA=B 型",
                "caption": "X 在左边，就从右边乘 A逆",
                "math": [
                    [T(r"XA=B\ \Rightarrow\ X=BA^{-1}", GOLD)],
                ],
                "note": "左乘还是右乘，看 X 在等式哪一边",
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "总结",
                "caption": "解 AX=B，四步走",
                "bullets": [
                    ("1", "算行列式", "|A|≠0 才可逆"),
                    ("2", "口诀求 A逆", "十二字诀"),
                    ("3", "左乘算 X", "左行 × 右列"),
                    ("4", "验算", "乘回去核对 AX=B"),
                ],
            },
            {
                "at": 2,
                "step": "口诀",
                "caption": "二阶求逆十二字诀",
                "bullets": [
                    ("诀", "主对角互换 · 副对角变号", "再除以行列式，一步到位"),
                ],
            },
            {
                "at": 3,
                "step": "高阶另解",
                "caption": "三阶以上：初等行变换",
                "math": [
                    [T(r"(A\mid B)\longrightarrow(E\mid X)", GOLD)],
                ],
                "note": "A、B 并排，左边化成单位矩阵 E，右边就是 X",
            },
        ],
    }

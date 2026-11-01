"""矩阵基础·解矩阵方程 AX=B · 板书。句子下标 at 必须和 script.json 对齐。

mathtext 没有矩阵环境，矩阵用 token ("M", rows, color, delim, bar_after) 表示，
由 make_clear.render_matrix 画括号；bar_after=N 在第 N 列后画分隔竖线（增广矩阵）。
纯公式 token 是 ("t", tex, color)。

计算过程用 build 板：整块计算在同一张板上逐句累积（见 MATH_VIDEO.md「build 板书」），
每行写一步，题目（第一个状态）从头到尾留在板上。build_cols=2 分左右两栏。

主题 A=[[2,1],[1,1]]，B=[[1,2],[3,4]]：X=A逆B=[[-2,-2],[5,6]]。
求逆用常规方法（初等行变换）：(A|E) 经 r1↔r2 → r2-2r1 → r2×(-1) → r1-r2
化为 (E|A逆)，A逆=[[1,-1],[-1,2]]，与二阶口诀结果一致。
变式：右乘 BA逆=[[-1,3],[-1,5]]；XA=B 型 → X=BA逆。
课后一 A=[[1,2],[2,5]]（|A|=1）→ X=A逆B=[[-1,2],[1,0]]；
课后二 B=diag(2,3) → X=BA逆=[[2,-2],[-3,6]]。数值均已手核。
"""

A_M = [["2", "1"], ["1", "1"]]
B_M = [["1", "2"], ["3", "4"]]
AINV_M = [["1", "-1"], ["-1", "2"]]
X_M = [["-2", "-2"], ["5", "6"]]
BA_M = [["-1", "3"], ["-1", "5"]]

# (A|E) 行变换的五个状态（左 2 列是 A，右 2 列是 E；最后一个是 (E|A逆)）
AE0 = [["2", "1", "1", "0"], ["1", "1", "0", "1"]]
AE1 = [["1", "1", "0", "1"], ["2", "1", "1", "0"]]
AE2 = [["1", "1", "0", "1"], ["0", "-1", "1", "-2"]]
AE3 = [["1", "1", "0", "1"], ["0", "1", "-1", "2"]]
AE4 = [["1", "0", "1", "-1"], ["0", "1", "-1", "2"]]


def T(tex, color=None):
    return ("t", tex, color)


def M(rows, color=None, delim="bracket", bar_after=None):
    return ("M", rows, color, delim, bar_after)


def build(m, CREAM, GOLD):
    """m 兼容 gauss 样板签名；实际用 T/M token。"""
    RED = (232, 120, 112, 255)
    CYAN = (150, 214, 232, 255)
    DIM = (176, 184, 204, 255)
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
                    ("2", "逆矩阵", "常规方法：初等行变换"),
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
                "caption": "行列式：主对角相乘，减去副对角相乘",
                "build": [
                    {"at": 0, "math": [[T(r"|A|="), M(A_M, delim="det")]]},
                    {"at": 2, "math": [[T(r"|A|=2\times 1-1\times 1=1", GOLD)]]},
                    {"at": 3, "math": [[T(r"|A|=1\neq 0", CYAN)]]},
                ],
                "note": "行列式是一个数；|A|≠0 就可逆，方程 AX=B 有唯一解",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "Step 2 · 常规方法",
                "caption": "初等行变换求 A逆：A 右边拼 E，把左边化成 E",
                "build_cols": 2,
                "build": [
                    {"at": 0, "math": [[T(r"(A\mid E)="), M(AE0, bar_after=2)]]},
                    {"at": 2, "math": [[T(r"r_1\leftrightarrow r_2:", CYAN), M(AE1, bar_after=2)]]},
                    {"at": 3, "math": [[T(r"r_2-2r_1:", CYAN), M(AE2, bar_after=2)]]},
                    {"at": 4, "math": [[T(r"r_2\times(-1):", CYAN), M(AE3, bar_after=2)]]},
                    {"at": 5, "math": [[T(r"r_1-r_2:", CYAN), M(AE4, bar_after=2)]]},
                    {"at": 6, "math": [[T(r"A^{-1}="), M(AINV_M, GOLD)]]},
                ],
                "note": "左边化成 E，右边跟着变出来的就是 A逆 —— 三阶以上同样照做",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "Step 3 · 左行乘右列",
                "caption": "X = A逆B，左行 × 右列，逐个元素算",
                "build": [
                    {"at": 0, "math": [[T(r"X=A^{-1}B="), M(AINV_M), M(B_M)]]},
                    {"at": 2, "math": [[T(r"x_{11}=1\times 1+(-1)\times 3=-2", GOLD)]]},
                    {"at": 3, "math": [[T(r"x_{12}=1\times 2+(-1)\times 4=-2", GOLD)]]},
                    {"at": 4, "math": [[T(r"x_{21}=(-1)\times 1+2\times 3=5", GOLD)]]},
                    {"at": 5, "math": [[T(r"x_{22}=(-1)\times 2+2\times 4=6", GOLD)]]},
                    {"at": 6, "math": [[T(r"X="), M(X_M, GOLD)]]},
                ],
                "note": "每个元素 = A逆 的第 i 行 × B 的第 j 列，再相加",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "验算",
                "caption": "A 乘 X，逐行核对",
                "build": [
                    {"at": 0, "math": [[T(r"AX="), M(A_M), M(X_M)]]},
                    {"at": 1, "math": [[T(r"="), M([["-4+5", "-4+6"], ["-2+5", "-2+6"]])]]},
                    {
                        "at": 3,
                        "math": [
                            [T(r"="), M(B_M, CYAN)],
                            [T(r"AX=B", GOLD)],
                        ],
                    },
                ],
                "note": "别急着交卷，乘回去看等不等于 B",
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
                    ("2", "行变换求 A逆", "A 右边拼 E，左边化成 E"),
                    ("3", "左乘算 X", "左行 × 右列"),
                    ("4", "验算", "乘回去核对 AX=B"),
                ],
            },
            {
                "at": 2,
                "step": "求逆统一套路",
                "caption": "低阶高阶都是它：初等行变换",
                "math": [
                    [T(r"(A\mid E)\longrightarrow(E\mid A^{-1})", GOLD)],
                ],
                "note": "右边拼 E，行变换把左边化成 E，右边就是 A逆，还能顺带解方程组",
            },
        ],
    }

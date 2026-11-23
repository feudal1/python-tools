"""高斯公式深讲 · 通量定理是怎么造出来的 · 板书。句子下标 at 必须和 script.json 对齐。

复用 green_deep 的示意图：surface_ball / point_source / grid_cancel / hole_region /
hole_cut / charge_body / vortex_field。无 3D 专用图时用 2D 示意+板书补。

手核记录：
  题一 Σ: r=2 球外侧, ∯ x³dydz+y³dzdx+z³dxdy。div=3r²,
      I = 3·∭r²dV = 3·4π·(2⁵/5) = 384π/5。
  题二 Σ: z=√(4−x²−y²) 上侧, F=(x,y,z)。盖 z=0 圆盘下侧, div=3,
      I = 3·(2π·2³/3) − 0 = 16π。
  题三 Σ: 2x²+3y²+z²=4 外侧, F=r/r³。div=0 (r≠0), 挖小球 → I=4π。
  变式: 长方体 [0,a]×[0,b]×[0,c] 外侧, F=(x,y,z) → 3abc。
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
                "step": "本课主线",
                "caption": "两条线：定理怎么造出来的 + 三道例题逐行算",
                "math": [
                    [T(r"\oiint_{\Sigma}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)],
                ],
                "bullets": [
                    ("感", "一盆水", "出面的净流量 = 里面涌出的量"),
                    ("造", "小方盒", "六面账 → 散度 → 拼起来内面全抵消"),
                    ("用", "三道题", "闭球面 / 补盖子 / 挖奇点，全考法走一遍"),
                ],
            },
            {
                "at": 5,
                "step": "题一预告",
                "caption": "后半要算的第一题，先亮相",
                "math": [
                    [T(r"I=\oiint_{\Sigma}x^{3}\,\mathrm{d}y\mathrm{d}z+y^{3}\,\mathrm{d}z\mathrm{d}x+z^{3}\,\mathrm{d}x\mathrm{d}y")],
                    [T(r"\Sigma:\ x^{2}+y^{2}+z^{2}=4\ (\mathrm{out})", GOLD)],
                ],
                "note": "每日两题原题——先学工具，回来秒它",
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "直觉模型",
                "caption": "水在流，放一个闭合面",
                "diagram": "surface_ball",
                "math": [
                    [T(r"\Phi=\Phi_{\mathrm{out}}-\Phi_{\mathrm{in}}", GOLD)],
                ],
                "note": "净流量由面里面的水源总量决定",
            },
            {
                "at": 6,
                "step": "两种数法",
                "caption": "同一个量，两个数法",
                "rows": [
                    ("数表面", [T(r"\oiint_{\Sigma}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", CYAN)]),
                    ("数内部", [T(r"\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)]),
                ],
                "note": "无源 → 出入相抵；有源 → 净往外涌",
            },
            {
                "at": 11,
                "step": "一句话定理",
                "caption": "今天就这一句话",
                "math": [
                    [T(r"\oiint_{\Sigma}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)],
                ],
                "note": "剩下的全是把它翻译成能算的式子",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "闭曲面",
                "caption": "没有边缘、分内外的面",
                "bullets": [
                    ("闭", "球面/箱面/环面", "像口袋一样闭合，内外分开"),
                    ("开", "盘/碗/锥侧", "有边缘开口，不在定理射程"),
                ],
                "note": "闭曲面才谈得上「里面」——前提中的前提",
            },
            {
                "at": 6,
                "step": "外侧定向",
                "caption": "法线从里指外 = 外侧",
                "math": [
                    [T(r"\mathbf{n}_{\mathrm{out}}:\ \mathrm{in}\ \longrightarrow\ \mathrm{out}", GOLD)],
                ],
                "note": "方向反了 → 整个答案变负号",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "向量场",
                "caption": "水流写成向量场",
                "math": [
                    [T(r"\mathbf{F}=(P,Q,R)")],
                ],
                "note": "每个点的水速 = 三分量",
            },
            {
                "at": 3,
                "step": "小片流量",
                "caption": "穿过小片的水只看法向分量",
                "math": [
                    [T(r"\mathrm{d}\Phi=\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "贴面滑的分量不穿面，不计",
            },
            {
                "at": 8,
                "step": "通量",
                "caption": "整面加起来 = flux",
                "math": [
                    [T(r"\Phi=\oiint_{\Sigma}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "闭面积分号加圈",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "考试写法",
                "caption": "第二型曲面积分",
                "math": [
                    [T(r"\oiint P\,\mathrm{d}y\mathrm{d}z+Q\,\mathrm{d}z\mathrm{d}x+R\,\mathrm{d}x\mathrm{d}y", GOLD)],
                ],
                "note": "dydz = 小片向 yz 面的投影面积，带符号",
            },
            {
                "at": 6,
                "step": "两种写法同源",
                "caption": "向量式 = 分量式",
                "rows": [
                    ("向量", [T(r"\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", CYAN)]),
                    ("分量", [T(r"P\,\mathrm{d}y\mathrm{d}z+Q\,\mathrm{d}z\mathrm{d}x+R\,\mathrm{d}x\mathrm{d}y", GOLD)]),
                ],
                "note": "配对是循环：x↔dydz, y↔dzdx, z↔dxdy",
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "小方盒",
                "caption": "场里放一个小长方体 dx·dy·dz",
                "math": [
                    [T(r"\Delta V=\mathrm{d}x\,\mathrm{d}y\,\mathrm{d}z", GOLD)],
                ],
                "note": "数它六个面的净流量",
            },
            {
                "at": 5,
                "step": "左右两面",
                "caption": "右出左入，差值说话",
                "math": [
                    [T(r"\mathrm{out}:P(x{+}\mathrm{d}x)\,\mathrm{d}y\mathrm{d}z")],
                    [T(r"\mathrm{in}:P(x)\,\mathrm{d}y\mathrm{d}z")],
                    [T(r"\mathrm{net}=[P(x{+}\mathrm{d}x)-P(x)]\,\mathrm{d}y\mathrm{d}z=\dfrac{\partial P}{\partial x}\,\mathrm{d}V", GOLD)],
                ],
                "note": "面积消掉，只剩体积和偏导——第一个奇迹",
            },
        ],
        "06": [
            {
                "at": 0,
                "step": "六面合账",
                "caption": "三个方向各一份",
                "math": [
                    [T(r"x:\dfrac{\partial P}{\partial x}\mathrm{d}V,\quad y:\dfrac{\partial Q}{\partial y}\mathrm{d}V,\quad z:\dfrac{\partial R}{\partial z}\mathrm{d}V")],
                    [T(r"\Phi_{\mathrm{box}}=\left(\dfrac{\partial P}{\partial x}+\dfrac{\partial Q}{\partial y}+\dfrac{\partial R}{\partial z}\right)\mathrm{d}V", GOLD)],
                ],
            },
            {
                "at": 5,
                "step": "散度出世",
                "caption": "三项和有名字：div F",
                "math": [
                    [T(r"\nabla\cdot\mathbf{F}=\dfrac{\partial P}{\partial x}+\dfrac{\partial Q}{\partial y}+\dfrac{\partial R}{\partial z}", GOLD)],
                    [T(r"\mathrm{d}\Phi=\nabla\cdot\mathbf{F}\;\mathrm{d}V", CYAN)],
                ],
                "note": "散度 = 单位体积涌出量；正源负汇",
            },
        ],
        "07": [
            {
                "at": 0,
                "step": "严格定义",
                "caption": "极限写法",
                "math": [
                    [T(r"\nabla\cdot\mathbf{F}=\lim_{V\to 0}\dfrac{1}{V}\oiint_{\partial V}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "不依赖坐标系，是场本身的量",
            },
            {
                "at": 7,
                "step": "实用版",
                "caption": "算的时候用偏导和就够了",
                "math": [
                    [T(r"\nabla\cdot\mathbf{F}=P_{x}+Q_{y}+R_{z}", CYAN)],
                ],
            },
        ],
        "08": [
            {
                "at": 0,
                "step": "拼盒子",
                "caption": "大区域切成小盒子阵",
                "diagram": "grid_cancel",
                "math": [
                    [T(r"\sum_{i}\nabla\cdot\mathbf{F}\,\mathrm{d}V\ \longrightarrow\ \iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)],
                ],
                "note": "右端化成内部涌出量的三重积分",
            },
        ],
        "09": [
            {
                "at": 0,
                "step": "内面抵消",
                "caption": "共享面：一家出，一家入",
                "diagram": "grid_cancel",
                "bullets": [
                    ("左箱", "那面是出口", "流量记 +F·n"),
                    ("右箱", "同面是入口", "流量记 −F·n"),
                    ("合计", "全部销账", "内部面两两抵消"),
                ],
                "note": "只剩最外层壳的面——第二个奇迹",
            },
            {
                "at": 8,
                "step": "成形",
                "caption": "内部散度之和 = 表面通量",
                "math": [
                    [T(r"\oiint_{\partial\Omega}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)],
                ],
            },
        ],
        "10": [
            {
                "at": 0,
                "step": "高斯公式",
                "caption": "定理本体",
                "math": [
                    [T(r"\oiint_{\Sigma}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)],
                    [T(r"\oiint P\mathrm{d}y\mathrm{d}z+Q\mathrm{d}z\mathrm{d}x+R\mathrm{d}x\mathrm{d}y=\iiint\left(P_{x}+Q_{y}+R_{z}\right)\mathrm{d}V")],
                ],
                "note": "难算的面积分 → 好算的体积分",
            },
            {
                "at": 9,
                "step": "家族定位",
                "caption": "牛顿-莱布尼茨的三维版",
                "bullets": [
                    ("1维", "N-L 公式", "内部积分 = 端点差"),
                    ("2维", "格林公式", "区域积分 = 边界环线"),
                    ("3维", "高斯公式", "体积分 = 表面通量"),
                ],
            },
        ],
        "11": [
            {
                "at": 0,
                "step": "三条件",
                "caption": "用之前先查这三条",
                "bullets": [
                    ("闭", "面要闭合", "不闭就补盖子闭起来"),
                    ("外", "外侧定向", "内侧用就整体加负号"),
                    ("滑", "场内光滑", "分母为零的奇点危险"),
                ],
                "note": "列式前的手续，三秒查完",
            },
        ],
        "12": [
            {
                "at": 0,
                "step": "源密度",
                "caption": "散度大 = 喷得猛",
                "math": [
                    [T(r"\mathbf{F}=(x,y,z)\ \Rightarrow\ \nabla\cdot\mathbf{F}=3", CYAN)],
                    [T(r"\Phi=3\cdot\frac{4}{3}\pi a^{3}=4\pi a^{3}", GOLD)],
                ],
                "note": "均匀涌出：通量 = 3×体积，直接算一致",
            },
            {
                "at": 7,
                "step": "点源预告",
                "caption": "只有原点有源的场",
                "diagram": "point_source",
                "note": "原点外散度零，原点上巨大——例题三的伏笔",
            },
        ],
        "13": [
            {
                "at": 0,
                "step": "不可压缩",
                "caption": "散度零 = 无源场",
                "math": [
                    [T(r"\nabla\cdot\mathbf{F}=0\ \Rightarrow\ \oiint\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=0", GOLD)],
                ],
                "note": "管内不增不减——窄处提速的水",
            },
            {
                "at": 6,
                "step": "管式场",
                "caption": "流管不半路生灭",
                "bullets": [
                    ("零", "闭面通量恒零", "出入必然相抵"),
                    ("用", "奇点处理的钥匙", "散度零才能把面换成小球"),
                ],
            },
        ],
        "14": [
            {
                "at": 0,
                "step": "高斯定律",
                "caption": "物理里的同一条定理",
                "math": [
                    [T(r"\oiint\mathbf{E}\cdot\mathrm{d}\mathbf{S}=\dfrac{Q_{\mathrm{in}}}{\varepsilon_{0}}", GOLD)],
                ],
                "note": "麦克斯韦方程组第一条",
            },
            {
                "at": 6,
                "step": "电荷=源",
                "caption": "正电荷涌泉，负电荷吸水",
                "diagram": "charge_body",
                "bullets": [
                    ("形", "面随便歪", "只看面里电荷总量"),
                    ("源", "电荷即源", "和水一模一样的结构"),
                ],
            },
        ],
        "15": [
            {
                "at": 0,
                "step": "点源通量",
                "caption": "平方反比场，通量与面无关",
                "diagram": "point_source",
                "math": [
                    [T(r"\mathbf{F}=\dfrac{\mathbf{r}}{r^{3}}\ \Rightarrow\ \oiint_{S}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=4\pi", GOLD)],
                ],
                "note": "包住点源就是 4π——例题三先用上",
            },
        ],
        "16": [
            {
                "at": 0,
                "step": "题一·审题",
                "caption": "每日两题原题",
                "math": [
                    [T(r"I=\oiint_{\Sigma}x^{3}\mathrm{d}y\mathrm{d}z+y^{3}\mathrm{d}z\mathrm{d}x+z^{3}\mathrm{d}x\mathrm{d}y")],
                    [T(r"\Sigma:\ x^{2}+y^{2}+z^{2}=4\ (\mathrm{out})", GOLD)],
                ],
            },
            {
                "at": 6,
                "step": "三条件",
                "caption": "全过——直接用",
                "bullets": [
                    ("闭", "球面闭合", "✓"),
                    ("外", "题目指定外侧", "✓"),
                    ("滑", "多项式无奇点", "✓"),
                ],
                "note": "只剩一件事：算散度",
            },
        ],
        "17": [
            {
                "at": 0,
                "step": "算散度",
                "caption": "三个三平方",
                "math": [
                    [T(r"P_{x}=3x^{2},\quad Q_{y}=3y^{2},\quad R_{z}=3z^{2}")],
                    [T(r"\nabla\cdot\mathbf{F}=3(x^{2}+y^{2}+z^{2})=3r^{2}", GOLD)],
                ],
                "note": "能写成 r² ——球坐标就秒了",
            },
            {
                "at": 8,
                "step": "套定理",
                "caption": "面积分变体积分",
                "math": [
                    [T(r"I=\iiint_{r\leq 2}3r^{2}\,\mathrm{d}V", GOLD)],
                ],
            },
        ],
        "18": [
            {
                "at": 0,
                "step": "球坐标",
                "caption": "体积元 + 积分限",
                "math": [
                    [T(r"\mathrm{d}V=\rho^{2}\sin\varphi\,\mathrm{d}\rho\mathrm{d}\varphi\mathrm{d}\theta", GOLD)],
                    [T(r"\rho:0\to2,\quad \varphi:0\to\pi,\quad \theta:0\to2\pi", CYAN)],
                ],
            },
            {
                "at": 6,
                "step": "三单积分",
                "caption": "变量全分离",
                "math": [
                    [T(r"I=3\int_{0}^{2}\rho^{4}\mathrm{d}\rho\int_{0}^{\pi}\sin\varphi\,\mathrm{d}\varphi\int_{0}^{2\pi}\mathrm{d}\theta", GOLD)],
                    [T(r"=3\cdot\dfrac{32}{5}\cdot 2\cdot 2\pi", CYAN)],
                ],
            },
        ],
        "19": [
            {
                "at": 0,
                "step": "收数",
                "caption": "384π/5",
                "math": [
                    [T(r"I=3\cdot\dfrac{32}{5}\cdot 4\pi=\dfrac{384\pi}{5}", GOLD)],
                ],
                "note": "一次都没直接算面积分——这就是实力",
            },
        ],
        "20": [
            {
                "at": 0,
                "step": "直接法对比",
                "caption": "硬算要分片 + 三遍",
                "bullets": [
                    ("分", "前后两片", "投影法球要拆两片定符号"),
                    ("遍", "三项各一遍", "同样的活重复三次"),
                    ("快", "靠对称省一半", "还是比高斯慢得多"),
                ],
                "note": "见闭曲面先想散度定理；直接法只是替补",
            },
        ],
        "21": [
            {
                "at": 0,
                "step": "题二·审题",
                "caption": "碗口朝上的半球面",
                "math": [
                    [T(r"I=\iint_{\Sigma}x\,\mathrm{d}y\mathrm{d}z+y\,\mathrm{d}z\mathrm{d}x+z\,\mathrm{d}x\mathrm{d}y")],
                    [T(r"\Sigma:\ z=\sqrt{4-x^{2}-y^{2}}\ (\mathrm{up})", GOLD)],
                ],
                "note": "不闭合 → 定理不能直接套",
            },
            {
                "at": 6,
                "step": "补盖",
                "caption": "加一片底圆盘闭起来",
                "math": [
                    [T(r"S_{1}:\ z=0,\ x^{2}+y^{2}\leq 4\ (\mathrm{down})", CYAN)],
                    [T(r"\Sigma+S_{1}=\partial\Omega\ (\mathrm{out})", GOLD)],
                ],
                "note": "加的盖最后减掉",
            },
        ],
        "22": [
            {
                "at": 0,
                "step": "盖的方向",
                "caption": "头号丢分点",
                "rows": [
                    ("半球", [T(r"\mathbf{n}_{\mathrm{up}}=\mathbf{n}_{\partial\Omega}", CYAN)]),
                    ("圆盘", [T(r"\mathbf{n}_{\mathrm{down}}=\mathbf{n}_{\partial\Omega}", CYAN)]),
                ],
                "math": [
                    [T(r"I=\iiint_{\Omega}3\,\mathrm{d}V-\iint_{S_{1}}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "盖的朝向一律按「闭合外侧」来定",
            },
        ],
        "23": [
            {
                "at": 0,
                "step": "体积分",
                "caption": "div=3，上半球体积",
                "math": [
                    [T(r"\nabla\cdot\mathbf{F}=3,\quad V=\frac{2}{3}\pi r^{3}=\frac{16\pi}{3}")],
                    [T(r"\iiint=3\cdot\frac{16\pi}{3}=16\pi", GOLD)],
                ],
            },
            {
                "at": 7,
                "step": "盖面积分",
                "caption": "z=0 上全场贴面滑",
                "math": [
                    [T(r"\mathbf{F}\cdot\mathbf{n}=-z=0\ \Rightarrow\ \iint_{S_{1}}=0", CYAN)],
                    [T(r"I=16\pi-0=16\pi", GOLD)],
                ],
            },
        ],
        "24": [
            {
                "at": 0,
                "step": "题三·点源场",
                "caption": "2009 真题",
                "math": [
                    [T(r"I=\oiint_{\Sigma}\dfrac{x\,\mathrm{d}y\mathrm{d}z+y\,\mathrm{d}z\mathrm{d}x+z\,\mathrm{d}x\mathrm{d}y}{(x^{2}+y^{2}+z^{2})^{3/2}}")],
                    [T(r"\Sigma:\ 2x^{2}+3y^{2}+z^{2}=4\ (\mathrm{out})", GOLD)],
                ],
            },
            {
                "at": 5,
                "step": "散度=0",
                "caption": "除原点外处处为零",
                "math": [
                    [T(r"\dfrac{\partial}{\partial x}\dfrac{x}{r^{3}}=\dfrac{r^{2}-3x^{2}}{r^{5}}")],
                    [T(r"\nabla\cdot\mathbf{F}=\dfrac{3r^{2}-3r^{2}}{r^{5}}=0\ (r\neq 0)", GOLD)],
                ],
                "note": "那原点呢？",
            },
        ],
        "25": [
            {
                "at": 0,
                "step": "怪事",
                "caption": "散度零≠通量零",
                "bullets": [
                    ("断", "奇点在内部", "原点场无定义——条件破了"),
                    ("禁", "「散度零→通量零」", "只在光滑区域成立"),
                ],
                "math": [
                    [T(r"r=0\ \Rightarrow\ \mathbf{F}\ \mathrm{undefined}\ (\mathrm{singular})", GOLD)],
                ],
                "note": "和格林挖洞同一招",
            },
        ],
        "26": [
            {
                "at": 0,
                "step": "挖小球",
                "caption": "壳层里定理能用",
                "diagram": "hole_region",
                "math": [
                    [T(r"S_{\varepsilon}:x^{2}+y^{2}+z^{2}=\varepsilon^{2}", CYAN)],
                    [T(r"\Omega^{\prime}=\Omega\setminus B_{\varepsilon}\ \Rightarrow\ \nabla\cdot\mathbf{F}=0", GOLD)],
                ],
            },
            {
                "at": 7,
                "step": "换面",
                "caption": "椭球通量 = 小球通量",
                "math": [
                    [T(r"I-\oiint_{S_{\varepsilon}^{+}}=0\ \Rightarrow\ I=\oiint_{S_{\varepsilon}^{+}}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "怪面化成干净球——散度零的功劳",
            },
        ],
        "27": [
            {
                "at": 0,
                "step": "球面直算",
                "caption": "球面上 r=ε 常数",
                "math": [
                    [T(r"\mathbf{F}\cdot\mathbf{n}=\dfrac{1}{r^{2}}=\dfrac{1}{\varepsilon^{2}}", CYAN)],
                    [T(r"I=\dfrac{1}{\varepsilon^{2}}\cdot 4\pi\varepsilon^{2}=4\pi", GOLD)],
                ],
                "note": "ε 全消——与面形无关的万能 4π",
            },
        ],
        "28": [
            {
                "at": 0,
                "step": "定理家谱",
                "caption": "同一个语法四个维度",
                "bullets": [
                    ("1D", "牛顿-莱布尼茨", "内部 = 端点"),
                    ("2D", "格林公式", "区域 = 边界曲线"),
                    ("3D", "高斯公式", "体积 = 表面"),
                    ("3D", "斯托克斯", "曲面 = 边界曲线"),
                ],
                "note": "条件、定向、异常处理——学法也一样",
            },
        ],
        "29": [
            {
                "at": 0,
                "step": "三个陷阱",
                "caption": "都排掉",
                "bullets": [
                    ("向", "方向反", "内侧题按外侧算 → 差负号丢分"),
                    ("闭", "不闭硬套", "碗/锥侧先加盖再减"),
                    ("奇", "漏奇点", "分母带 r 先怀疑原点"),
                ],
                "note": "避开这三条，高斯题基本不丢",
            },
        ],
        "30": [
            {
                "at": 0,
                "step": "变式",
                "caption": "长方体练手",
                "math": [
                    [T(r"\Sigma:\ [0,a]\times[0,b]\times[0,c]\ (\mathrm{out}),\ \mathbf{F}=(x,y,z)")],
                    [T(r"\nabla\cdot\mathbf{F}=3,\ V=abc\ \Rightarrow\ I=3abc", GOLD)],
                ],
                "note": "面越歪，定理省得越多",
            },
        ],
        "31": [
            {
                "at": 0,
                "step": "回顾",
                "caption": "三步造定理",
                "bullets": [
                    ("盒", "六面账", "面的差 → 里的偏导"),
                    ("拼", "内面销账", "只剩外壳"),
                    ("用", "三招", "直转 / 补盖 / 挖点"),
                ],
                "math": [
                    [T(r"\oiint_{\Sigma}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S=\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V", GOLD)],
                ],
            },
        ],
        "32": [
            {
                "at": 0,
                "step": "课后两题",
                "caption": "题一兄弟 + 补盖练习",
                "math": [
                    [T(r"1.\ \oiint x^{3}\mathrm{d}y\mathrm{d}z+y^{3}\mathrm{d}z\mathrm{d}x+z^{3}\mathrm{d}x\mathrm{d}y,\ \Sigma:r=3")],
                    [T(r"2.\ \iint y^{3}\mathrm{d}y\mathrm{d}z+z^{3}\mathrm{d}z\mathrm{d}x+x^{3}\mathrm{d}x\mathrm{d}y,\ \Sigma:\ z=x^{2}+y^{2},\ z\leq1\ (\mathrm{up})", GOLD)],
                ],
                "note": "下期预告：斯托克斯公式——曲线与曲面的桥",
            },
        ],
    }

"""格林公式深讲 · 公式是怎么造出来的 · 板书。句子下标 at 必须和 script.json 对齐。

纯公式板用 token ("t", tex, color)，mathtext fontset=cm。
示意图：charge_body / surface_ball / point_source / vortex_field / grid_cancel /
two_paths / hole_region / hole_cut / centered_circle / polar_cell / circle_2y /
offset_circle / offset_polar / offset_half。

手核记录（同 green_circle）：
  P = e^x sin y - y³，Q = e^x cos y + x³ → 差 = 3(x²+y²)
  D：(x-1)²+y² ≤ 1，极坐标 r ≤ 2cosθ，θ ∈ [-π/2, π/2]（半周期！）
  I = 12·(3π/8) = 9π/2   ← 题面真实值；9π = θ 按整周期算的二倍误差。
  变式（系数 ±2）：I = 6·3π/2 = 9π → 选 C。
  直接参数化 x=1+cos t, y=sin t：∫[sin⁴t + (1+cos t)³cos t]dt = 3π/4+3π+3π/4 = 9π/2。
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
                "caption": "这堂课走两条线：公式怎么造出来的 + 例题逐行算",
                "math": [
                    [T(r"\oint_L P\,\mathrm{d}x+Q\,\mathrm{d}y=\iint_D\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}x\mathrm{d}y", GOLD)],
                ],
                "bullets": [
                    ("源", "电磁难题", "库仑定律好写，连续带电体的力算不动"),
                    ("造", "恒等式", "格林把分部积分搬到三维，造出第一、第二恒等式"),
                    ("用", "例题勘误", "偏心圆积分一行行算，顺手纠参考解析的二倍错"),
                ],
            },
            {
                "at": 5,
                "step": "例题预告",
                "caption": "后半要算的题，先亮个相",
                "math": [
                    [T(r"I=\oint_L(e^{x}\sin y-y^{3})\,\mathrm{d}x+(e^{x}\cos y+x^{3})\,\mathrm{d}y")],
                    [T(r"L:\ x^{2}+y^{2}=2x,\quad A\ 3\pi\ \ B\ 6\pi\ \ C\ 9\pi\ \ D\ 12\pi", GOLD)],
                ],
                "note": "参考答案标的是 C——前半课学完工具再回来算",
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "起点 · 库仑",
                "caption": "1785 年，电力写成了平方反比律",
                "rows": [
                    ("电力", [T(r"\mathbf{F}=k\,\dfrac{q_{1}q_{2}}{r^{2}}\,\hat{\mathbf{r}}", GOLD)]),
                    ("引力", [T(r"\mathbf{F}=G\,\dfrac{m_{1}m_{2}}{r^{2}}\,\hat{\mathbf{r}}")]),
                ],
                "note": "和牛顿万有引力同形——引力研究的工具能直接借",
            },
            {
                "at": 5,
                "step": "现实的困难",
                "caption": "带电体不是点——力要对整个体积求和",
                "diagram": "charge_body",
                "math": [
                    [T(r"\mathbf{F}=\iiint_{V}\dfrac{kq\,\rho}{r^{2}}\,\hat{\mathbf{r}}\,\mathrm{d}V", GOLD)],
                ],
                "note": "三重积分还是向量相加——当时的工具算不动",
            },
            {
                "at": 11,
                "step": "已有的工具",
                "caption": "引力研究里早有一件半成品：势函数",
                "bullets": [
                    ("1773", "拉格朗日", "发现引力三分量可由一个函数的偏导数写出"),
                    ("1782", "拉普拉斯", "质量为零的空处，V 满足拉普拉斯方程"),
                    ("1813", "泊松", "有质量的内部，右端为 −4πρ"),
                ],
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "势函数",
                "caption": "三个分量函数压缩成一个标量函数",
                "math": [
                    [T(r"F_{x}=\dfrac{\partial V}{\partial x},\quad F_{y}=\dfrac{\partial V}{\partial y},\quad F_{z}=\dfrac{\partial V}{\partial z}")],
                    [T(r"\mathbf{F}=\nabla V", GOLD)],
                ],
                "note": "三个未知数 → 一个方程——革命性的简化",
            },
            {
                "at": 6,
                "step": "两个方程",
                "caption": "空处拉普拉斯方程，内部泊松方程",
                "rows": [
                    ("空处", [T(r"\nabla^{2}V=V_{xx}+V_{yy}+V_{zz}=0", CYAN)]),
                    ("内部", [T(r"\nabla^{2}V=-4\pi\rho", GOLD)]),
                ],
                "note": "算场的难题变成偏微分方程问题",
            },
            {
                "at": 13,
                "step": "遗留课题",
                "caption": "方程有了，还缺内部与表面的桥",
                "bullets": [
                    ("?", "测什么", "电荷埋在体内，外面只能测到表面上的场"),
                    ("!", "要什么", "把体积分里的信息搬到表面上去的恒等式"),
                ],
                "note": "这座桥，就是格林接下来造的东西",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "工具",
                "caption": "手头的原料：散度定理",
                "diagram": "surface_ball",
                "math": [
                    [T(r"\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V=\iint_{\partial\Omega}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "高斯、奥斯特罗格拉茨基都知道——体积与表面的桥已有一根",
            },
            {
                "at": 5,
                "step": "关键选取",
                "caption": "格林的巧思：向量场取成「U 乘 V 的梯度」",
                "math": [
                    [T(r"\mathbf{A}=U\nabla V", GOLD)],
                    [T(r"\nabla\cdot(U\nabla V)=\nabla U\cdot\nabla V+U\nabla^{2}V")],
                ],
                "note": "普通函数放进定理，等它自己开口说话",
            },
            {
                "at": 13,
                "step": "第一恒等式",
                "caption": "代入散度定理、移项——三维的分部积分",
                "math": [
                    [T(r"\iiint_{\Omega}\nabla U\cdot\nabla V\,\mathrm{d}V=\iint_{\partial\Omega}U\dfrac{\partial V}{\partial n}\,\mathrm{d}S-\iiint_{\Omega}U\nabla^{2}V\,\mathrm{d}V", GOLD)],
                ],
                "note": "一维 ∫u'v = uv − ∫uv' 的三维版本——这就是「创造」的中心",
            },
            {
                "at": 19,
                "step": "第二恒等式",
                "caption": "U、V 互换再相减，交叉项恰好消掉",
                "math": [
                    [T(r"\iiint_{\Omega}\left(U\nabla^{2}V-V\nabla^{2}U\right)\mathrm{d}V=\iint_{\partial\Omega}\left(U\dfrac{\partial V}{\partial n}-V\dfrac{\partial U}{\partial n}\right)\mathrm{d}S", GOLD)],
                ],
                "note": "体积与表面完全互换——今天仍叫「格林第二恒等式」",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "放进点源",
                "caption": "往 V 里塞点电荷的势 1/r",
                "diagram": "point_source",
                "math": [
                    [T(r"V=\dfrac{1}{r},\qquad \nabla^{2}\dfrac{1}{r}=0\ \ (r\neq 0)", GOLD)],
                ],
                "note": "满足拉普拉斯方程的最小单元——但原点处发散",
            },
            {
                "at": 7,
                "step": "绕开奇点",
                "caption": "点周围挖个小球，两块边界上套恒等式",
                "math": [
                    [T(r"\Omega^{\prime}=\Omega-B_{\varepsilon}(P)", CYAN)],
                    [T(r"\partial\Omega^{\prime}=\partial\Omega\ \cup\ \partial B_{\varepsilon}(P)")],
                ],
                "note": "和后面平面上的「挖洞法」是同一个动作",
            },
            {
                "at": 10,
                "step": "取极限",
                "caption": "小球缩到零，内部一点的值被「挤」到表面上",
                "math": [
                    [T(r"U(P)=\dfrac{1}{4\pi}\iint_{\partial\Omega}\left[\dfrac{1}{r}\dfrac{\partial U}{\partial n}-U\dfrac{\partial}{\partial n}\dfrac{1}{r}\right]\mathrm{d}S-\iiint_{\Omega}\dfrac{\nabla^{2}U}{4\pi r}\,\mathrm{d}V", GOLD)],
                ],
                "note": "只用表面数据，就能算内部任意一点——格林表示公式",
            },
            {
                "at": 14,
                "step": "格林函数",
                "caption": "思想一句话：先求单位响应，再叠加",
                "bullets": [
                    ("源", "点响应", "知道单个点源在场中引起的响应"),
                    ("和", "叠加原理", "任意分布 = 无数点源叠加 → 通解到手"),
                    ("名", "黎曼命名", "这个响应函数就是后来的 Green 函数"),
                ],
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "平面上的影子",
                "caption": "今天课本里的格林公式，是另一张脸",
                "math": [
                    [T(r"\oint_{\partial D}P\,\mathrm{d}x+Q\,\mathrm{d}y=\iint_{D}\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}x\mathrm{d}y", GOLD)],
                ],
                "note": "格林本人写的是三维恒等式，没写过这个形式",
            },
            {
                "at": 4,
                "step": "成形过程",
                "caption": "平面版由后人按同一思想整理出来",
                "bullets": [
                    ("1846", "柯西", "发表了平面形式并给出证明"),
                    ("1851", "黎曼", "学位论文中使用该形式"),
                    ("~1850", "开尔文", "重刊格林论文后，冠以 Green 之名推广"),
                ],
            },
            {
                "at": 9,
                "step": "统一思想",
                "caption": "三维与平面，同一句话",
                "bullets": [
                    ("环", "环量", "边界环量 = 面内微旋转之和"),
                    ("通", "通量", "边界通量 = 面内涌出之和"),
                    ("祖", "一句话", "内部的累积，搬到边界上去数"),
                ],
            },
        ],
        "06": [
            {
                "at": 0,
                "step": "环量",
                "caption": "把向量场想成水流，沿圈做的功",
                "math": [
                    [T(r"\mathbf{F}=(P,Q),\qquad \Gamma=\oint_{L}P\,\mathrm{d}x+Q\,\mathrm{d}y", GOLD)],
                ],
                "note": "P dx + Q dy 拾的是场沿切线的分量",
            },
            {
                "at": 7,
                "step": "涡场",
                "caption": "旋转场里，处处顺流——环量很大",
                "diagram": "vortex_field",
                "math": [
                    [T(r"\mathbf{F}=(-y,\,x)", CYAN)],
                ],
                "note": "切向分量处处同向，正环量",
            },
            {
                "at": 10,
                "step": "放射场",
                "caption": "向外发散的场，只横穿圆不绕圈",
                "math": [
                    [T(r"\mathbf{F}=(x,\,y)\ \Rightarrow\ \Gamma=0", GOLD)],
                ],
                "note": "没有切向分量，环量为零",
            },
        ],
        "07": [
            {
                "at": 0,
                "step": "实算",
                "caption": "涡场 F=(−y,x)，沿单位圆积一圈",
                "rows": [
                    ("参数", [T(r"x=\cos t,\ y=\sin t,\ t\in[0,2\pi]")]),
                    ("微分", [T(r"\mathrm{d}x=-\sin t\,\mathrm{d}t,\ \mathrm{d}y=\cos t\,\mathrm{d}t")]),
                ],
            },
            {
                "at": 5,
                "step": "代入",
                "caption": "被积式恰好塌成 dt",
                "math": [
                    [T(r"-y\,\mathrm{d}x+x\,\mathrm{d}y=(\sin^{2}t+\cos^{2}t)\,\mathrm{d}t=\mathrm{d}t", GOLD)],
                    [T(r"\Gamma=\int_{0}^{2\pi}\mathrm{d}t=2\pi")],
                ],
            },
            {
                "at": 11,
                "step": "预告",
                "caption": "2π 恰是面积的两倍——不是巧合",
                "rows": [
                    ("旋度", [T(r"\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}=1-(-1)=2", GOLD)]),
                    ("验", [T(r"2\times\iint_{D}\mathrm{d}A=2\pi=\Gamma", CYAN)]),
                ],
                "note": "旋转密度 × 面积 = 环量——这就是公式本身",
            },
        ],
        "08": [
            {
                "at": 0,
                "step": "小方格",
                "caption": "把区域切成网格，一格一格算环量",
                "diagram": "grid_cancel",
                "note": "每格逆时针走——公共边被走了两次、方向相反",
            },
            {
                "at": 2,
                "step": "一格的账",
                "caption": "四边的贡献合起来 = 旋度 × 面积",
                "rows": [
                    ("上下边", [T(r"-\dfrac{\partial P}{\partial y}\,\mathrm{d}x\,\mathrm{d}y", CYAN)]),
                    ("左右边", [T(r"\dfrac{\partial Q}{\partial x}\,\mathrm{d}x\,\mathrm{d}y", CYAN)]),
                    ("合计", [T(r"\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}x\,\mathrm{d}y", GOLD)]),
                ],
                "note": "括号里就是二维旋度——微旋转的密度",
            },
            {
                "at": 10,
                "step": "抵消",
                "caption": "格子相加，内部边两两消光",
                "math": [
                    [T(r"\sum_{k}\Gamma_{k}=\iint_{D}\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}A=\oint_{\partial D}P\,\mathrm{d}x+Q\,\mathrm{d}y", GOLD)],
                ],
                "note": "只剩最外圈——证明的骨架就这么多",
            },
        ],
        "09": [
            {
                "at": 0,
                "step": "严格证明",
                "caption": "教科书做法：区域分成两种「单值」",
                "bullets": [
                    ("y 型", "上下夹", "a≤x≤b，y1(x)≤y≤y2(x)——竖线只交边界两次"),
                    ("x 型", "左右夹", "c≤y≤d，x1(y)≤x≤x2(y)——横线只交边界两次"),
                ],
            },
            {
                "at": 4,
                "step": "基本定理",
                "caption": "内层积分被端点值吃掉，化回边界",
                "rows": [
                    ("y 型区域", [T(r"\iint_{D}\dfrac{\partial P}{\partial y}\,\mathrm{d}A=\int_{a}^{b}[P(x,y_{2})-P(x,y_{1})]\mathrm{d}x=-\oint_{L}P\,\mathrm{d}x", CYAN)]),
                    ("x 型区域", [T(r"\iint_{D}\dfrac{\partial Q}{\partial x}\,\mathrm{d}A=\oint_{L}Q\,\mathrm{d}y", GOLD)]),
                ],
                "note": "两项相减，公式现身；不规则区域切开再拼合",
            },
        ],
        "10": [
            {
                "at": 0,
                "step": "正式定理",
                "caption": "条件：区域有界、边界分段光滑、P Q 一阶连续可偏导",
                "math": [
                    [T(r"\oint_{L^{+}}P\,\mathrm{d}x+Q\,\mathrm{d}y=\iint_{D}\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}x\mathrm{d}y", GOLD)],
                ],
                "note": "左线右面——降一维",
            },
            {
                "at": 5,
                "step": "正向",
                "caption": "左手规则：走时区域始终在左手边",
                "diagram": "offset_circle",
                "note": "普通区域 = 逆时针；方向反了，答案整体变号",
            },
            {
                "at": 8,
                "step": "使用警示",
                "caption": "三条最容易翻车的地方",
                "bullets": [
                    ("序", "顺序", "先 ∂Q/∂x 再减 ∂P/∂y——记反全盘变号"),
                    ("奇", "奇点", "场有分母为零的点就不能直接套"),
                    ("滑", "光滑", "P、Q 要在 D 上一阶连续可偏导"),
                ],
            },
        ],
        "11": [
            {
                "at": 0,
                "step": "通量形式",
                "caption": "孪生版本：这次取法向分量",
                "math": [
                    [T(r"\Phi=\oint_{L}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}s=\oint_{L}P\,\mathrm{d}y-Q\,\mathrm{d}x", GOLD)],
                ],
                "note": "穿过边界的流出量",
            },
            {
                "at": 5,
                "step": "散度",
                "caption": "通量 = 面内涌出之和",
                "math": [
                    [T(r"\oint_{L}P\,\mathrm{d}y-Q\,\mathrm{d}x=\iint_{D}\left(\dfrac{\partial P}{\partial x}+\dfrac{\partial Q}{\partial y}\right)\mathrm{d}x\mathrm{d}y", GOLD)],
                ],
                "note": "∂P/∂x + ∂Q/∂y = 散度——二维高斯定理",
            },
            {
                "at": 9,
                "step": "两张脸",
                "caption": "同一个思想，两个方向",
                "rows": [
                    ("环量版", [T(r"\oint_{L}P\mathrm{d}x+Q\mathrm{d}y=\iint_{D}\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}A", CYAN)]),
                    ("通量版", [T(r"\oint_{L}P\mathrm{d}y-Q\mathrm{d}x=\iint_{D}\left(\dfrac{\partial P}{\partial x}+\dfrac{\partial Q}{\partial y}\right)\mathrm{d}A", GOLD)]),
                ],
                "note": "考试压倒性考环量版，散度版也值得懂",
            },
        ],
        "12": [
            {
                "at": 0,
                "step": "面积公式",
                "caption": "让旋度恒为 1，面积就变成了线积分",
                "math": [
                    [T(r"A=\oint_{L}x\,\mathrm{d}y=-\oint_{L}y\,\mathrm{d}x=\dfrac{1}{2}\oint_{L}x\,\mathrm{d}y-y\,\mathrm{d}x", GOLD)],
                ],
                "note": "∂x/∂x − ∂(−y)/∂y = 1 + 1 = 2，所以最后取 ½",
            },
            {
                "at": 5,
                "step": "试算椭圆",
                "caption": "x = a·cos t，y = b·sin t 代进去",
                "math": [
                    [T(r"A=\dfrac{1}{2}\int_{0}^{2\pi}ab(\cos^{2}t+\sin^{2}t)\,\mathrm{d}t=\dfrac{ab}{2}\cdot 2\pi=\pi ab", GOLD)],
                ],
                "note": "教科书公式，一条线积分推出",
            },
            {
                "at": 10,
                "step": "鞋带公式",
                "caption": "边界是折线？只看顶点就够",
                "math": [
                    [T(r"A=\dfrac{1}{2}\sum_{i}\left(x_{i}y_{i+1}-y_{i}x_{i+1}\right)", CYAN)],
                ],
                "note": "测量学 shoelace 公式；同原理还造出了求积仪",
            },
        ],
        "13": [
            {
                "at": 0,
                "step": "全微分",
                "caption": "若被积式是某函数的微分，积分只看端点",
                "math": [
                    [T(r"P\,\mathrm{d}x+Q\,\mathrm{d}y=\mathrm{d}f\ \Rightarrow\ \int_{A}^{B}=f(B)-f(A)", GOLD)],
                ],
                "note": "所以闭曲线上恒为零",
            },
            {
                "at": 4,
                "step": "等价链",
                "caption": "四件事等价（单连通区域内）",
                "bullets": [
                    ("1", "闭路为零", "任意闭曲线积分为零"),
                    ("2", "路径无关", "积分只看起点终点"),
                    ("3", "存在原函数", "Pdx + Qdy 是某 f 的全微分"),
                    ("4", "无旋", "∂Q/∂x = ∂P/∂y——最好用的判据"),
                ],
            },
            {
                "at": 9,
                "step": "单连通",
                "caption": "等价链的前提：区域没有洞",
                "bullets": [
                    ("!", "有洞", "旋度为零，环量也可能非零"),
                    ("例", "下章", "角度场 (−y dx + x dy)/(x²+y²)"),
                ],
            },
            {
                "at": 13,
                "step": "回到例题",
                "caption": "例题里就藏着一个全微分",
                "math": [
                    [T(r"e^{x}\sin y\,\mathrm{d}x+e^{x}\cos y\,\mathrm{d}y=\mathrm{d}(e^{x}\sin y)", GOLD)],
                    [T(r"\Rightarrow\ \oint_{L}=0", CYAN)],
                ],
                "note": "闭曲线一圈积分为零——带着这个感觉往下走",
            },
        ],
        "14": [
            {
                "at": 0,
                "step": "有洞的区域",
                "caption": "公式照用——洞缘也算边界，但取反向",
                "diagram": "hole_region",
                "note": "外圈逆时针，洞缘顺时针——左手规则决定",
            },
            {
                "at": 5,
                "step": "角度场",
                "caption": "著名反例：旋度为零却有环量",
                "math": [
                    [T(r"\oint_{L}\dfrac{-y\,\mathrm{d}x+x\,\mathrm{d}y}{x^{2}+y^{2}}", GOLD)],
                    [T(r"\dfrac{\partial Q}{\partial x}=\dfrac{\partial P}{\partial y}=\dfrac{y^{2}-x^{2}}{(x^{2}+y^{2})^{2}}", CYAN)],
                ],
                "note": "原点外处处无旋——但原点本身是奇点",
            },
            {
                "at": 9,
                "step": "算出 2π",
                "caption": "单位圆上一圈，值非零",
                "math": [
                    [T(r"\oint_{x^{2}+y^{2}=1}\dfrac{-y\,\mathrm{d}x+x\,\mathrm{d}y}{x^{2}+y^{2}}=\int_{0}^{2\pi}\mathrm{d}t=2\pi", GOLD)],
                ],
                "note": "这个式子就是 dθ——绕一圈角度恰增 2π",
            },
        ],
        "15": [
            {
                "at": 0,
                "step": "挖洞实战",
                "caption": "绕原点的任意闭曲线，环量照样能算",
                "diagram": "hole_cut",
                "note": "绕原点挖半径 ε 的小圆，环形域里没有奇点",
            },
            {
                "at": 4,
                "step": "套公式",
                "caption": "环形域旋度为零 → 外圈 = 小圈",
                "math": [
                    [T(r"\oint_{L}+\oint_{C_{\varepsilon}^{-}}=\iint_{D^{\prime}}0\,\mathrm{d}A=0\ \Rightarrow\ \oint_{L}=\oint_{C_{\varepsilon}^{+}}", GOLD)],
                ],
                "note": "外圈的积分，整个搬给了小圆",
            },
            {
                "at": 8,
                "step": "小圆上算",
                "caption": "参数化 x=ε·cos t，被积式又塌成 dt",
                "math": [
                    [T(r"x=\varepsilon\cos t,\ y=\varepsilon\sin t\ \Rightarrow\ \dfrac{-y\,\mathrm{d}x+x\,\mathrm{d}y}{x^{2}+y^{2}}=\mathrm{d}t", GOLD)],
                    [T(r"\oint_{C_{\varepsilon}^{+}}=\int_{0}^{2\pi}\mathrm{d}t=2\pi", CYAN)],
                ],
                "note": "与外圈形状无关，恒为 2π——挖洞法的实力",
            },
        ],
        "16": [
            {
                "at": 0,
                "step": "斯托克斯",
                "caption": "升到三维，环量版长成曲面版",
                "math": [
                    [T(r"\oint_{\partial S}\mathbf{F}\cdot\mathrm{d}\mathbf{r}=\iint_{S}(\nabla\times\mathbf{F})\cdot\mathbf{n}\,\mathrm{d}S", GOLD)],
                ],
                "note": "格林公式 = 它压平到平面的影子",
            },
            {
                "at": 4,
                "step": "高斯",
                "caption": "散度版升到三维是高斯定理",
                "math": [
                    [T(r"\iiint_{\Omega}\nabla\cdot\mathbf{F}\,\mathrm{d}V=\iint_{\partial\Omega}\mathbf{F}\cdot\mathbf{n}\,\mathrm{d}S", CYAN)],
                ],
            },
            {
                "at": 6,
                "step": "一句话家族",
                "caption": "内部的累积，都出现在边界上",
                "bullets": [
                    ("基", "微积分基本定理", "∫f' = f(b) − f(a)——一维的版本"),
                    ("格", "格林", "平面：环量通量 → 二重积分"),
                    ("斯", "斯托克斯/高斯", "三维：曲面边界对应内部旋度散度"),
                ],
            },
        ],
        "17": [
            {
                "at": 0,
                "step": "题面",
                "caption": "第二型曲线积分，L 为偏心圆正向一周",
                "math": [
                    [T(r"I=\oint_{L}(e^{x}\sin y-y^{3})\,\mathrm{d}x+(e^{x}\cos y+x^{3})\,\mathrm{d}y")],
                    [T(r"L:\ x^{2}+y^{2}=2x", CYAN)],
                ],
            },
            {
                "at": 4,
                "step": "选项",
                "caption": "四个候选值",
                "math": [
                    [T(r"A\ 3\pi,\quad B\ 6\pi,\quad C\ 9\pi,\quad D\ 12\pi", GOLD)],
                ],
            },
            {
                "at": 7,
                "step": "先拆项",
                "caption": "e 项是全微分——闭曲线直接归零",
                "math": [
                    [T(r"e^{x}\sin y\,\mathrm{d}x+e^{x}\cos y\,\mathrm{d}y=\mathrm{d}(e^{x}\sin y)\ \Rightarrow\ 0", CYAN)],
                    [T(r"I=\oint_{L}(-y^{3})\,\mathrm{d}x+x^{3}\,\mathrm{d}y", GOLD)],
                ],
                "note": "只需处理三次项——再用格林公式验证",
            },
        ],
        "18": [
            {
                "at": 0,
                "step": "算偏导",
                "caption": "两个偏导分开写，注意公共项",
                "rows": [
                    ("Q 对 x", [T(r"\dfrac{\partial Q}{\partial x}=e^{x}\cos y+3x^{2}")]),
                    ("P 对 y", [T(r"\dfrac{\partial P}{\partial y}=e^{x}\cos y-3y^{2}")]),
                ],
                "note": "e^x·cos y 是公共项",
            },
            {
                "at": 3,
                "step": "抵消",
                "caption": "公共项相消，剩下纯多项式",
                "math": [
                    [T(r"\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}=3x^{2}+3y^{2}=3r^{2}", GOLD)],
                    [T(r"I=3\iint_{D}(x^{2}+y^{2})\,\mathrm{d}x\mathrm{d}y")],
                ],
                "note": "和「全微分积分为零」的观察完全一致",
            },
            {
                "at": 8,
                "step": "剩下的事",
                "caption": "在圆盘 D 上算 x²+y² 的二重积分",
                "bullets": [
                    ("域", "D", "L 围成的圆盘——下一章先看它长什么样"),
                    ("法", "极坐标", "圆域首选——但圆心不在原点"),
                ],
            },
        ],
        "19": [
            {
                "at": 0,
                "step": "配方",
                "caption": "圆方程整理成标准形",
                "math": [
                    [T(r"x^{2}+y^{2}=2x\ \Leftrightarrow\ (x-1)^{2}+y^{2}=1", GOLD)],
                ],
                "note": "圆心 (1,0)，半径 1",
            },
            {
                "at": 4,
                "step": "看图",
                "caption": "紧贴原点的圆——原点正好在圆周上",
                "diagram": "offset_circle",
                "note": "「原点在边界上」是全部的关键",
            },
            {
                "at": 9,
                "step": "伏笔",
                "caption": "圆心不在原点但边界过原点——不对称",
                "bullets": [
                    ("!", "后果", "极坐标下 θ 不再扫整圈"),
                    ("坑", "预警", "后面 θ 的范围是全题最大的陷阱"),
                ],
            },
        ],
        "20": [
            {
                "at": 0,
                "step": "极坐标",
                "caption": "x = r·cosθ，y = r·sinθ 代入边界",
                "diagram": "offset_polar",
                "math": [
                    [T(r"r^{2}=2r\cos\theta\ \Rightarrow\ r=2\cos\theta", GOLD)],
                ],
                "note": "过原点的圆的极径方程",
            },
            {
                "at": 5,
                "step": "θ 定界",
                "caption": "r 非负 → cosθ ≥ 0 → 只有半周期",
                "diagram": "offset_half",
                "math": [
                    [T(r"-\dfrac{\pi}{2}\leq\theta\leq\dfrac{\pi}{2},\quad 0\leq r\leq 2\cos\theta", GOLD)],
                ],
                "note": "cosθ<0 的方向上根本没有区域——本题第一坑",
            },
            {
                "at": 13,
                "step": "面积元素",
                "caption": "别忘雅可比 r",
                "diagram": "polar_cell",
                "math": [
                    [T(r"\mathrm{d}A=r\,\mathrm{d}r\,\mathrm{d}\theta", GOLD)],
                ],
                "note": "漏掉这个 r，答案直接错",
            },
        ],
        "21": [
            {
                "at": 0,
                "step": "为什么是半圈",
                "caption": "θ 是从原点看的方向——左半边没有圆",
                "diagram": "offset_half",
                "note": "θ 超 π/2 后 r 上限为负，负 r 是反向点会重复计数",
            },
            {
                "at": 6,
                "step": "对比",
                "caption": "圆心在原点 vs 圆过原点",
                "diagram": "centered_circle",
                "rows": [
                    ("心在原点", [T(r"r\leq R:\ \theta\in[0,2\pi]", CYAN)]),
                    ("圆过原点", [T(r"r\leq 2\cos\theta:\ \theta\in[-\pi/2,\pi/2]", GOLD)]),
                ],
            },
            {
                "at": 9,
                "step": "规律",
                "caption": "x²+y² = 2ax 这一族都一样",
                "math": [
                    [T(r"x^{2}+y^{2}=2ax\ \Rightarrow\ r=2a\cos\theta,\ \theta\in\left[-\dfrac{\pi}{2},\dfrac{\pi}{2}\right]", GOLD)],
                ],
                "note": "考研经典图案，值得死记",
            },
        ],
        "22": [
            {
                "at": 0,
                "step": "设积分",
                "caption": "极坐标下逐层写",
                "math": [
                    [T(r"I=3\int_{-\pi/2}^{\pi/2}\mathrm{d}\theta\int_{0}^{2\cos\theta}r^{3}\,\mathrm{d}r", GOLD)],
                ],
                "note": "x²+y² → r²，dA → r dr dθ，合起来 r³",
            },
            {
                "at": 3,
                "step": "内层",
                "caption": "r³ 的原函数 r⁴/4，代上限",
                "math": [
                    [T(r"\left.\dfrac{r^{4}}{4}\right|_{0}^{2\cos\theta}=\dfrac{16\cos^{4}\theta}{4}=4\cos^{4}\theta")],
                    [T(r"I=12\int_{-\pi/2}^{\pi/2}\cos^{4}\theta\,\mathrm{d}\theta", GOLD)],
                ],
            },
        ],
        "23": [
            {
                "at": 0,
                "step": "降幂",
                "caption": "cos⁴θ 用两次半角公式",
                "math": [
                    [T(r"\cos^{2}\theta=\dfrac{1+\cos 2\theta}{2}")],
                    [T(r"\cos^{4}\theta=\dfrac{1+2\cos 2\theta+\cos^{2}2\theta}{4}")],
                ],
            },
            {
                "at": 4,
                "step": "再降",
                "caption": "cos²2θ 再套一次半角",
                "math": [
                    [T(r"\cos^{2}2\theta=\dfrac{1+\cos 4\theta}{2}")],
                    [T(r"\cos^{4}\theta=\dfrac{3+4\cos 2\theta+\cos 4\theta}{8}", GOLD)],
                ],
                "note": "常数项 3/8 决定最终数值",
            },
            {
                "at": 8,
                "step": "积出",
                "caption": "振荡项在对称区间正负抵消",
                "math": [
                    [T(r"\int_{-\pi/2}^{\pi/2}\cos^{4}\theta\,\mathrm{d}\theta=\dfrac{3}{8}\times\pi=\dfrac{3\pi}{8}", GOLD)],
                ],
                "note": "cos2θ、cos4θ 各走整数个周期，全消",
            },
        ],
        "24": [
            {
                "at": 0,
                "step": "得出",
                "caption": "12 乘 3π/8",
                "math": [
                    [T(r"I=12\times\dfrac{3\pi}{8}=\dfrac{9\pi}{2}", GOLD)],
                ],
            },
            {
                "at": 3,
                "step": "对不上",
                "caption": "四个选项里没有 9π/2",
                "math": [
                    [T(r"3\pi,\ 6\pi,\ 9\pi,\ 12\pi", RED)],
                ],
                "note": "不就此罢休——换方法验算",
            },
        ],
        "25": [
            {
                "at": 0,
                "step": "平移验算",
                "caption": "把原点搬到圆心：u = x−1，v = y",
                "math": [
                    [T(r"D:\ u^{2}+v^{2}\leq 1", GOLD)],
                    [T(r"x^{2}+y^{2}=(u+1)^{2}+v^{2}=u^{2}+v^{2}+2u+1")],
                ],
            },
            {
                "at": 6,
                "step": "分三项",
                "caption": "标准单位圆盘上，各积各的",
                "rows": [
                    ("u²+v² 项", [T(r"\int_{0}^{2\pi}\int_{0}^{1}r^{3}\,\mathrm{d}r\mathrm{d}\theta=\dfrac{\pi}{2}", CYAN)]),
                    ("2u 项", [T(r"0", CYAN)]),
                    ("常数项", [T(r"\pi", CYAN)]),
                ],
            },
            {
                "at": 9,
                "step": "合计",
                "caption": "3π/2 再乘 3",
                "math": [
                    [T(r"I=3\times\dfrac{3\pi}{2}=\dfrac{9\pi}{2}", GOLD)],
                ],
                "note": "两条路，同一终点",
            },
        ],
        "26": [
            {
                "at": 0,
                "step": "直接参数化",
                "caption": "不用格林，以圆心为基准参数化 L",
                "diagram": "offset_circle",
                "math": [
                    [T(r"x=1+\cos t,\ y=\sin t,\ t\in[0,2\pi]", GOLD)],
                    [T(r"\mathrm{d}x=-\sin t\,\mathrm{d}t,\ \mathrm{d}y=\cos t\,\mathrm{d}t")],
                ],
                "note": "t 这里才走整周期——绕圆心转的角",
            },
            {
                "at": 5,
                "step": "代入",
                "caption": "两项分别变成 t 的积分",
                "math": [
                    [T(r"-y^{3}\,\mathrm{d}x=\sin^{4}t\,\mathrm{d}t,\quad x^{3}\,\mathrm{d}y=(1+\cos t)^{3}\cos t\,\mathrm{d}t", GOLD)],
                ],
            },
            {
                "at": 7,
                "step": "逐项积",
                "caption": "奇次项整周期消失，偶次项留值",
                "rows": [
                    ("sin⁴t", [T(r"\int_{0}^{2\pi}\sin^{4}t\,\mathrm{d}t=\dfrac{3\pi}{4}", CYAN)]),
                    ("3cos²t", [T(r"3\int_{0}^{2\pi}\cos^{2}t\,\mathrm{d}t=3\pi", CYAN)]),
                    ("cos⁴t", [T(r"\int_{0}^{2\pi}\cos^{4}t\,\mathrm{d}t=\dfrac{3\pi}{4}", CYAN)]),
                ],
                "note": "(1+cos t)³ 展开后 cos t、cos³t 项整周期为零",
            },
            {
                "at": 12,
                "step": "合计",
                "caption": "3π/4 + 3π + 3π/4",
                "math": [
                    [T(r"I=\dfrac{3\pi}{4}+3\pi+\dfrac{3\pi}{4}=\dfrac{9\pi}{2}", GOLD)],
                ],
                "note": "第三条路，还是同一答案",
            },
        ],
        "27": [
            {
                "at": 0,
                "step": "勘误",
                "caption": "参考解析错在最后一步的 cos⁴θ 积分",
                "rows": [
                    ("解析写的", [T(r"\int\cos^{4}\theta\,\mathrm{d}\theta=\dfrac{3\pi}{4}\ \Rightarrow\ I=9\pi", RED)]),
                    ("应为", [T(r"\int_{-\pi/2}^{\pi/2}\cos^{4}\theta\,\mathrm{d}\theta=\dfrac{3\pi}{8}\ \Rightarrow\ I=\dfrac{9\pi}{2}", GOLD)]),
                ],
                "note": "3π/4 是 θ 按 0~2π 整周期积出的值",
            },
            {
                "at": 7,
                "step": "错因",
                "caption": "θ 区间翻倍，答案就翻倍",
                "math": [
                    [T(r"\theta:\ \left[-\dfrac{\pi}{2},\dfrac{\pi}{2}\right]\ \longrightarrow\ [0,2\pi]", RED)],
                    [T(r"\dfrac{3\pi}{8}\times 2=\dfrac{3\pi}{4}\ \Rightarrow\ 9\pi", GOLD)],
                ],
                "note": "半周期按整周期积——出题人也踩进同一个坑",
            },
            {
                "at": 11,
                "step": "什么题才对得上 C",
                "caption": "系数 ±2 的版本才是 9π",
                "math": [
                    [T(r"I=\oint_{L}(-2y^{3})\,\mathrm{d}x+2x^{3}\,\mathrm{d}y=6\iint_{D}r^{2}\,\mathrm{d}A=6\times\dfrac{3\pi}{2}=9\pi", GOLD)],
                ],
                "note": "很可能是题目漏印了系数 2",
            },
        ],
        "28": [
            {
                "at": 0,
                "step": "变式一",
                "caption": "系数 ±2：被积式变 6(x²+y²)",
                "math": [
                    [T(r"I=6\iint_{D}(x^{2}+y^{2})\,\mathrm{d}A=9\pi\ \Rightarrow\ C", GOLD)],
                ],
                "note": "这才选 C——大概率就是命题本意",
            },
            {
                "at": 3,
                "step": "变式二",
                "caption": "圆换成 x²+y² = 2y：圆心跑到 (0,1)",
                "diagram": "circle_2y",
                "math": [
                    [T(r"r=2\sin\theta,\quad \theta\in[0,\pi]", GOLD)],
                ],
                "note": "sinθ 非负——还是半周期",
            },
            {
                "at": 7,
                "step": "结果",
                "caption": "二重积分同为 3π/2，答案仍是 9π/2",
                "math": [
                    [T(r"I=3\iint_{D}(x^{2}+y^{2})\,\mathrm{d}A=3\times\dfrac{3\pi}{2}=\dfrac{9\pi}{2}", GOLD)],
                ],
                "note": "圆的方向不同，计算结构不变",
            },
            {
                "at": 10,
                "step": "挖洞应用",
                "caption": "分母带 x²+y² 的题，用刚才的挖洞法",
                "math": [
                    [T(r"\oint_{L}\dfrac{-y\,\mathrm{d}x+x\,\mathrm{d}y}{x^{2}+y^{2}}=2\pi", GOLD)],
                ],
                "note": "前面的 2π 故事直接成为工具",
            },
        ],
        "29": [
            {
                "at": 0,
                "step": "五大坑",
                "caption": "这类题最容易翻车的地方",
                "bullets": [
                    ("1", "雅可比 r", "极坐标换元忘乘 r——答案直接错"),
                    ("2", "θ 范围", "机械写 0~2π——过原点的圆只有半周期"),
                    ("3", "P、Q 顺序", "∂P/∂y − ∂Q/∂x 减反，符号全盘翻转"),
                    ("4", "奇点", "分母为零的点没看见就套公式"),
                    ("5", "全微分", "漏看全微分项，白白绕远路"),
                ],
            },
            {
                "at": 7,
                "step": "教训",
                "caption": "答案不在选项里，先怀疑积分限",
                "bullets": [
                    ("今", "本课实例", "9π/2 vs 9π 的二倍之差，正是 θ 区间翻倍"),
                ],
                "note": "逐项确认积分限、方向、雅可比——顺序成习惯",
            },
        ],
        "30": [
            {
                "at": 0,
                "step": "公式回顾",
                "caption": "格林公式与它的原型恒等式",
                "rows": [
                    ("平面", [T(r"\oint_{L}P\mathrm{d}x+Q\mathrm{d}y=\iint_{D}\left(\dfrac{\partial Q}{\partial x}-\dfrac{\partial P}{\partial y}\right)\mathrm{d}A", GOLD)]),
                    ("三维原型", [T(r"\iiint_{\Omega}(U\nabla^{2}V-V\nabla^{2}U)\,\mathrm{d}V=\iint_{\partial\Omega}\left(U\dfrac{\partial V}{\partial n}-V\dfrac{\partial U}{\partial n}\right)\mathrm{d}S", CYAN)]),
                ],
                "note": "一句话：内部的累积搬到边界上去数",
            },
            {
                "at": 3,
                "step": "创造过程",
                "caption": "这条公式是这样长出来的",
                "bullets": [
                    ("需", "电磁难题", "连续带电体的力算不动，需要连接内部与表面的桥"),
                    ("造", "分部积分", "散度定理 + 两个任意函数 → 格林恒等式"),
                    ("点", "点源", "V=1/r 放进去 → 表示公式、格林函数"),
                    ("影", "平面化", "后人把同一思想压到平面 → 今天的课本公式"),
                ],
            },
            {
                "at": 6,
                "step": "计算教训",
                "caption": "这道题教会三件事",
                "bullets": [
                    ("1", "θ 半周期", "过原点的圆 r=2cosθ，θ 只扫半圈"),
                    ("2", "全微分", "e^x·sin y 项闭曲线为零——先拆再算"),
                    ("3", "验算", "三条路同答案才放心；解析也会有错"),
                ],
            },
            {
                "at": 9,
                "step": "收尾",
                "caption": "题目页稍后到——暂停自己做一遍",
                "note": "下期：斯托克斯公式与空间曲线积分",
            },
        ],
    }

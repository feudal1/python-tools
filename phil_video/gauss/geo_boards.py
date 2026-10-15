"""高斯公式三题精讲 · 板书。句子下标 at 必须和 script.json 对齐。

题一 F=(x,y,z) 穿球面（半径 a，外侧）：直接算 4πa³，高斯 3V。
题二 同一场穿缺盖锥面（下侧）：切向 → 0；补盖 z=1 上侧再减。
变式 盖子配错 / 球取内侧 → 整体变号。
题三 点源场 F=(x,y,z)/r³：原点奇点，挖小球 → 4π。
"""


def build(m, CREAM, GOLD):
    return {
        "00": [
            {
                "at": 0,
                "step": "对答案",
                "caption": "上期课后题对答案：抛物线补 y=x 封口；分母有奇点，先问绕不绕",
                "math": [
                    m(r"\int_{L}(x-y)\,\mathrm{d}x+(x+y)\,\mathrm{d}y=\dfrac{4}{3}", GOLD),
                ],
                "rows": [
                    ("绕原点", r"\oint_{L}\dfrac{-y\,\mathrm{d}x+x\,\mathrm{d}y}{x^{2}+y^{2}}=2\pi", GOLD),
                    ("不绕原点", r"\oint_{L}\dfrac{-y\,\mathrm{d}x+x\,\mathrm{d}y}{x^{2}+y^{2}}=0", CREAM),
                ],
                "note": "格林到此收尾，今天高斯接棒",
            },
        ],
        "01": [
            {
                "at": 0,
                "step": "几何",
                "caption": "源场 (x, y, z)：从原点向外鼓，越远越长",
                "math": [
                    m(r"F=(x,\ y,\ z)"),
                    m(r"\Sigma:\ x^{2}+y^{2}+z^{2}=a^{2}"),
                ],
                "diagram": "radial",
                "note": "球面取外侧：法线从球心指出来",
            },
            {
                "at": 8,
                "step": "通量",
                "caption": "每一点沿法线穿出的量，加起来就是通量",
                "math": [
                    m(r"\Phi=\iint_{\Sigma}F\cdot \mathrm{n}\ \mathrm{d}S"),
                ],
                "diagram": "sphere",
                "note": "场与法线同向，穿出为正",
            },
            {
                "at": 10,
                "step": "不用高斯 · 直接算",
                "caption": "外法线就是位置方向，内积一处算完",
                "math": [
                    m(r"\mathrm{n}=\dfrac{(x,\ y,\ z)}{a}"),
                    m(r"F\cdot \mathrm{n}=\dfrac{x^{2}+y^{2}+z^{2}}{a}=\dfrac{a^{2}}{a}=a", GOLD),
                ],
                "note": "球面上处处等于 a，不用分区",
            },
            {
                "at": 14,
                "step": "积完",
                "caption": "常数 a 乘上球的表面积",
                "math": [
                    m(r"\Phi=a\cdot 4\pi a^{2}=4\pi a^{3}", GOLD),
                    m(r"V=\dfrac{4}{3}\pi a^{3},\quad \Phi=3V"),
                ],
                "note": "答案是体积的 3 倍，下一节说原因",
            },
        ],
        "02": [
            {
                "at": 0,
                "step": "高斯公式",
                "caption": "外侧闭曲面上的通量 = 立体里散度的总和",
                "math": [
                    m(r"\iint_{\Sigma}P\,\mathrm{d}y\,\mathrm{d}z+Q\,\mathrm{d}z\,\mathrm{d}x+R\,\mathrm{d}x\,\mathrm{d}y"),
                    m(r"=\iiint_{\Omega}\left(\dfrac{\partial P}{\partial x}+\dfrac{\partial Q}{\partial y}+\dfrac{\partial R}{\partial z}\right)\mathrm{d}V"),
                ],
                "note": "左边沿外侧，右边加遍整个立体",
            },
            {
                "at": 3,
                "step": "代入",
                "caption": "三个偏导都是 1，散度是常数 3",
                "math": [
                    m(r"P=x,\quad Q=y,\quad R=z"),
                    m(r"\dfrac{\partial P}{\partial x}=1,\quad \dfrac{\partial Q}{\partial y}=1,\quad \dfrac{\partial R}{\partial z}=1"),
                    m(r"1+1+1=3", GOLD),
                ],
                "note": "每一点都在以强度 3 往外冒",
            },
            {
                "at": 7,
                "step": "乘体积",
                "caption": "常数的三重积分 = 常数 × 体积",
                "math": [
                    m(r"\Phi=\iiint_{\Omega}3\,\mathrm{d}V=3\cdot\dfrac{4}{3}\pi a^{3}"),
                    m(r"\Phi=4\pi a^{3}", GOLD),
                ],
                "note": "和直接算的 4πa³ 一致",
            },
            {
                "at": 10,
                "step": "体积公式",
                "caption": "倒过来读：外侧通量 ÷ 3 = 体积",
                "math": [
                    m(r"V=\dfrac{1}{3}\iint_{\Sigma}x\,\mathrm{d}y\,\mathrm{d}z+y\,\mathrm{d}z\,\mathrm{d}x+z\,\mathrm{d}x\,\mathrm{d}y"),
                ],
                "note": "见到 (x, y, z) 穿闭曲面，先想起 3 倍体积",
            },
            {
                "at": 12,
                "step": "外侧",
                "caption": "法线永远指向区域外面",
                "diagram": "outward",
                "bullets": [
                    ("外", "外侧", "法线从立体里指出来"),
                    ("内", "内侧", "答案整体添负号"),
                ],
            },
            {
                "at": 14,
                "step": "第一个坑",
                "caption": "球改成取内侧，通量整体变号",
                "rows": [
                    ("外侧", r"\Phi=4\pi a^{3}", CREAM),
                    ("内侧", r"\Phi=-4\pi a^{3}", GOLD),
                ],
                "note": "方向是计算之前的计算",
            },
        ],
        "03": [
            {
                "at": 0,
                "step": "第二题",
                "caption": "场不变，曲面换成缺盖的锥面，取下侧",
                "math": [
                    m(r"\iint_{\Sigma}x\,\mathrm{d}y\,\mathrm{d}z+y\,\mathrm{d}z\,\mathrm{d}x+z\,\mathrm{d}x\,\mathrm{d}y"),
                    m(r"\Sigma:\ z=\sqrt{x^{2}+y^{2}},\quad 0\leq z\leq 1"),
                    m(r"F=(x,\ y,\ z)", CREAM),
                ],
                "diagram": "cone_open",
                "note": "上面没有盖子，高斯不能直接用",
            },
            {
                "at": 5,
                "step": "先看几何",
                "caption": "箭头躺在母线上，和法线垂直",
                "math": [
                    m(r"F=(x,\ y,\ z)"),
                ],
                "diagram": "cone_open",
                "note": "场贴着面滑过去，暗示通量是 0",
            },
            {
                "at": 7,
                "step": "直接算",
                "caption": "法线朝斜下，内积里两项正好抵消",
                "math": [
                    m(r"\mathrm{n}=\dfrac{(\cos\theta,\ \sin\theta,\ -1)}{\sqrt{2}}"),
                    m(r"F\cdot \mathrm{n}=\dfrac{\rho\cos^{2}\theta+\rho\sin^{2}\theta-\rho}{\sqrt{2}}"),
                    m(r"=\dfrac{\rho-z}{\sqrt{2}}=0", GOLD),
                ],
                "note": "锥面上 z = ρ，所以处处是 0",
            },
            {
                "at": 12,
                "step": "补盖",
                "caption": "补上 z=1 的圆盘取上侧，围成实心锥",
                "math": [
                    m(r"D:\ z=1,\quad x^{2}+y^{2}\leq 1"),
                    m(r"\iint_{\Sigma+D}=\iint_{\Sigma}+\iint_{D}"),
                ],
                "diagram": "cone_closed",
                "note": "侧面朝外、盖子朝上，法线全部朝外",
            },
            {
                "at": 16,
                "step": "闭曲面用高斯",
                "caption": "散度 3 乘锥体积 π/3",
                "math": [
                    m(r"\iiint_{\Omega}3\,\mathrm{d}V=3\cdot\dfrac{\pi}{3}=\pi", GOLD),
                ],
                "note": "锥体积 = 1/3 · π · 1² · 1。这是侧面加盖子的合计",
            },
            {
                "at": 19,
                "step": "盖子上直接算",
                "caption": "法线朝上，场的第三个分量是 1",
                "math": [
                    m(r"\mathrm{n}=(0,\ 0,\ 1),\quad z=1"),
                    m(r"F\cdot \mathrm{n}=z=1"),
                    m(r"\iint_{D}1\,\mathrm{d}S=1\cdot\pi=\pi", GOLD),
                ],
                "note": "平面上，通量 = 函数值 × 面积",
            },
            {
                "at": 21,
                "step": "减掉盖子",
                "caption": "侧面的通量 = 闭曲面 − 盖子",
                "math": [
                    m(r"\iint_{\Sigma}=\iint_{\Sigma+D}-\iint_{D}"),
                    m(r"\Phi=\pi-\pi=0", GOLD),
                ],
                "note": "四步：补盖、算闭、算盖、相减",
            },
        ],
        "04": [
            {
                "at": 0,
                "step": "盖子的方向",
                "caption": "侧面朝外 ⇒ 盖子必须朝上，配套成外侧",
                "rows": [
                    ("盖子上侧", r"\iint_{D}=+\pi", CREAM),
                    ("盖子下侧", r"\iint_{D}=-\pi", GOLD),
                ],
                "note": "误用下侧会算出 π−(−π)=2π，正确是 0",
            },
            {
                "at": 4,
                "step": "整体反号",
                "caption": "球取内侧，法线全部掉头",
                "rows": [
                    ("外侧", r"\Phi=4\pi a^{3}", CREAM),
                    ("内侧", r"\Phi=-4\pi a^{3}", GOLD),
                ],
                "diagram": "sphere_in",
                "note": "内积逐点变号，整个积分变号",
            },
            {
                "at": 7,
                "step": "动笔之前",
                "caption": "先给方向盖章",
                "bullets": [
                    ("1", "先定向", "闭曲面统一外侧，开曲面看题面"),
                    ("2", "再计算", "方向错了，后面全反"),
                ],
            },
        ],
        "05": [
            {
                "at": 0,
                "step": "第三题",
                "caption": "除以距离三次方：近处强、远处弱的点源",
                "math": [
                    m(r"F=\dfrac{(x,\ y,\ z)}{(x^{2}+y^{2}+z^{2})^{3/2}}"),
                ],
                "diagram": "point_field",
                "note": "一个点电荷的电场，原点处最强",
            },
            {
                "at": 4,
                "step": "单位球上直接算",
                "caption": "球面上长度恰好是 1，方向就是法线",
                "math": [
                    m(r"F\cdot \mathrm{n}=1"),
                    m(r"\iint_{\Sigma}1\,\mathrm{d}S=4\pi", GOLD),
                ],
                "diagram": "sphere",
                "note": "先把好算的拿到手",
            },
            {
                "at": 7,
                "step": "算散度",
                "caption": "三个偏导相加，分子正好抵消",
                "math": [
                    m(r"r^{2}=x^{2}+y^{2}+z^{2}"),
                    m(r"\dfrac{\partial P}{\partial x}=\dfrac{r^{2}-3x^{2}}{r^{5}}"),
                    m(r"\dfrac{\partial P}{\partial x}+\dfrac{\partial Q}{\partial y}+\dfrac{\partial R}{\partial z}=\dfrac{3r^{2}-3r^{2}}{r^{5}}=0", GOLD),
                ],
                "note": "除原点外，散度处处是 0",
            },
            {
                "at": 13,
                "step": "挖掉原点",
                "caption": "原点处分母是 0，用小球挖掉",
                "math": [
                    m(r"\varepsilon^{2}<x^{2}+y^{2}+z^{2}<1"),
                ],
                "diagram": "shell",
                "note": "球壳里没有奇点，散度处处 0",
            },
            {
                "at": 15,
                "step": "方向配对",
                "caption": "球壳的外侧：外圈朝外，内圈朝里",
                "bullets": [
                    ("外圈", "朝外", "大球的外侧"),
                    ("内圈", "朝里", "法线从球壳里指向洞内"),
                ],
            },
            {
                "at": 17,
                "step": "大球等于小球",
                "caption": "散度 0 ⇒ 两块通量的和是 0",
                "math": [
                    m(r"\iint_{\Sigma}=\iint_{\ell}"),
                ],
                "note": "外球外侧的通量 = 小球外侧的通量",
            },
            {
                "at": 18,
                "step": "小球上硬算",
                "caption": "长度 1/ε²，面积 4πε²，ε 消掉",
                "math": [
                    m(r"|F|=\dfrac{1}{\varepsilon^{2}}"),
                    m(r"\iint_{\ell}\dfrac{1}{\varepsilon^{2}}\,\mathrm{d}S=\dfrac{4\pi\varepsilon^{2}}{\varepsilon^{2}}"),
                    m(r"=4\pi", GOLD),
                ],
                "note": "里面源的总量，穿过任何包住它的面都一样",
            },
            {
                "at": 20,
                "step": "只看包不包",
                "caption": "形状无关，只看原点在不在内部",
                "rows": [
                    ("包住原点", r"\Phi=4\pi", GOLD),
                    ("不包原点", r"\Phi=0", CREAM),
                ],
                "note": "外侧闭曲面。这就是电磁学的高斯定律",
            },
        ],
        "06": [
            {
                "at": 1,
                "step": "题一",
                "caption": "放射场穿球面，散度 3 乘体积",
                "math": [m(r"\Phi=4\pi a^{3}=3V", GOLD)],
                "diagram": "sphere",
            },
            {
                "at": 3,
                "step": "题二",
                "caption": "开口的锥面，先补盖围死，再减掉",
                "math": [m(r"\Phi=\pi-\pi=0", GOLD)],
                "diagram": "cone_closed",
            },
            {
                "at": 5,
                "step": "题三",
                "caption": "点源场：包住就 4π，不包是 0",
                "math": [m(r"\Phi=4\pi", GOLD)],
                "diagram": "point_field",
            },
            {
                "at": 6,
                "step": "三板斧",
                "caption": "动笔前只问这三句",
                "bullets": [
                    ("1", "判闭合", "不闭，就补面"),
                    ("2", "验条件", "有奇点，就挖小球"),
                    ("3", "选方向", "统一外侧，再动笔"),
                ],
            },
        ],
        "07": [
            {
                "at": 1,
                "step": "课后 · 题一",
                "caption": "上半球面取上侧，底面圆盘补上",
                "math": [
                    m(r"F=(x,\ y,\ z)"),
                    m(r"\Sigma:\ z=\sqrt{1-x^{2}-y^{2}}"),
                    m(r"P=x,\quad Q=y,\quad R=z"),
                ],
                "diagram": "hemi",
                "note": "补 D：z=0 圆盘，取下侧",
            },
            {
                "at": 3,
                "step": "闭曲面",
                "caption": "散度 3 乘半球体积 2π/3",
                "math": [
                    m(r"\iiint_{\Omega}3\,\mathrm{d}V=3\cdot\dfrac{2\pi}{3}=2\pi", GOLD),
                ],
                "note": "实心半球体积 2π/3。这是球面加底面",
            },
            {
                "at": 5,
                "step": "底面上",
                "caption": "z = 0 且法线朝下，内积是 0",
                "math": [
                    m(r"\mathrm{n}=(0,\ 0,\ -1),\quad z=0"),
                    m(r"F\cdot \mathrm{n}=-z=0", GOLD),
                    m(r"\iint_{D}0\,\mathrm{d}S=0"),
                ],
                "note": "底面通量是 0，不用减",
            },
            {
                "at": 6,
                "step": "答案",
                "caption": "闭曲面减底面；直接算也是 2π",
                "math": [
                    m(r"\Phi=2\pi-0=2\pi", GOLD),
                    m(r"F\cdot \mathrm{n}=1,\quad S_{\Sigma}=2\pi"),
                ],
                "note": "两条路都通，说明方向没配错",
            },
            {
                "at": 9,
                "step": "课后 · 题二",
                "caption": "同一个点源场，闭曲面不包住原点",
                "math": [
                    m(r"F=\dfrac{(x,\ y,\ z)}{(x^{2}+y^{2}+z^{2})^{3/2}}"),
                ],
                "rows": [
                    ("包住原点", r"4\pi", GOLD),
                    ("不包原点", r"0", CREAM),
                ],
                "note": "外侧闭曲面",
            },
        ],
    }

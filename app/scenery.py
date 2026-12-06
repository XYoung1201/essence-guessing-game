"""Choose an illustrated setting and an island resident from a concept's concrete scene."""

from hashlib import blake2s
from pathlib import Path
from zlib import crc32

WEB = Path(__file__).resolve().parent / "web"

# The title establishes the place. The example and its props resolve ambiguous settings.
PLACES = {
    "market": ("摊贩 摊位 集市 市集 买卖 店主 商铺 交易 货架 商店 商人 面包 糕点 账簿 钱币 秤盘 借据 收据 商队", "artisan"),
    "archive": ("档案 图书馆 书架 图书 书页 编目 手稿 铭文 信封 信件 印章 卷宗 名册 书库 典籍 日记 图册 记录员 索引", "archivist"),
    "workshop": ("工坊 作坊 陶窑 陶坯 木匠 铁匠 铸造 机床 齿轮 修理 木工 织布 裁缝 工匠 零件 工棚 窑炉 风箱 线圈 铁芯", "artisan"),
    "harbor": ("码头 渡船 海港 港口 海面 灯塔 船帆 渔船 船长 风帆 桥墩 航标 船舷 泊位 海湾 浮桥 船舱 潮位 浮标", "ferryman"),
    "orchard": ("果园 果树 园丁 蜂群 花丛 花粉 花瓣 枝条 植株 豌豆 菜圃 叶片 森林 种群 草地 树冠 草场 农田 温室 苗圃 树苗 叶脉 鸟巢 种子", "botanist"),
    "plaza": ("剧场 舞台 戏台 乐队 报幕 演员 广场 音乐 节庆 节日 仪式 乐手 投票 议事 颁奖 观众 广播 钟声 人群 琴弦 评委", "archivist"),
    "optics": ("棱镜 镜面 白光 透镜 镜片 光斑 投影 暗室 光路 彩虹 镜筒 激光 滤光 偏振 光束 光屏 潜望 黑箱 灯影", "astronomer"),
    "mechanics": ("滑轮 吊钩 重锤 杠杆 弹簧 小车 斜面 砝码 摆锤 滚轮 杆秤 刹车 单摆 绞盘 吊车 钢球 铅球 圆盘 刹停 摩擦", "artisan"),
    "astronomy": ("天文 星轨 星图 星球 星空 星体 星盘 月球 星光 行星 拱顶 望远镜 卫星 轨道 彗星 天体 星座 天穹 观星 月台", "astronomer"),
    "cell": ("细胞 显微镜 微观 染色体 切片 细胞膜 组织液 液泡 核糖体 线粒体 蛋白质 染色剂 毛细血管 叶绿体 酵母 载体 血液", "naturalist"),
    "river": ("河流 溪流 瀑布 山泉 水渠 水闸 河道 水轮 池塘 河床 河水 湖水 支流 液面 流体 坝顶 涡流 水面 管道 湖岸 水位", "ferryman"),
    "geometry": ("圆规 直尺 三角板 棋盘 方格 坐标 铺砖 沙盘 圆锥 曲面 截面 多面体 绘图 立方体 折纸 镶嵌 拼图 地砖 制图 拉线 方阵 绳结 球面", "archivist"),
    "chemistry": ("试管 量筒 烧杯 烧瓶 滴管 滴定 溶液 晶体 晶格 玻璃瓶 结晶 试纸 试剂 分子 反应皿 冰浴 坩埚 离子 烧碱 天平 量热 色谱 电极", "naturalist"),
}

DEFAULT_RESIDENT = {"general": "archivist", "physics": "astronomer", "math": "archivist", "chemistry": "naturalist", "biology": "botanist"}
RESIDENT_NAMES = {"archivist": "编目员千页", "ferryman": "摆渡人阿渡", "artisan": "工匠铜铃", "botanist": "园丁禾青", "astronomer": "观星人朔", "naturalist": "博物师砚石"}


def illustration(category, row, revealed=False):
    title = row["scene"]
    details = row.get("example", "") + " ".join(row.get("objects", []))
    backdrop = category
    resident = DEFAULT_RESIDENT[category]
    best_score = 0
    for place, (keywords, inhabitant) in PLACES.items():
        words = keywords.split()
        score = sum(4 * (word in title) + (word in details) for word in words)
        if score > best_score:
            best_score, backdrop, resident = score, place, inhabitant
    directory = "" if backdrop in DEFAULT_RESIDENT else "scenes/"
    image = f"/art/{directory}{backdrop}.webp"
    if revealed and row.get("id"):
        filename = blake2s(row["id"].encode(), digest_size=7).hexdigest() + ".webp"
        if (WEB / "art" / "concepts" / filename).is_file():
            image = f"/art/concepts/{filename}"
    return {
        "backdrop": image,
        "resident": f"/art/residents/{resident}.webp",
        "residentName": RESIDENT_NAMES[resident],
        "variation": crc32(title.encode("utf-8")) % 1000,
    }

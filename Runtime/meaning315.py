"""Within-language query cues. These never create or redefine pixel colors."""
import re
import zlib

# Words only influence evidence ranking; they cannot create a fact.
GROUPS=tuple(tuple(line.split()) for line in """
概念 核心概念 玩法 核心玩法 理念 玩法理念 设计理念 游戏性 玩法循环 主要活动 做些什么 干些什么 玩什么 怎么玩
规划 规划方案 路线图 开发计划 项目规划 制作顺序 项目安排 阶段目标 先做什么
重点 要点 核心要点 关键点 关注点 关注什么 最重要
约束 约定 规矩 规则 设计限制 限制 要求 底线 禁忌 必须遵守 注意事项 不允许 禁止 不能做
负责人 对接人 联系人 谁管 找谁 谁来 谁负责 经手人 由谁 主理人 主管 牵头 交给谁 联络人 谁在管
成员 名单 同伴 同事 参加者 人员 参与人 参与者 出席者
进度 当前进度 进展 状态 现状 完成情况 进度情况 哪一步 哪个阶段 做到哪
颜色 主色调 主色 色彩 配色 主色系 色调 主打色 视觉基调
费用 价格 预算 经费 开支 花费 价钱 花多少钱 花销 多少钱 收费 金额 成本 款项 资金
上限 封顶 最高 不超过 最多 限额 至多 最大
下限 不少于 最少 至少 最低 最小
地址 地点 在哪 哪儿 场地 位置 设在 位于 哪里 地方 坐落
存放 存储 放在 保管 收纳 放到 保存 存到
集合 集结 碰头 会合 汇合 聚集 碰面
出发 启程 动身 出发地 起点 启动
终点 目的地 去向 抵达 到达 最后一站
路径 路线 途径 线路 走向 怎么走
时间 日期 何时 什么时候 几号 哪天 几点 时段 时刻
时长 用时 持续 多久 多长时间 耗时
周期 频率 间隔 每隔 多久一次 定期
期限 截止 截止日期 交稿 交付 最迟 最晚 到期 结束时间 限期
开始 开放 开始时间 开场 启用 起始
原因 起因 缘故 理由 由于 为何 为什么 怎么回事
用途 用来 用途是 作用 功能 用于 用途为 做什么用 干什么用
数量 总数 个数 多少个 多少份 几个 几份 数量为 多少人 人数 名额
材料 原料 材质 用料 采用什么 制成 组成 原材料
方案 办法 方式 如何处理 措施 做法 对策 方法 解决办法 应对 处理方式 处理办法
替代 备用 备选 后备 应急 预案 候补 替换 改用
故障 异常 报错 事故 问题 缺陷 风险 隐患
标识 标志 标记 记号 标签 辨认 识别 特征
名称 命名 名叫 叫做 叫什么 名字 代号 称呼
目的 目标 宗旨 用意 主要任务 旨在
结论 结果 成果 产出 收获 得出
标准 条件 门槛 资格 前提 达标 验收 依据
规格 尺寸 大小 尺码 长度 高度 宽度 多长 多高 多宽
操作 步骤 流程 顺序 次序 环节 程序
对象 受众 人群 群体 面向 适合谁 适用
最新 最终 改为 确认 确定 敲定 定稿 生效 修订 决定
平台 系统 设备 终端 运行环境 支持哪些
版本 版号 版本号 发行版 发布版
""".strip().splitlines())

CUES={}
for group in GROUPS:
    for word in group:
        CUES.setdefault(word,set()).update(group)
_PATTERN=re.compile('|'.join(map(re.escape,sorted(CUES,key=lambda s:(-len(s),s)))))
_QUOTE=re.compile('[《「【“『]([^》」】”』]{2,60})[》」】”』]')
def expand(query,weights):
    for word in set(_PATTERN.findall(query)):
        for synonym in CUES[word]:
            weights[synonym]=max(weights.get(synonym,0),1.78 if word!=synonym else 2.4)

def phrase_bonus(query,body):
    return sum(6 for word in _QUOTE.findall(query) if word in body)

# A small presence sketch per overlapping window is a routing hint only.
# False positives are rejected by matching decoded text.
def bit(term):
    return 1 << (zlib.crc32(term.encode())&2047)

def sketch(slices,terms,norm):
    result=bytearray()
    for _,text in slices:
        mask=0
        for term in set(terms(norm(text))):mask |= bit(term)
        result.extend(mask.to_bytes(256,'little'))
    return bytes(result)

def order(raw,weights):
    if not raw:return [0]
    flags=[(bit(term),weight) for term,weight in weights.items()]
    ranked=[]
    for i in range(0,len(raw),256):
        mask=int.from_bytes(raw[i:i+256],'little')
        score=sum(value for flag,value in flags if mask&flag)
        ranked.append((score,-(i//256)*180))
    ranked.sort(reverse=True)
    return [-offset for _,offset in ranked]

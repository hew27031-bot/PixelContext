"""Local Chinese retrieval cues. No source text, pixel codec or learned state.

Rows are append-only node IDs. The first word is a concept's canonical label.
Words before | are alternative ways of referring to the same concept, including
conversational questions. Words after | name weaker, directional associations.
"""

from functools import lru_cache
from math import sqrt


_ROWS = """
# Broad intents
名称 名字 名叫 取名 命名 叫什么 叫做 称呼 怎么称呼 全称 | 代号
代号 编号 标号 代码名 编码 识别码 | 标识
标识 标志 标记 记号 标签 辨识 怎么认 怎么分辨 | 特征
特征 特点 特色 特性 显著之处 什么样 | 外观
定义 概念 含义 意思 是什么 什么意思 指的是 怎么理解 | 原理
原理 机制 机理 运作方式 工作原理 如何运作 怎么实现的
用途 用来 功用 作用 用于 拿来 干嘛用 做什么用 有什么用 干什么用 用在 | 功能
目的 用意 意图 宗旨 旨在 初衷 为了什么 | 目标
原因 起因 缘故 理由 为什么 为啥 为何 因为 由于 怎么回事 根源 导致 成因 | 背景
背景 来历 由来 缘起 前因后果 来龙去脉
重点 要点 核心 关键点 关键 关注点 关注什么 最重要 主要内容 侧重 | 优先级
内容 详情 具体内容 包括什么 包含哪些 有哪些内容
概况 概要 简介 概述 大意 简述 概括 摘要 总结
结论 结果 最后怎样 得出 最终结果 | 决定 成果
区别 差别 区分 差异 有何不同 不一样 有什么不同 | 对比
对比 比较 对照 相比 哪个更 | 优势 缺点
优势 好处 优点 长处 益处 有利之处
缺点 坏处 劣势 不足 短板 弊端 局限性 | 风险
变化 变动 改动 变更 调整 修改 改了什么 有什么变化 | 修订
方案 办法 方法 做法 对策 应对 措施 怎么办 怎么处理 怎么解决 如何处理 如何解决 解决办法 怎么做 如何做 | 步骤
步骤 流程 操作顺序 次序 顺序 环节 具体操作 先后顺序 怎么操作 分几步 | 指南
指南 手册 教程 说明书 用法 使用方法 怎么用 如何使用
规则 规定 规矩 约定 守则 章程 制度 | 限制 禁止 要求
要求 必须 需要满足 得满足 务必 需遵守 | 条件 标准
条件 前提 门槛 满足什么 需要什么 具备什么 | 资格
限制 约束 受限 受什么限制 限制条件 | 上限 禁止
禁止 严禁 不准 不许 不允许 不能做 不得 禁忌 忌讳 不可以 哪些不能 | 注意事项
注意事项 注意什么 要注意 留意 当心 小心 有什么讲究 避坑 | 风险 禁止
例外 除外 特例 除非 不适用 豁免
适用 适合 适用于 适用范围 用在什么场合
对象 面向 受众 人群 群体 适合谁 针对谁 给谁用 谁能用 服务对象 | 用户
分类 类别 类型 种类 分为 几类 哪几种 分成 | 清单
清单 列表 明细 一览表 有哪些东西 带什么 准备哪些 都有什么 | 准备
组成 构成 包含哪些部分 由什么组成 分成几部分 | 结构
结构 架构 构造 层次 布局 | 组成
数量 数目 总数 个数 多少个 几个 多少份 几份 一共多少 有多少 | 人数
人数 几人 多少人 几位 多少位 几个人 人数限制 | 名额
名额 限收 可容纳 限招 限报 还有位置 | 人数 上限
上限 最高 最多 最大 至多 封顶 不超过 限额 不能超过 不高于 不能多于 顶多 超不过
下限 最低 最少 最小 至少 不低于 不少于 起码 不能低于 不能少于
范围 区间 从多少到多少 介于
合计 总计 一共 总共 加起来 总和
比例 占比 比重 百分比 多少成 占多少
单位 计量单位 量纲
尺寸 规格 大小 尺码 多大 长宽高 | 长度 宽度 高度
长度 多长 全长 几米
宽度 多宽 宽幅
高度 多高 海拔
重量 重量为 多重 体重 几斤 多少克 多少公斤
容量 容积 能装多少 多少升
面积 多大面积 多少平方 几平 占地
温度 气温 几度 多少度 水温 室温
速度 速率 多快 时速
距离 路程 多远 多少公里 几公里
方向 朝向 方位 往哪边 哪个方向 面朝
地点 地址 位置 在哪 哪里 哪儿 什么地方 什么位置 场所 场地 位于 坐落 地点在哪 什么地点 | 路线
路线 线路 怎么走 走哪条 途经 经过哪里 途径 如何去 怎么去 怎么到 | 交通 地点
存放 放到 放在 放哪 放了哪 搁在哪 收纳 保管 存在哪 收在哪 放置 藏在 | 地点 储存
来源 来自 出自 从哪来 哪来的 出处 源自 取自
联系 联络 联系方式 怎么联系 如何联系 找得到 | 联系人 电话 邮箱
联系人 联络人 对接人 找谁 联系谁 找哪位 | 负责人 联系
负责人 谁负责 谁管 谁来管 谁来做 谁来办 谁在管 谁来 由谁 谁做 谁牵头 谁接手 交给谁 经手人 牵头人 主理人 责任人 负责 分管 主管 谁在跟 谁跟进 谁经手 谁操办 谁在做 归谁管 谁盯着 谁负责的 | 分工 联系人
成员 人员 参与者 参与人 参加者 出席者 哪些人 谁参加 都有谁 还有谁 参加人员 | 名单
名单 名册 花名册 人员表 | 成员
时间 何时 几时 什么时候 什么时间 几点 时刻 时段 哪个时候 | 日期
日期 几号 哪天 哪一天 哪日 哪个月 哪一年 几月几日 几月 几日 日子 | 时间
时长 用时 需要多久 要多久 多长时间 多久 耗时 持续 几分钟 几小时 几天 多少天 | 周期
频率 多久一次 每隔 多长时间一次 隔多久 几次 多频繁 多久做一次 隔几天 多少次 多久一回 隔多少天 | 周期
周期 定期 间隔 每周 每月 每年 每天 | 频率
开始 起始 开场 开始时间 何时开始 几点开始 起始时间 | 时间
结束 结束时间 收尾 散场 何时结束 几点结束 | 时间
截止 最晚 最迟 截止日期 截至 期限 限期 大限 死线 截止时间 哪天之前 什么时候之前 到几号 什么时候交 几号前 deadline | 日期 到期 交付
到期 过期 有效期 失效 还能用多久 有效到 | 截止
提前 提早 提前多久 提前几天 | 时间
延期 推迟 延后 延期到 往后推 延误 晚点 | 改期
改期 改时间 改到 改日 另约 改约 | 延期
取消 作废 取消了 叫停 撤销 不办了
过去 之前 以前 原来 先前 当初 最初 早期 旧版
最新 目前 当前 现在 现行 新版 最近 最新版 | 进度 修订
最终 最后 最终版 定稿 最后确认 | 决定
决定 敲定 确定 拍板 定下来 定了 决议 选定 采用 决策 | 结论
修订 改为 改成 更新 改用 重新修改 修正 | 变化
待定 未定 没定 尚未确定 还没定 待确认 尚待
备选 替代 替换 候补 备用 后备 另一个选择 换成 改用什么 有没有别的 有没别的 换什么 别的选择 第二选择 还有别的 | 预案
风险 隐患 危险 风险点 潜在问题 出什么事 可能出错 | 预案
预案 应急 应急措施 备用方案 备选方案 怎么应对 万一 以防 不行怎么办 | 备选
# Specific concepts
项目 工程 专案 项目名称 | 规划 负责人
目标 阶段目标 要达到 做到什么 主要任务 想达到 希望实现 | 目的
规划 计划 路线图 开发计划 打算 怎么安排 先做什么 下一步 接下来 做什么准备 | 排期 目标
排期 日程 时间表 进度表 计划表 日程表 工期 时间安排 安排在 档期 | 里程碑 截止
里程碑 节点 阶段性目标 关键节点 | 交付
进度 进展 状态 现状 完成情况 做到哪 进行到哪 哪一步 到哪一步 哪个阶段 怎么样了 进度如何 进展如何 完成多少 到哪了 做完了吗 搞定了吗 做了多少 搞到哪 | 里程碑 阻碍
阻碍 障碍 卡点 瓶颈 卡在哪 被什么卡住 阻塞 困难 难点 | 风险
优先级 优先 先做 先处理 首要 最紧急 排第一 优先顺序 轻重缓急 | 重点
任务 待办 事项 工作项 要做什么 还要做 还有什么事 没做完 有什么要做 | 分工
分工 职责 职责划分 负责什么 做哪部分 各管什么 谁做什么 分配 责任划分 | 负责人 任务
需求 诉求 需求清单 客户要求 想要什么 用户需要 | 功能
功能 能力 能做什么 可以做什么 支持什么 有什么功能 | 用途
成果 产出 成品 交付物 做出什么 交什么 提交什么 | 交付
交付 交稿 提交 上交 交件 交接 交给 交差 | 截止 验收
验收 检查通过 怎样算完成 怎么算完成 合格标准 验收标准 通过条件 | 标准
标准 指标 规范 准则 怎么衡量 达标 合格 评判依据 | 验收
审批 批准 核准 审批人 签字 谁有权批 谁批 审批流程 | 申请 授权
申请 申办 办理 怎么申请 怎么办手续 手续 | 材料 审批
审核 评审 复核 审查 过审 检查 审核人 | 标准
会议 开会 例会 周会 早会 讨论会 碰头会 会上 会后 会前 | 议程 纪要
议程 议题 讨论什么 会议内容 聊什么 会议流程 | 会议
纪要 会议记录 会议纪要 会后记录 会上说 会议结论 | 决定 任务
反馈 意见 建议 评价 说了什么 怎么看 | 改进
改进 优化 改善 提升 如何改 怎么改 | 反馈
复盘 回顾 经验 教训 心得 反思 总结经验 | 改进
汇报 报告 周报 月报 工作汇报 报给谁
通知 告知 提醒 通告 消息 提示 通知谁
团队 小组 班底 组员 队员 队伍 | 成员 分工
电话 电话号码 手机号 联系电话 怎么打 打给谁 几号电话 | 联系人
邮箱 电子邮箱 邮件地址 电子邮件 email | 联系人
群聊 群组 微信群 群里 群号 入群
预算 经费 预算额 预计支出 能花多少 钱够不够 拨款 | 上限 费用 成本
费用 花费 花销 开支 支出 花多少钱 花了多少 要花多少 收费 多少钱 费用多少 要多少钱 开销 花了几块 几块钱 多少块 多少元 要多少银子 | 价格 预算
价格 价钱 售价 单价 定价 什么价 卖多少钱 怎么卖 多贵 价位 | 费用 报价
报价 报价单 报了多少 开价 询价 | 价格
金额 款项 数额 总额 总价 | 费用
成本 成本价 本钱 成本多少 造价 | 预算
付款 支付 付钱 打款 交钱 结账 买单 怎么付 缴费 付给谁 | 收款 金额
收款 收钱 收款方 收款人 收到账 到账 入账 | 账户
账户 账号 银行卡 卡号 收款账号 开户行
定金 订金 预付款 首付款 先付 首付 | 付款 尾款
尾款 余额 余款 剩余款项 还要付 | 付款
报销 报账 费用报销 走账 怎么报销 | 发票 凭证
发票 开票 发票抬头 抬头 税号 票据 | 报销
凭证 收据 单据 小票 证明材料 | 发票
折扣 优惠 打折 优惠券 减免 便宜多少 几折 | 价格
退款 退钱 返款 退费 返还 | 退货
退货 退换 换货 退回 | 售后 退款
售后 保修 质保 维修 售后服务 返修 | 客服
客服 客户服务 服务热线 咨询电话 | 联系
订单 订购 下单 订单号 购入 | 发货
采购 购置 购买 买什么 哪里买 买了什么 采买 进货 | 供应商 价格
供应商 供货商 厂商 供方 卖家 | 采购
发货 寄出 发出 寄件 配送 发运 几天发货 | 快递
快递 物流 运单 单号 快递公司 邮寄 包裹 | 收货 运费
运费 邮费 配送费 运输费用 包邮
收货 签收 收件 收件人 送到 寄到 | 地点
库存 存货 余量 剩多少 还剩多少 有货 缺货 存量 | 数量 仓库
仓库 库房 仓储 货架 | 存放
销售 销量 卖出 售出 成交 销售额 | 营收
营收 收入 收益 营业额 进账 | 利润
利润 净利润 盈利 赚了多少 利润率 | 成本 营收
客户 顾客 甲方 买家 委托方 | 联系人
合同 协议 合约 签约 条款 约定书 | 生效 违约
生效 正式执行 开始执行 实施日期 起效 | 日期
违约 违约金 赔偿 赔付 罚款 | 合同
招聘 招人 应聘 岗位 招聘要求 招募 | 面试 资格
面试 面谈 初试 复试 | 招聘
薪资 薪酬 工资 月薪 年薪 待遇 底薪 薪水 | 奖金
奖金 提成 绩效奖 年终奖
请假 休假 放假 年假 调休 假期 | 审批
考勤 打卡 上班 下班 出勤 工时 排班 值班 | 时间
培训 入职培训 培训班 培训内容 | 课程
平台 系统 设备 终端 运行环境 支持哪些平台 哪些设备 操作系统 哪些机器 哪些平台 哪些系统 | 兼容
兼容 适配 支持哪些 能运行 向下兼容 | 平台 版本
版本 版号 版本号 发行版 发布版 哪一版 第几版 什么版本 | 发布
安装 装好 怎么装 安装包 安装步骤 | 配置 依赖
配置 设置 选项 怎么设 配置项 配置文件 | 默认 参数
默认 缺省 初始值 默认值 出厂设置
依赖 依赖项 所需环境 前置组件 依赖库 | 版本
部署 上线 投产 发布到 部署环境 | 服务器 发布
发布 发版 发行 上架 推出 面世 | 版本
下线 下架 停用 停服 废弃 弃用
回滚 回退 降级 恢复旧版 | 恢复 版本
启动 运行 启用 开启 打开 怎么开 | 命令
关闭 关掉 退出 停止 关机 停止运行
命令 指令 命令行 脚本 怎么执行 运行命令
接口 api 接口地址 端点 调用方式 | 参数 返回值
参数 入参 传参 输入参数 请求参数 传什么
返回值 输出 返回结果 响应内容 出参
格式 文件类型 后缀 扩展名 什么格式 格式要求
文件 文档 资料 附件 文件名 哪个文件 | 路径
路径 目录 文件夹 所在目录 保存在哪 存到哪 保存位置 放哪个目录 本地路径 | 文件 存放
链接 网址 网站 地址栏 url 网页 入口 | 下载
下载 获取方式 哪里下载 从哪下 | 链接
上传 导入 传上去 上传文件
导出 另存为 保存为 输出文件 | 格式 路径
保存 存储 存档 写入 数据保存 存到 | 路径
备份 副本 备份文件 备份策略 容灾 | 恢复
恢复 还原 恢复数据 找回 复原 | 备份
删除 移除 清理 清空 删掉 去掉
同步 同步方式 同步频率 数据同步 一致性
搜索 查找 检索 查询 怎么找 搜不到 找不到 | 索引
索引 倒排索引 建索引 关键词 关键字
数据库 数据表 字段 表结构 库表 sql
服务器 主机 服务端 后端 server | 网络
网络 联网 连接 断网 上网 连不上 网络连接 | 故障
登录 登入 登陆 进不去 账号登录 登录方式 | 账户 密码
密码 口令 密钥 密码是多少 登录密码
权限 访问权 访问权限 哪些人能看 谁可以看 谁能访问 谁可以操作 | 授权
授权 许可 允许 访问控制 授权给谁 | 权限
隐私 保密 敏感信息 个人信息 脱敏 | 权限
故障 报错 错误 异常 出问题 坏了 不工作 失败 不能用 无法使用 怎么不行 崩溃 闪退 bug 打不开 开不起来 没反应 卡死 黑屏 失灵 出错 不能启动 | 排查 修复
排查 定位问题 故障排除 诊断 如何定位 调试 | 日志 原因
日志 记录文件 日志文件 log | 路径
修复 修好 解决 处理故障 修补 补丁 怎么修 | 方案
测试 验证 测试用例 自测 如何验证 怎么测 | 标准
性能 效率 卡顿 延迟 响应时间 运行速度 吞吐量 慢了 | 速度 改进
内存 占用内存 内存占用 ram
空间 磁盘 硬盘 占用空间 存储空间 | 容量
源码 源代码 代码 程序代码 代码库 | 仓库
界面 页面 界面设计 ui 屏幕 | 按钮
按钮 按键 点击 点哪里 按哪个 快捷键
用户 使用者 目标用户 用户群 | 对象
设计 设计理念 理念 设计思路 构思 创意
玩法 游戏性 核心玩法 怎么玩 玩什么 玩法循环 游戏机制 主要活动 | 规则 目标
角色 人物 主角 配角 主人公 人设 | 名称
剧情 故事 情节 故事线 故事梗概 剧本 | 角色 背景
场景 环境设定 场景设计 地图 关卡
风格 画风 美术风格 视觉风格 基调 | 颜色
颜色 色彩 配色 主色 主色调 主打色 色调 色系 什么色 哪种色 什么颜色 色值
外观 外形 造型 样子 长什么样 | 特征 颜色
字体 字号 字形 字体大小 排版
图片 照片 图像 插图 配图 图案 | 分辨率
分辨率 画幅 画面比例 宽高比 像素尺寸 | 尺寸
视频 影片 片子 影像 短片 | 时长
音频 声音 音效 配音 音量
音乐 配乐 背景音乐 歌曲 乐曲 bgm
版权 著作权 使用许可 可商用 商用 | 授权
作者 谁写 谁创作 撰写者 创作者 著者 作家 谁编 谁画 谁作
书籍 书名 图书 读物 哪本书 阅读 本书 | 作者
课程 上课 课表 课时 授课 教学 讲什么 学什么 | 老师
老师 教师 讲师 任课老师 导师 谁教 谁讲
学生 学员 同学 孩子 小朋友 儿童
学校 校园 院校 校区 教室 班级
作业 功课 练习题 课后练习 任务书 | 截止 交付
考试 测验 考核 考试内容 考什么 考点 | 成绩 复习
成绩 分数 得分 多少分 几分 评分 | 标准
复习 备考 学习计划 怎么学 | 重点
报名 报名方式 报名入口 怎么报名 如何参加 怎么参加 报名时间 注册 | 资格 截止
资格 资质 谁能参加 谁能报名 参加条件 报名条件 申请条件 | 条件
活动 比赛 赛事 聚会 聚餐 线下活动
准备 需要准备 要带 带上 带哪些 带什么东西 需要带 随身携带 携带 | 清单 材料
材料 资料清单 申请材料 提交材料 需要哪些资料 所需材料 | 证件 原料
证件 身份证 护照 证书 证明文件
预约 预订 预定 订位 预留 订座 | 时间
集合 集结 碰头 会合 汇合 碰面 集合点 见面 哪里见 在哪见 | 地点 时间
出发 启程 动身 出发地 起点 发车 何时走 几点走 什么时候走 | 时间
到达 抵达 终点 目的地 最后一站 到站 什么时候到 几点到 | 时间
交通 出行 交通工具 坐什么 怎么过去 怎么坐车 乘车 | 路线
公交 公交车 公共汽车 巴士 公交站 几路车 | 交通
地铁 地铁站 轨道交通 几号线 换乘 | 交通
火车 列车 高铁 动车 车次 火车站 | 交通
航班 飞机 机票 机场 起飞 登机 | 交通
停车 停车场 车位 停哪 哪里停车 停车位
门票 票价 入场费 买票 购票 | 价格
住宿 酒店 旅馆 宾馆 民宿 住哪 入住 退房 | 预约
行程 旅行 旅游 游玩 行程安排 去哪玩 景点 | 路线 排期
营业时间 开放时间 营业 开门 关门 几点开 几点关 打烊 开张 歇业 营业到 | 时间
天气 下雨 雨天 晴天 天气预报 | 温度
餐饮 吃饭 用餐 吃什么 饭菜 菜单 餐厅 | 地点
食材 配料 食物 原料表 食谱 需要哪些食材 | 用量
烹饪 菜谱 做菜 煮法 火候 烤制 烘焙 | 食材 步骤 温度
口味 味道 忌口 饮食偏好 爱吃 不吃
用量 分量 份量 剂量 放多少 加多少 该放多少 | 比例
储存 保鲜 保存方法 冷藏 冷冻 常温 怎么保存 | 保质期 温度
保质期 能放多久 能存多久 保存期限 | 到期
原料 用料 原材料 材质 什么做的 用什么做 制成 什么材料 | 组成
工具 器材 装备 用具 用什么工具
清洁 清洗 打扫 洗涤 怎么洗 清扫
保养 维护 检修 养护 如何保养 | 周期
住房 房子 房屋 房间 住宅 户型
租房 租金 房租 押金 房东 租期 | 合同
物业 物管 小区 物业管理 | 联系
宠物 猫咪 狗狗 小狗 小猫 猫粮 狗粮 | 喂养
喂养 喂食 喂几次 吃多少 饲养 喂一次 喂一回 喂多少 如何喂 | 用量 频率
植物 花草 盆栽 种植 浇水 施肥 | 保养
运动 锻炼 健身 训练 跑步 | 频率 时长
医院 就医 看病 复诊 门诊 挂号 诊所 科室 | 医生 预约
医生 大夫 医师 主治医师 | 联系人
药品 药物 用药 吃药 服用 服药 | 用量 频率
症状 不舒服 病情 表现 不适 | 医院
过敏 过敏原 过敏源 不能吃 | 禁止
软件 应用程序 应用 app 客户端 程序 | 平台 安装
硬件 机器 电脑 计算机 主板 处理器 显卡 | 配置
手机 移动端 手机端 平板 安卓 ios android | 平台
游戏 游玩模式 电子游戏 手游 端游 | 玩法
奖励 奖品 奖励机制 回报 奖金池 奖什么 给什么奖励
角色分工 队内职责 团队分工 分别做什么 各自负责 | 分工
难度 难易 有多难 难不难 难度级别
进度保存 存档点 自动保存 读档 | 保存
续费 续订 续期 自动续费 订阅费 | 到期 付款
退订 取消订阅 取消续费 取消自动续费 | 退款
会员 会籍 会员资格 会员卡 | 续费
押金退还 退押金 退还押金 | 退款 租房
开户 注册账户 开通账号 创建账号 | 账户
快递地址 收件地址 收货地址 寄到哪里 | 地点 收货
参加方式 入场方式 如何入场 怎么入场 参与方式 | 报名
签到 签到处 报到 入场 检票 | 地点 时间
交通费 车费 打车费 过路费 | 报销 费用
期限延长 延长时间 延长多久 能否延期 | 延期
维修人员 维修师傅 维修工 找谁修 | 售后 负责人
紧急联系 紧急联系人 紧急电话 遇到紧急情况 | 联系人 预案
性别 男女 男性 女性
年龄 多大年纪 多大岁数 几岁 多少岁 年龄限制
生日 出生日期 出生年月 哪年出生 哪天出生 | 日期
籍贯 家乡 故乡 老家 哪里人 哪儿人 | 地点
职业 工作岗位 工种 做什么工作 干什么工作 职位
偏好 喜欢 爱好 兴趣 偏爱 爱好什么 最爱
不喜欢 讨厌 不爱 反感 厌恶
纪念日 周年纪念 周年 哪天纪念 | 日期
丢失 遗失 弄丢 不见了 找不着
"""


def _compile():
    groups, links, labels, trie = [], [], {}, {}
    specific = 0
    for line in _ROWS.splitlines():
        if line.startswith("# Specific"):
            specific = len(groups)
        if not line or line.startswith("#"):
            continue
        left, _, right = line.partition("|")
        terms = tuple(left.split())
        index = len(groups)
        labels[terms[0]] = index
        groups.append(terms)
        links.append(right.split())
        for term in terms:
            node = trie
            for char in term:
                node = node.setdefault(char, {})
            if None in node:
                raise ValueError("Duplicate concept phrase " + term)
            node[None] = index
    edges = tuple(tuple(labels[word] for word in row) for row in links)
    vague = {labels[word] for word in (
        "内容 定义 时间 日期 名称 地点 最新 过去 最终 重点 数量 方案 结论"
        " 步骤 开始 结束 变化 原因 目的 成员 决定 方向 对象 适用"
    ).split()}
    weight = tuple(.43 if i in vague else .76 if i < specific else 1.
                   for i in range(len(groups)))
    return tuple(groups), edges, trie, weight


_TERMS, _EDGES, _TRIE, _WEIGHT = _compile()
NODE_COUNT = len(_TERMS)
_DURATION = _TRIE["时"]["长"][None]
_FREQUENCY = _TRIE["频"]["率"][None]
_PLACE = _TRIE["地"]["点"][None]


def _ascii_word(char):
    return char.isascii() and (char.isalnum() or char == "_")


def features(text: str) -> frozenset[int]:
    """Longest non-overlapping matches. Never cache the source document."""
    text = text.lower()
    hits = set()
    i, n = 0, len(text)
    root = _TRIE.get
    while i < n:
        node = root(text[i])
        if node is None or (text[i].isascii() and i and _ascii_word(text[i - 1])):
            i += 1
            continue
        best, end, j = None, i + 1, i + 1
        shorter = None
        while node is not None:
            if None in node and (not text[j-1].isascii() or j == n or not _ascii_word(text[j])):
                shorter = best if end == j - 1 else None
                best, end = node[None], j
            if j == n:
                break
            node = node.get(text[j])
            j += 1
        if best is not None:
            # Preserve the next word when a question's last syllable begins
            # another known phrase, e.g. 什么时候 + 到账, 几点 + 开始.
            if shorter is not None and end < n and text[end] in _TRIE.get(text[end-1], {}):
                best, end = shorter, end - 1
            if best == _DURATION and "一次" in text[end:end+5]:
                best = _FREQUENCY
            if best == _PLACE and text[i:end+1] == "在哪些":
                end = i + 1
            else:
                hits.add(best)
        i = end
    return frozenset(hits)


@lru_cache(maxsize=1024)
def _neighbors(index):
    # Two hops only along explicit edges. Down-weight generic intermediates.
    scores = {}
    for via in _EDGES[index]:
        for target in _EDGES[via]:
            if target != index and target not in _EDGES[index]:
                value = .21 * _WEIGHT[via] * (.65 + .35 * _WEIGHT[target])
                if value >= .10:
                    scores[target] = max(scores.get(target, 0.), value)
    return tuple(scores.items())


def expand(q: str, level: int = 3) -> dict[str, float]:
    """Additional cues only. Exact source terms are left to lexical search."""
    if level < 3:
        return {}
    q = q.lower()
    ids = sorted(features(q), key=lambda i: (-_WEIGHT[i], i))[:24]
    candidates = {}
    for i in ids:
        strength = .78 + .22 * _WEIGHT[i]
        for rank, word in enumerate(_TERMS[i]):
            if word not in q:
                candidates[word] = strength * (.99 if rank == 0 else max(.70, .94 - .025 * rank))
    if len(candidates) < 50:
        for i in ids:
            for target in _EDGES[i]:
                strength = (.36 + .14 * _WEIGHT[i]) * (.76 + .24 * _WEIGHT[target])
                for rank, word in enumerate(_TERMS[target][:3]):
                    if word not in q:
                        candidates[word] = max(candidates.get(word, 0.), strength - .05 * rank)
    if level >= 4 and len(candidates) < 50:
        for i in ids:
            for target, strength in _neighbors(i):
                for word in _TERMS[target][:1 if level == 4 else 2]:
                    if word not in q:
                        candidates[word] = max(candidates.get(word, 0.), strength)
    return dict(sorted(candidates.items(), key=lambda item: -item[1])[:50])


@lru_cache(maxsize=512)
def _query_weights(ids):
    # Cache concept IDs only. Search may score thousands of documents per query.
    total = sum(_WEIGHT[i] for i in ids)
    confidence = min(1., .64 + .18 * total + .10 * max(_WEIGHT[i] for i in ids))
    return tuple((i, confidence * _WEIGHT[i] / total) for i in sorted(ids))


def match(qfeatures: frozenset[int], docfeatures: frozenset[int]) -> float:
    """Weighted query coverage. Each query concept contributes at most once."""
    if not qfeatures or not docfeatures:
        return 0.
    score = 0.
    for i, weight in _query_weights(qfeatures):
        if i in docfeatures:
            score += weight
        else:
            related = 0.
            for target in _EDGES[i]:
                if target in docfeatures:
                    related = max(related, .40 * _WEIGHT[target])
            score += weight * related
    surplus = len(docfeatures) - max(5, 2 * len(qfeatures))
    if surplus > 0 and score:
        score /= sqrt(1. + .025 * surplus)
    return min(1., score)

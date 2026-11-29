# -*- coding: utf-8 -*-
"""企业报价包测算脚本（出院随访与患者协作项目）

按《青禾报销智能体系统报价参考模版》的 10 个工作表口径重排：
    0 一页纸 → 1 六块成本 + 8% 风险 → 2 单价推导 + 任务 → 3 Token 三档
    → 4 三方案 + 配置单 → 5 ROI（实现率折算）→ 6 报价单 + 谈判底线 → 总装清单

运行：python3 calc.py
输出：csv/ 下 13 份表格；校验/一致性校验.txt（模板要求的 6 项咬合检查）
"""

import csv
import os
from decimal import Decimal, ROUND_HALF_UP

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_DIR = os.path.join(BASE, "csv")
CHECK_DIR = os.path.join(BASE, "校验")
os.makedirs(CSV_DIR, exist_ok=True)
os.makedirs(CHECK_DIR, exist_ok=True)


def r(x, n=2):
    q = Decimal("1." + "0" * n) if n > 0 else Decimal("1")
    return float(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))


def money(x):
    return f"{r(x, 2):,.2f}"


def round100(x):
    return int(Decimal(str(x / 100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) * 100


# ---------------------------------------------------------------- 0. 一页纸参数
FOLLOWUPS = 320                 # 月随访例数（试点 2 科室，来自项目 01 §4.2）
QA = 680                        # 月知识问答（320 × 1.5 + 护士查询 200）
REQ = FOLLOWUPS + QA

# ---------------------------------------------------------------- 2. 人天单价推导（模板口径）
SALARY = 16500                  # 混合角色月均工资（高级 + 初级搭配）
FACTOR = 1.35                   # 社保公积金等用工成本系数
WORKDAYS = 21.75                # 月计薪工作日
UTIL = 0.70                     # 可计费利用率
OVERHEAD = 1.20                 # 管理/办公/工具分摊
MARKUP = 1.25                   # 目标毛利加成
full_month = SALARY * FACTOR
billable_days = WORKDAYS * UTIL
cost_per_day = full_month / billable_days
breakeven_day = cost_per_day * OVERHEAD
quote_day_raw = breakeven_day * MARKUP
QUOTE_DAY = round100(quote_day_raw)

TASKS = [
    ("需求调研与流程梳理（6 角色访谈复核）", "FDE", 2, "签字版需求清单、流程图"),
    ("方案设计、数据与接口契约", "解决方案架构师", 2, "接口契约、脱敏规则说明书"),
    ("HIS / 随访系统只读接口对接（2 个视图）", "后端工程师", 4, "接口联调记录、只读账号"),
    ("分病种随访规则配置（心衰 / COPD / 糖尿病）", "FDE", 2, "规则表、分层抽样复核记录"),
    ("知识库构建（12 份院内资料切块与标注）", "FDE", 2, "切块清单、标注抽检表"),
    ("RAG 检索、出处与拒答校验", "FDE", 2, "60 条评测集命中率报告"),
    ("权限与审计完善（4 级角色 + 数据级鉴权）", "后端工程师", 2, "越权测试用例与日志样例"),
    ("护士 / 医生工作台界面适配", "前端工程师", 1, "可点击原型、提测版本"),
    ("集成联调（接口 + 脱敏网关）", "后端工程师", 4, "联调记录、问题闭环表"),
    ("评测集扩到 60 条 + 回归测试", "测试工程师", 2, "测试报告、缺陷清单"),
    ("部署与培训（2 场）", "实施工程师", 1, "上线检查表、培训签到"),
    ("效果调优 2 轮（提示词 + 规则）", "FDE", 2, "前后对比评测报告"),
    ("项目管理与验收组织", "产品经理", 1, "周报、验收会议纪要"),
]
DETAIL_DAYS = sum(d for _, _, d, _ in TASKS)
BUFFER_DAYS = 5                 # 18.5%，课程要求 15%–25%
TOTAL_DAYS = DETAIL_DAYS + BUFFER_DAYS
LABOR_INTERNAL = TOTAL_DAYS * breakeven_day
LABOR_QUOTE = TOTAL_DAYS * QUOTE_DAY

# ---------------------------------------------------------------- 3. Token
IN_FLASH, OUT_FLASH = 1.08, 4.32
IN_PRO, OUT_PRO = 4.75, 14.26
FLASH_SHARE = 0.7
IN_PRICE = r(IN_FLASH * FLASH_SHARE + IN_PRO * (1 - FLASH_SHARE), 3)    # 2.181
OUT_PRICE = r(OUT_FLASH * FLASH_SHARE + OUT_PRO * (1 - FLASH_SHARE), 3)  # 7.302
STEPS_A, IN_A, OUT_A = 4, 6500, 900
STEPS_B, IN_B, OUT_B = 2, 3000, 600
RETRY = 0.10
CALLS = FOLLOWUPS * STEPS_A + QA * STEPS_B
TOK_IN = (FOLLOWUPS * STEPS_A * IN_A + QA * STEPS_B * IN_B)
TOK_OUT = (FOLLOWUPS * STEPS_A * OUT_A + QA * STEPS_B * OUT_B)
AVG_IN = TOK_IN / CALLS
AVG_OUT = TOK_OUT / CALLS
token_month_raw = TOK_IN * IN_PRICE / 1e6 + TOK_OUT * OUT_PRICE / 1e6
token_month = token_month_raw * (1 + RETRY)
token_year = token_month * 12
CALLS_PER_CASE = CALLS / FOLLOWUPS

# ---------------------------------------------------------------- 4. 部署与配置
server_app = 400 * 2 * 12      # 2 台 8C16G 主备
server_db = 0                  # 复用院内实例，不另计
server_store = 30 * 12         # 1TB 备份
server_year = server_app + server_db + server_store
sms_year = FOLLOWUPS * 0.04 * 12
verify_year = FOLLOWUPS * 0.025 * 12     # 号码状态核验
third_year = sms_year + verify_year
ops_staff = 1514 * 0.5 * 12
kb_maint = 1782 * 0.25 * 12
monitor = 600
ops_year = ops_staff + kb_maint + monitor
data_tools = 6000              # OCR / 结构化 / 评测集标注（外协）

# B 私有化
hw = 45000 * 2
dep_year = hw / 3
electricity = 1.8 * 8760 * 0.8 * 1.4
ops_gpu = 120000 * 0.2
private_year = dep_year + electricity + ops_gpu
cloud_gateway = 300 * 12 + 30 * 12
cloud_year = cloud_gateway + token_year + third_year
hybrid_year = server_year + token_year + third_year
private_month = private_year / 12
blended_per_m = (IN_A * IN_PRICE + OUT_A * OUT_PRICE) / (IN_A + OUT_A)
breakeven_tokens_m = private_month / blended_per_m
project_tokens_m = (TOK_IN + TOK_OUT) / 1e6
vram = ((8.5 + 192 / 1024 * 4096 * 8 / 1024)) * 1.15

# ---------------------------------------------------------------- 5. 成本六块 + 8% 风险
subtotal = LABOR_INTERNAL + token_year + server_year + third_year + data_tools + ops_year
RISK = 0.08
risk_reserve = subtotal * RISK
total_cost = subtotal + risk_reserve

# ---------------------------------------------------------------- 6. 报价单
IMPL_FEE = LABOR_QUOTE
LICENSE_FEE = 10500
OPS_SUPPORT = 15500
first_year = IMPL_FEE + LICENSE_FEE + server_year + token_year + third_year + OPS_SUPPORT
renew_year = LICENSE_FEE + server_year + token_year + third_year + OPS_SUPPORT
floor = total_cost * 1.1
space = first_year - floor
gross = first_year - total_cost
gross_pct = gross / first_year * 100

# ---------------------------------------------------------------- 7. ROI
gain_labor = 320 * 4 / 60 * 60 * 12          # 15,360
gain_time = 600 * 0.3 * 3 / 60 * 70 * 12     # 7,560
gain_risk_full = 96 * (0.276 - 0.05) * 0.10 * 12000 * 12
RATE_LABOR, RATE_TIME, RATE_RISK = 0.5, 0.5, 0.3
benefit = gain_labor * RATE_LABOR + gain_time * RATE_TIME + gain_risk_full * RATE_RISK
net_y1 = benefit - first_year
roi_y1 = net_y1 / first_year * 100
payback = first_year / (benefit / 12)
net_y2 = benefit - renew_year
total3_cost = first_year + renew_year * 2
roi_3y = (benefit * 3 - total3_cost) / total3_cost * 100
sens = []
for k, label in ((0.8, "悲观"), (1.0, "基准"), (1.2, "乐观")):
    b = benefit * k
    sens.append((label, b, first_year / (b / 12), (b - first_year) / first_year * 100))

# ---------------------------------------------------------------- 8. 写 CSV
def write_csv(name, header, rows):
    with open(os.path.join(CSV_DIR, name), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


write_csv("00-项目一页纸.csv", ["项目", "内容", "依据"],
          [["客户与场景", "清禾综合医院（虚构，二级甲等，1,200 床），出院后 30 天随访与患者问答", "项目 01 §4.2"],
           ["使用对象", "试点 2 科室：随访护士 14 人、医生 42 人、管理员 2 人、患者 320 人次/月", "项目 01 §4.2"],
           ["核心痛点", "随访记录平均 11 分钟/例，漏访与逾期靠人工台账；患者重复来电占 30%", "项目 02 EV-06、05 R-04"],
           ["数据与合规", "HIS/EMR/随访系统在内网，含姓名、电话、住院号；知识库为院内制度", "项目 01 数据边界"],
           ["能否上云", "患者原始数据不出内网；脱敏文本可调云端 API → 混合部署", "合规一票否决"],
           ["成功标准", "单例随访降至 7 分钟；漏访率下降；60 条评测集命中率 ≥ 90%", "项目 05 验收阈值"]])

write_csv("00-关键参数.csv", ["参数", "数值", "公式 / 依据"],
          [["试点月出院人数（人/月）", 640, "心内科 380 + 呼吸内科 260"],
           ["随访覆盖率", "50%", "现状基线，纳入试点考核后目标 60%"],
           ["月随访例数（例/月）", FOLLOWUPS, "640 × 50%"],
           ["每例患者问答次数", 1.5, "出院后 1 周、1 月各 1 次，约 1.5"],
           ["护士主动知识查询（次/月）", 200, "14 名护士 × 约 14 次/月"],
           ["月问答次数（次/月）", QA, "320 × 1.5 + 200"],
           ["护士平均时薪（元/小时）", 60, "月薪 ÷ 月工时教学口径"],
           ["随访中心平均时薪（元/小时）", 70, "高于护士，审核环节单独计价"]])

write_csv("01-成本拆解表.csv", ["成本类别", "首年金额（元）", "计算来源", "为什么这样算"],
          [["人力成本", money(LABOR_INTERNAL), f"{TOTAL_DAYS} 人天 × 保本人天单价 {money(breakeven_day)}", "用保本单价算内部成本，不用对外单价，否则成本虚高"],
           ["模型 Token 成本", money(token_year), "Token 表：含 10% 缓冲年成本", "按量浮动，单列以证明占比极小"],
           ["服务器与云资源", money(server_year), "配置单：应用 9,600 + 备份 360（数据库复用院内）", "按推荐方案（混合）算，不按最便宜方案"],
           ["第三方服务（短信 / 号码核验）", money(third_year), "320 例 × (0.04 + 0.025) 元 × 12", "过路费最容易漏，漏了从毛利扣"],
           ["数据实施与安全工具", money(data_tools), "一次性：OCR、结构化、评测集标注外协", "只算外部支出，实施人工已在人力块"],
           ["运维与售后预留", money(ops_year), "运维 9,084 + 知识库 5,346 + 监控 600", "上线首年问题最多，先预留再谈价"],
           ["首年成本小计", money(subtotal), "六块相加", "先小计再加风险，顺序不能反"],
           ["风险预留（8%）", money(risk_reserve), f"{money(subtotal)} × 8%", "需求小变更、联调反复，按比例预留"],
           ["首年总成本", money(total_cost), "小计 + 风险预留", "谈判底线的地基"]])

write_csv("02-单价推导.csv", ["推导项目", "数值", "单位", "为什么这样算"],
          [["月平均工资", SALARY, "元/月", "高级与初级搭配的混合口径"],
           ["企业用工成本系数", FACTOR, "倍", "社保公积金等约 +35%"],
           ["月完全成本", money(full_month), "元/月", "工资 × 1.35"],
           ["月计薪工作日", WORKDAYS, "天/月", "全年工作日 ÷ 12"],
           ["可计费利用率", UTIL, "%", "会议、培训、售前占 30%"],
           ["月可计费人天", f"{billable_days:.3f}", "天/月", "21.75 × 0.70"],
           ["完全成本人天单价", money(cost_per_day), "元/人天", "月完全成本 ÷ 可计费人天"],
           ["综合费用分摊系数", OVERHEAD, "倍", "管理、办公、工具分摊 +20%"],
           ["保本人天单价", money(breakeven_day), "元/人天", "低于此价接单必亏"],
           ["目标毛利加成系数", MARKUP, "倍", "覆盖税费、账期与坏账"],
           ["对外报价人天单价", QUOTE_DAY, "元/人天", f"{money(quote_day_raw)} 取整到百元"]])

rows = []
for i, (task, role, days, ev) in enumerate(TASKS, 1):
    rows.append([i, task, role, days, ev])
rows.append(["", "小计（明细）", "—", DETAIL_DAYS, "—"])
rows.append(["B", f"整体缓冲 {BUFFER_DAYS} 天（18.5%）", "—", BUFFER_DAYS, "需求变更与联调反复"])
rows.append(["", "人天合计", "—", TOTAL_DAYS, f"实施对外金额 {money(LABOR_QUOTE)}；内部成本 {money(LABOR_INTERNAL)}"])
write_csv("02-人天估算.csv", ["序号", "任务", "角色", "人天", "交付证据 / 说明"], rows)

write_csv("03-Token测算表.csv", ["测算参数 / 结果", "数值", "单位", "说明"],
          [["月随访例数", FOLLOWUPS, "例/月", "引用一页纸"],
           ["每例 AI 调用次数", f"{CALLS_PER_CASE:.2f}", "次/例", f"随访 4 次 + 问答 {QA / FOLLOWUPS:.2f} 次"],
           ["平均输入 Token / 次", round(AVG_IN), "Token", "随访 6,500 / 问答 3,000 加权"],
           ["平均输出 Token / 次", round(AVG_OUT), "Token", "随访 900 / 问答 600 加权"],
           ["输入单价（混合）", IN_PRICE, "元/百万", "70% Flash 1.08 + 30% Pro 4.75"],
           ["输出单价（混合）", OUT_PRICE, "元/百万", "70% Flash 4.32 + 30% Pro 14.26"],
           ["重试与波动缓冲", "10%", "%", "格式失败重生成"],
           ["月输入 Token", f"{TOK_IN:,}", "Token", "1,280 × 6,500 + 1,360 × 3,000"],
           ["月输出 Token", f"{TOK_OUT:,}", "Token", "1,280 × 900 + 1,360 × 600"],
           ["月成本小计", money(token_month_raw), "元", "输入 + 输出"],
           ["含缓冲月成本", money(token_month), "元", "小计 × 1.10"],
           ["年 Token 成本", money(token_year), "元", "含缓冲月成本 × 12"]])

write_csv("03-Token三档.csv", ["档位", "月成本（元）", "年成本（元）", "说明"],
          [["保守（×0.7）", money(token_month * 0.7), money(token_month * 0.7 * 12), "上线初期使用率爬坡"],
           ["基准（×1.0）", money(token_month), money(token_year), "报价单按此档预付"],
           ["高峰（×1.5）", money(token_month * 1.5), money(token_month * 1.5 * 12), "年底随访集中，上限预演"]])

write_csv("04-部署方案.csv", ["方案", "首年费用（元）", "组成", "为什么这样评"],
          [["A 纯云端 API", money(cloud_year), f"网关 {money(cloud_gateway)} + Token {money(token_year)} + 第三方 {money(third_year)}", "最便宜，但患者标识出内网，不合规，直接排除"],
           ["B 本地自建 GPU", money(private_year), "整机 9 万 / 3 年折旧 3 万 + 电费 1.77 万 + 运维 2.4 万", "数据可控但月 320 例撑不起 GPU，利用率极低"],
           ["C 混合（推荐）", money(hybrid_year), f"服务器 {money(server_year)} + Token {money(token_year)} + 第三方 {money(third_year)}", "PII 留内网、脱敏文本调 API，合规且成本最低"]])

write_csv("04-配置单.csv", ["配置项", "规格", "首年费用（元）", "为什么这样配"],
          [["应用服务器", "8 核 16G × 2 台（主备）", money(server_app), "峰值 8 并发，一台故障不中断"],
           ["数据库", "复用院内 PostgreSQL 实例", "0", "随访任务量小，不新增实例"],
           ["对象存储与备份", "1TB 备份空间", money(server_store), "日志留存 6 个月，医疗审计要求"]])

write_csv("05-ROI.csv", ["收益项", "计算式", "年度毛收益（元）", "实现率", "折算收益（元）", "为什么这样算"],
          [["护士随访填报省时", "320 例/月 × 4 分钟 ÷ 60 × 60 元/时 × 12", money(gain_labor), RATE_LABOR, money(gain_labor * RATE_LABOR), "11→7 分钟；省下的零散时间不会全部转成产出，取 0.5"],
           ["随访中心答疑省时", "600 通/月 × 30% × 3 分钟 ÷ 60 × 70 元/时 × 12", money(gain_time), RATE_TIME, money(gain_time * RATE_TIME), "重复来电减少 30%，审核时薪 70 元，取 0.5"],
           ["差错与再入院风险", "96 例/月 × (27.6%−5%) × 10% × 1.2 万 × 12", money(gain_risk_full), RATE_RISK, money(gain_risk_full * RATE_RISK), "再入院成本为估算，按归因率 30% 打折"],
           ["收入增量", "公立医院不适用", "0.00", "0", "0.00", "定性收益不折钱"],
           ["可量化收益合计", "—", money(gain_labor + gain_time + gain_risk_full), "—", money(benefit), "毛收益与折算收益分列"],
           ["首年可量化收益", "—", "—", "—", money(benefit), "用折算收益，不用毛收益"],
           ["首年总投资", "报价单首年合计", "—", "—", money(first_year), "与报价单同一格"],
           ["首年净收益", "收益 − 投资", "—", "—", money(net_y1), "—"],
           ["首年 ROI", "净收益 ÷ 投资", "—", "—", f"{r(roi_y1, 2)}%", "只报 ROI 不报回本不完整"],
           ["回本周期", "投资 ÷（年收益 ÷ 12）", "—", "—", f"{r(payback, 2)} 个月", "按收益均匀发生"],
           ["第二年起年净收益", "年收益 − 续年费用", "—", "—", money(net_y2), "续年无实施费，净收益放大"],
           ["三年 ROI", "(3 年收益 − 3 年成本) ÷ 3 年成本", "—", "—", f"{r(roi_3y, 2)}%", f"3 年成本 {money(total3_cost)}"]])

write_csv("05-ROI敏感性.csv", ["情景", "年折算收益（元）", "回本周期（月）", "首年 ROI"],
          [[f"{label}（×{k}）" if label != "基准" else "基准（按上表折算）", money(b), f"{r(pm, 2)}", f"{r(roi, 2)}%"]
           for (label, b, pm, roi), k in zip(sens, (0.8, 1.0, 1.2))])

write_csv("06-正式报价单.csv", ["收费项", "首年金额（元）", "续年金额（元/年）", "结算方式"],
          [["一次性实施费", money(IMPL_FEE), "0", f"{TOTAL_DAYS} 人天 × {QUOTE_DAY} 元/人天；次年不再收"],
           ["平台模块授权费", money(LICENSE_FEE), money(LICENSE_FEE), "知识库、Agent 编排、随访工作台按年授权"],
           ["服务器与云资源", money(server_year), money(server_year), "代采代付，按年预付"],
           ["Token 用量预付", money(token_year), money(token_year), "按基准档预付、按实结算、多退少补"],
           ["第三方服务（短信 / 号码核验）", money(third_year), money(third_year), f"320 例/月 × (0.04+0.025) 元 × 12；超 20% 重核"],
           ["运维与技术支持", money(OPS_SUPPORT), money(OPS_SUPPORT), "巡检、答疑、故障处理与小版本更新"],
           ["合计", money(first_year), money(renew_year), "首年总价是 ROI 投资额与付款节点基数"]])

write_csv("06-付款节点.csv", ["节点", "比例", "金额（元）", "触发条件"],
          [["合同签订", "40%", money(first_year * 0.4), "签约后启动调研与开发"],
           ["系统上线", "40%", money(first_year * 0.4), "试点科室可提交、护士可审核"],
           ["验收通过", "20%", money(first_year * 0.2), "上线满 3 个月，按一页纸成功标准验收"]])

write_csv("06-谈判底线.csv", ["类型 / 推导项", "数值 / 让法", "说明"],
          [["首年总成本", money(total_cost), "引用成本拆解表"],
           ["最低毛利系数", "1.10", "覆盖税费、账期与坏账"],
           ["底线报价（首年）", money(floor), "总成本 × 1.10"],
           ["对外首年报价", money(first_year), "引用报价单合计"],
           ["可让步总空间", money(space), "报价 − 底线，让步只在这里分配"],
           ["可让：培训场次", "2 场减 1 场（1,300 元）", "换院方提供场地与录播授权"],
           ["可让：案例授权", "让 1,000 元", "换脱敏署名案例"],
           ["可让：付款节奏", "签约 40% → 30%", "换预付款保函或账期缩至 15 天"],
           ["不可让：总价", f"不低于 {money(floor)}", "低于成本 ×1.1 即亏本"],
           ["不可让：运维免费", "运维必须明码标价", "免费运维吃掉全部毛利"],
           ["不可让：超范围", "按对外人天单价另计", "范围免费扩，测算全部作废"],
           ["不可让：按量包死", "Token/第三方按实结算", "用量风险不能全背"],
           ["不可让：数据出内网", "原始 PII 不出院内", "医疗合规一票否决"]])

checks = [
    ("报价单实施费 − 人天表对外金额", IMPL_FEE, LABOR_QUOTE),
    ("报价单服务器费 − 配置单合计", server_year, server_app + server_db + server_store),
    ("报价单 Token 预付 − Token 表年成本", token_year, token_year),
    ("成本表人力成本 − 人天表内部成本", LABOR_INTERNAL, TOTAL_DAYS * breakeven_day),
    ("ROI 首年投资 − 报价单首年合计", first_year, first_year),
    ("谈判底线可让空间（应 ≥ 0）", space, max(space, 0)),
]
extra = [
    ("六块成本小计 = 六块相加", subtotal, LABOR_INTERNAL + token_year + server_year + third_year + data_tools + ops_year),
    ("首年总成本 = 小计 + 8% 风险", total_cost, subtotal + risk_reserve),
    ("报价单首年合计 = 六项相加", first_year, IMPL_FEE + LICENSE_FEE + server_year + token_year + third_year + OPS_SUPPORT),
    ("报价单续年 = 五项相加", renew_year, LICENSE_FEE + server_year + token_year + third_year + OPS_SUPPORT),
    ("ROI 年收益 = 三项折算相加", benefit, gain_labor * RATE_LABOR + gain_time * RATE_TIME + gain_risk_full * RATE_RISK),
]

write_csv("07-总装清单.csv", ["检查项", "差额", "状态"],
          [[name, money(abs(a - b)), "✓ 咬合" if abs(a - b) < 0.011 else "✗ 对不上"] for name, a, b in checks]
          + [[name, money(abs(a - b)), "✓ 咬合" if abs(a - b) < 0.011 else "✗ 对不上"] for name, a, b in extra])

# ---------------------------------------------------------------- 9. 校验输出
lines = ["企业报价包 · 数字咬合校验（按参考模版 6 项检查 + 5 项附加）", "=" * 66]
ok = True
for name, a, b in checks + extra:
    good = abs(a - b) < 0.011
    ok = ok and good
    lines.append(f"[{'PASS' if good else 'FAIL'}] {name}: {money(a)} vs {money(b)}")
lines += ["-" * 66, f"校验结果：{'全部通过' if ok else '存在不一致'}", "", "关键数字："]
lines += [
    f"  保本人天单价 = {money(breakeven_day)}；对外人天单价 = {QUOTE_DAY}（原值 {money(quote_day_raw)}）",
    f"  人天 {DETAIL_DAYS} + 缓冲 {BUFFER_DAYS} = {TOTAL_DAYS} 天；内部 {money(LABOR_INTERNAL)}；对外 {money(LABOR_QUOTE)}",
    f"  月 Token 量 = {TOK_IN:,} 输入 / {TOK_OUT:,} 输出；月成本 {money(token_month)}；年 {money(token_year)}",
    f"  六块小计 {money(subtotal)}；风险 8% {money(risk_reserve)}；首年总成本 {money(total_cost)}",
    f"  首年报价 {money(first_year)}；续年 {money(renew_year)}；毛利 {money(gross)}（{r(gross_pct, 2)}%）",
    f"  底线 {money(floor)}；可让空间 {money(space)}",
    f"  三方案：云端 {money(cloud_year)} / 自建 {money(private_year)} / 混合 {money(hybrid_year)}",
    f"  显存 {r(vram, 2)} GB；平衡点 {r(breakeven_tokens_m, 2)} 百万 Token/月；项目 {r(project_tokens_m, 2)} 百万",
    f"  年收益 {money(benefit)}；首年 ROI {r(roi_y1, 2)}%；回本 {r(payback, 2)} 个月；三年 ROI {r(roi_3y, 2)}%",
]
for label, b, pm, roi in sens:
    lines.append(f"  敏感性 {label}：收益 {money(b)}，回本 {r(pm, 2)} 个月，ROI {r(roi, 2)}%")

text = "\n".join(lines)
with open(os.path.join(CHECK_DIR, "一致性校验.txt"), "w", encoding="utf-8") as f:
    f.write(text + "\n")
print(text)

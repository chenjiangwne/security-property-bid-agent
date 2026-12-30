#!/usr/bin/env python3
"""保安物业扫标：纯代码规则版解析器（不接 AI）。

证明一件事：公告字段规整时，关键词 + 正则 + 规则打分就能跑通
采集后的筛选环节。采集（定时抓公开公告页）与推送不在本文件内。

用法：python3 scanner_rules.py   # 跑内置样本自测
"""
import re
from datetime import date

KEYWORDS = ["保安服务", "安保服务", "特保", "物业保安", "秩序维护",
            "门卫", "巡逻", "消控", "物业管理服务", "后勤服务"]
EXCLUDE = ["设备采购", "监控安装", "安防工程", "服装采购", "保安培训",
           "消防维保", "电梯维保", "设备维保"]
DISTRICTS = ["浦东", "松江", "黄浦", "徐汇", "长宁", "静安", "普陀", "虹口",
             "杨浦", "闵行", "宝山", "嘉定", "金山", "青浦", "奉贤", "崇明"]


def parse(text: str) -> dict:
    """从公告原文抽字段。抽不到的留 None，不编造。"""
    out = {"title": None, "budget_wan": None, "district": None,
           "need_security_license": "保安服务许可证" in text,
           "sme_reserved": ("预留采购份额" in text or "中小企业" in text),
           "doc_deadline": None, "bid_deadline": None, "hits": [], "excluded": []}
    m = re.search(r"项目名称[:：]\s*([^\n，。]+)", text)
    if m:
        out["title"] = m.group(1).strip()
    m = re.search(r"预算金额[（(]?元[）)]?[:：]?\s*([\d,]+(?:\.\d+)?)", text)
    if not m:
        m = re.search(r"预算金额[:：]\s*([\d.]+)\s*万元", text)
        if m:
            out["budget_wan"] = float(m.group(1))
    else:
        out["budget_wan"] = round(float(m.group(1).replace(",", "")) / 10000, 2)
    for d in DISTRICTS:
        if d in text:
            out["district"] = d
            break
    # 获取文件时间段取结束日；投标/响应截止取明确标注的那行
    m = re.search(r"获取(?:招标|采购)文件.*?(\d{4})年(\d{1,2})月(\d{1,2})日\s*至\s*(\d{4})年(\d{1,2})月(\d{1,2})日", text, re.S)
    if m:
        out["doc_deadline"] = f"{m.group(4)}-{int(m.group(5)):02d}-{int(m.group(6)):02d}"
    m = re.search(r"(?:提交投标文件截止时间|响应文件提交.*?截止时间|截止时间)[:：]\s*(\d{4})年(\d{1,2})月(\d{1,2})日", text, re.S)
    if m:
        out["bid_deadline"] = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    out["hits"] = [k for k in KEYWORDS if k in text]
    out["excluded"] = [k for k in EXCLUDE if k in text]
    return out


def score(p: dict, profile: dict, today: date) -> tuple[int, list[str]]:
    """按公司画像打分。profile: has_license / districts / min_budget_wan"""
    s, why = 0, []
    if p["excluded"] and not p["hits"]:
        return -100, [f"排除词命中：{'/'.join(p['excluded'])}"]
    if p["hits"]:
        s += 30; why.append(f"关键词：{'/'.join(p['hits'][:3])}")
    if p["need_security_license"]:
        if profile["has_license"]:
            s += 15; why.append("要保安许可证，你有")
        else:
            return -100, ["要保安许可证，你没有，投不了"]
    if p["district"] and p["district"] in profile["districts"]:
        s += 20; why.append(f"{p['district']}区，你的主场")
    if p["budget_wan"]:
        if p["budget_wan"] >= profile["min_budget_wan"]:
            s += 20; why.append(f"预算{p['budget_wan']}万，达标")
        else:
            s -= 20; why.append(f"预算{p['budget_wan']}万，低于下限")
    if p["sme_reserved"]:
        s += 10; why.append("中小企业预留")
    if p["doc_deadline"]:
        days = (date.fromisoformat(p["doc_deadline"]) - today).days
        if days < 0:
            return -50, ["获取文件期已过"]
        s += 15 if days >= 3 else 5
        why.append(f"获取文件还剩{days}天")
    return s, why


SAMPLES = [
    ("浦东特保",
     "项目名称：城市综合管理特保服务（高行华高区域） 预算金额（元）：4460000元 "
     "本项目的特定资格要求：须具有《保安服务许可证》；不允许转包、分包。"
     "三、获取招标文件 时间：2026年12月25日至2027年01月04日 地点：上海市政府采购网 "
     "提交投标文件截止时间：2027年01月19日 10:30 开标地点：上海市浦东新区向城路58号"),
    ("松江福利院物业",
     "项目名称：松江社会福利院2027年物业管理服务 预算金额（元）：1799000元 "
     "服务内容包括值守岗（消控岗）、值守岗（门卫）、巡逻岗、保洁服务、维修服务、绿化服务。"
     "三、获取采购文件 时间：2026年12月24日至2026年12月31日 地点：上海市政府采购网 "
     "四、响应文件提交 截止时间：2027年01月15日 10:00 本项目为预留采购份额采购项目"),
    ("设备类误报样本",
     "项目名称：上海市嘉定区安亭医院设备维保项目 预算金额（元）：3300000元 "
     "服务内容涵盖设备故障维修、预防性保养。获取招标文件 时间：2026年12月25日至2027年01月04日 "
     "提交投标文件截止时间：2027年01月15日 10:00"),
]

if __name__ == "__main__":
    profile = {"has_license": True, "districts": ["浦东", "松江"], "min_budget_wan": 100}
    today = date(2026, 12, 30)
    for name, text in SAMPLES:
        p = parse(text)
        s, why = score(p, profile, today)
        print(f"[{name}] 分数={s} 预算={p['budget_wan']}万 区={p['district']} "
              f"获取截止={p['doc_deadline']} 投标截止={p['bid_deadline']}")
        print(f"  理由：{'；'.join(why)}")

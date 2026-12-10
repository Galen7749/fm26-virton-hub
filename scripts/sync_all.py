"""
懂球云 (FM26 Companion Hub) 零 AI 介入全自动同步总控脚本 (scripts/sync_all.py)
严格遵循最小改动原则（不破坏现有前端 UI 和 JSON Schema）：
1. 定位最新 .fm 存档
2. 整合执行 build_rich_squad.py 与 sync_real_transfers.py
3. 全自动同步 standings_multi.json（含波甲、比甲及已加载主流联赛，强制 Sanity Check）
4. 全自动增量 Upsert all_matches.json（严防漏场，保留已有精修战报，严禁非 GK 错置门将）
5. 全自动同步 followed_clubs.json 与 Manager OS (manager_phone.json / career.json)
6. 程序化增量生成 news_articles.json / ticker_matches.json / community_posts.json / news.json / community.json
7. 全站统一将主帅旧名修正为 徐烨苏 (Yesu Xu)
"""
import datetime
import glob
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
import fmsave

SCRIPTS_DIR = Path(__file__).parent
ROOT_DIR = SCRIPTS_DIR.parent
DATA_DIR = ROOT_DIR / "web" / "src" / "data"
SAVE_DIR = Path(r"C:\Users\Administrator\Documents\Sports Interactive\Football Manager 2024\games")

sys.path.insert(0, str(SCRIPTS_DIR))
import build_rich_squad
import sync_real_transfers

# ============================================================
# 1. 全站统一字典配置
# ============================================================

COACH_DISPLAY_FULL = "徐烨苏 (Yesu Xu)"
COACH_DISPLAY_SHORT = "徐烨苏"

# 俱乐部译名字典 (按 club_uid)
CLUB_ZH_MAP = {
    129566: ("奥波莱奥德拉", "ODR"),
    717323: ("拉多米亚克", "RAD"),
    1456: ("华沙莱吉亚", "LEG"),
    1300880: ("维斯拉克拉科", "WIS"),
    722113: ("琴斯托霍瓦", "CZE"),
    710033: ("乔治罗尼亚比亚韦斯托克", "JAG"),
    1452: ("扎布热戈尔尼克", "ZAG"),
    1469: ("KGHM卢宾扎格列比", "LUB"),
    1455: ("波兹南莱赫", "LEC"),
    1451: ("GKS卡托维兹", "KAT"),
    129581: ("克拉科维亚", "CRA"),
    1467: ("罗兹维泽夫", "WID"),
    714217: ("莫托路宾", "MOT"),
    1300882: ("弗罗茨瓦夫西里西亚", "SLA"),
    1457: ("普沃茨克维斯瓦", "PLO"),  # 纠正 FM 原生误译 "华沙普洛克"
    2000028448: ("维彻兹塔克拉库瓦", "WIE"),
    1460: ("罗切霍茹夫", "RUC"),
    710013: ("莱格尼察铜业", "MIE"),
    # 意乙/意甲核心
    1179: ("威尼斯", "VEN"),
    2000477989: ("布雷西亚", "BRE"),
    2215: ("比萨", "PIS"),
    829172: ("南蒂罗尔", "SUD"),
    1164: ("雷吉亚纳", "REG"),
    1135: ("国际米兰", "INT"),
    1099: ("AC米兰", "MIL"),
    1139: ("尤文图斯", "JUV"),
    1106: ("亚特兰大", "ATA"),
    2201: ("维罗纳", "VER"),
    # 比甲核心
    292: ("维尔通精英", "VIR"),
    186: ("皇家布鲁日", "BRU"),
    256: ("安德莱赫特", "AND"),
    232: ("梅赫伦", "MEC"),
    289: ("韦斯特尔洛", "WES"),
    247: ("马斯梅赫伦", "MAA"),
}

PLAYER_ZH_MAP = {
    "Kacper Przybyłko": ("卡克佩尔·普日比乌科", "卡克佩尔"),
    "Jordy Soladio": ("乔丹·索拉迪奥", "索拉迪奥"),
    "Patryk Szysz": ("帕特里克·希什", "希什"),
    "Babacar Dione": ("巴巴卡尔·迪奥内", "迪奥内"),
    "Tomasz Gajda": ("托马斯·加伊达", "加伊达"),
    "Adrian Liber": ("阿德里安·利贝尔", "利贝尔"),
    "Edoardo Iannoni": ("爱德华多·伊安诺尼", "伊安诺尼"),
    "Krystian Palacz": ("克里斯蒂安·帕拉茨", "帕拉茨"),
    "Mateusz Spychała": ("马特乌什·斯皮哈瓦", "斯皮哈瓦"),
    "Jacky Donkor": ("贾基·多恩科尔", "多恩科尔"),
    "Jakub Szrek": ("雅库布·什雷克", "什雷克"),
    "Marin Pilj": ("马林·皮尔伊", "皮尔伊"),
    "Miłosz Mleczko": ("米沃什·姆莱奇科", "姆莱奇科"),
    "Artur Haluch": ("阿尔图尔·哈卢赫", "哈卢赫"),
    "Junya Suzuki": ("铃木淳也", "铃木淳也"),
    "Andrew Privett": ("安德鲁·普里维特", "普里维特"),
    "Jilmar": ("希尔马", "希尔马"),
    "Nemanja Mijušković": ("内马尼亚·米尤斯科维奇", "米尤斯科维奇"),
    "Cássio": ("卡西奥", "卡西奥"),
    "Wang Yudong": ("王钰栋", "王钰栋"),
    "Milton Valenzuela": ("米尔顿·巴伦苏埃拉", "巴伦苏埃拉"),
    "Gonzalo Piñeiro": ("贡萨洛·皮涅罗", "皮涅罗"),
    "José Alberti": ("何塞·阿尔贝蒂", "阿尔贝蒂"),
    "Michał Feliks": ("米哈乌·费利克斯", "费利克斯"),
    "Stanisław Gieroba": ("斯坦尼斯瓦夫·吉耶罗巴", "吉耶罗巴"),
    "Branislav Spáčil": ("布拉尼斯拉夫·斯帕奇尔", "斯帕奇尔"),
    "Franciszek Franczak": ("弗朗契斯扎克·弗兰恰克", "弗兰恰克"),
    "Szymon Szkliński": ("希蒙·什克林斯基", "什克林斯基"),
    "Mathieu Scalet": ("马修·斯卡莱", "斯卡莱"),
    "Neo Rapoo": ("尼奥·拉普", "拉普"),
    "Gyrano Kerk": ("吉拉诺·克尔克", "克尔克"),
    "Sahmkou Camara": ("萨姆库·卡马拉", "卡马拉"),
    "Reggie Walsh": ("雷吉·沃尔什", "沃尔什"),
    "Jakub Mądrzyk": ("雅库布·蒙德日克", "蒙德日克"),
    "Miłosz Matysik": ("米沃什·马蒂西克", "马蒂西克"),
    "Artemijus Tutyškinas": ("阿尔特米尤斯·图蒂什基纳斯", "图蒂什基纳斯"),
    "Amadou Danté": ("阿马杜·丹特", "丹特"),
    "Michał Gusta": ("米哈乌·古斯塔", "古斯塔"),
    "Kamil Pędzich": ("卡米尔·彭齐赫", "彭齐赫"),
    # Venezia FC
    "Silas Huber": ("西拉斯·胡贝尔", "胡贝尔"),
    "Kota Tawaratsumida": ("俵积田晃太", "俵积田"),
    "Akor Adams": ("阿科尔·亚当斯", "亚当斯"),
    "Armel Bella-Kotchap": ("阿梅尔·贝拉-科查普", "科查普"),
    "Luis Quintero": ("路易斯·金特罗", "金特罗"),
    "Warren Bondo": ("沃伦·邦多", "邦多"),
    "Gianluca Busio": ("詹卢卡·布西奥", "布西奥"),
    "Mattéo Tramoni": ("马泰奥·特拉莫尼", "特拉莫尼"),
    "Albion Rrahmani": ("阿尔比恩·拉赫马尼", "拉赫马尼"),
    "Almugera Kabar": ("阿尔穆格拉·卡巴尔", "卡巴尔"),
    "Elijah Dijkstra": ("伊莱贾·代克斯特拉", "代克斯特拉"),
    "Vasco Moreira": ("瓦斯科·莫雷拉", "莫雷拉"),
    "Lamine Fanne": ("拉明·范内", "范内"),
    "Andrea Adorante": ("安德烈亚·阿多兰特", "阿多兰特"),
    "Marin Šverko": ("马林·什韦尔科", "什韦尔科"),
    "Max Arfsten": ("马克斯·阿夫斯滕", "阿夫斯滕"),
    "Þórir Jóhann Helgason": ("索里尔·赫尔加松", "赫尔加松"),
    "Przemysław Frankowski": ("普热梅斯瓦夫·弗兰科夫斯基", "弗兰科夫斯基"),
    "Michael Venturi": ("迈克尔·文图里", "文图里"),
    "Matteo Dagasso": ("马泰奥·达加索", "达加索"),
    "Marko Farji": ("马尔科·法尔吉", "法尔吉"),
    "Edoardo Mariani": ("爱德华多·马里亚尼", "马里亚尼"),
    "Redouane Halhal": ("里杜安·哈尔哈尔", "哈尔哈尔"),
    "Davide Donadei": ("达维德·多纳代伊", "多纳代伊"),
    "Yevgen Morozov": ("叶夫根·莫罗佐夫", "莫罗佐夫"),
    "Mario Perlingieri": ("马里奥·佩林吉耶里", "佩林吉耶里"),
    "Aleksander Wyganowski": ("亚历山大·维加诺夫斯基", "维加诺夫斯基"),
    "Alejandro Garnacho": ("亚历杭德罗·加纳乔", "加纳乔"),
    "Mattia Viti": ("马蒂亚·维蒂", "维蒂"),
    "Che Adams": ("切·亚当斯", "亚当斯"),
    "Danila Krutov": ("达尼拉·克鲁托夫", "克鲁托夫"),
}

GK_NAMES = {"Miłosz Mleczko", "Artur Haluch", "Jakub Mądrzyk", "Kamil Pędzich", "Silas Huber", "Thomas Vincensini", "Kelyan Cavelier"}
WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 18 个差异化球迷昵称与 IP 属地池
FAN_POOL = [
    ("西里西亚看球客", "波兰 · 奥波莱"),
    ("奥波莱老铁", "波兰 · 弗罗茨瓦夫"),
    ("战术板侦探", "北京"),
    ("波兰留洋观察", "上海"),
    ("红白死忠1945", "波兰 · 华沙"),
    ("高姆山谷老球迷", "比利时 · 维尔通"),
    ("数据流球探", "广东 · 深圳"),
    ("深夜看波甲", "浙江 · 杭州"),
    ("绿茵键盘侠", "江苏 · 南京"),
    ("东欧足球指南", "德国 · 慕尼黑"),
    ("球场边线摄影师", "四川 · 成都"),
    ("FM26骨灰玩家", "湖北 · 武汉"),
    ("欧洲二级联赛通", "英国 · 曼彻斯特"),
    ("熬夜看球党", "广东 · 广州"),
    ("前场压迫拥趸", "陕西 · 西安"),
    ("看台第十二人", "山东 · 青岛"),
    ("中欧体育连线", "辽宁 · 大连"),
    ("理性看球不喷人", "福建 · 厦门"),
]

COMMENT_TEMPLATES = {
    "big_win": [
        "这比分简直降维打击！{team} 今天前场配合太流畅了，{mvp} 状态火热得发烫！",
        "徐指导的 4-1-1-4 两翼齐飞彻底打穿对手防线，门将 {gk} 也稳得一批，看爽了！",
        "攻防两端全面碾压，这场大胜直接把士气拉满，继续保持这股势头！",
        "从第一分钟压迫到最后一分钟，这种强度在联赛里真是独一档的存在。",
    ],
    "narrow_win": [
        "太解气了！一球小胜拿下关键 3 分，{mvp} 在关键时刻永远靠得住！",
        "硬仗就得这么踢，防守端顶住压力，反击一剑封喉，徐指导临场调整真稳！",
        "虽然赢球过程惊险，但强队底蕴就是在这种比赛里一点点踢出来的。",
        "门将 {gk} 和后防线今晚居功至伟，三分到手比什么都实在！",
    ],
    "draw": [
        "客场能拿 1 分完全可以接受，双方拼抢强度很大，{mvp} 发挥依然在线。",
        "有遗憾但也能看到韧性，防线在最后阶段顶住了对手的反扑，稳步抢分就行。",
        "平局略微可惜，几个机会差一点点，但整体战术执行力没毛病，下场继续加油。",
        "联赛漫长，客场不丢分就是胜利，徐指导轮换也保留了主力体能。",
    ],
    "loss": [
        "这场确实被对手针对了，体能和防线轮换有点吃紧，赶紧复盘调整吧。",
        "输球不可怕，早点暴露中后场转换的问题对后面冲刺反而是好事。",
        "对手把握机会能力太强了，希望徐指导下一轮尽快做出针对性调整。",
        "虽然结果不如意，但 {mvp} 拼到了最后，球迷继续支持主队！",
    ],
}


def get_latest_save() -> Path:
    saves = sorted(SAVE_DIR.glob("*.fm"), key=lambda x: -os.path.getmtime(x))
    if not saves:
        raise FileNotFoundError(f"未在 {SAVE_DIR} 找到任何 .fm 存档文件")
    return saves[0]


def clean_club_name(club_uid, raw_name: str):
    if club_uid in CLUB_ZH_MAP:
        return CLUB_ZH_MAP[club_uid]
    cleaned = (raw_name or f"Club_{club_uid}").replace("足球俱乐部", "").replace("体育俱乐部", "").strip()
    code = "".join(ch for ch in cleaned.upper() if ch.isascii() and ch.isalpha())[:3] or "CLB"
    return cleaned, code


def sanitize_coach_names_in_data():
    """全站统一将 耶稣·徐 / 耶稣 徐 / Xu Jesus 修正为 徐烨苏 (Yesu Xu)"""
    replacements = [
        ("耶稣·徐 (Xu Jesus)", COACH_DISPLAY_FULL),
        ("耶稣 徐 (Xu Jesus)", COACH_DISPLAY_FULL),
        ("耶稣·徐", COACH_DISPLAY_SHORT),
        ("耶稣 徐", COACH_DISPLAY_SHORT),
        ("Xu Jesus", "Yesu Xu"),
    ]
    count = 0
    for jf in DATA_DIR.glob("*.json"):
        try:
            text = jf.read_text(encoding="utf-8")
            orig = text
            for old, new in replacements:
                text = text.replace(old, new)
            if text != orig:
                jf.write_text(text, encoding="utf-8")
                count += 1
        except Exception:
            pass
    print(f"✅ 主帅译名统一清洗完成 (更新 {count} 个数据文件)")


def validate_league_table(rows, label: str):
    assert len(rows) >= 2, f"{label} 球队数量异常: {len(rows)}"
    total_w = sum(r["won"] for r in rows)
    total_l = sum(r["lost"] for r in rows)
    total_gf = sum(r["gf"] for r in rows)
    total_ga = sum(r["ga"] for r in rows)
    total_gd = sum(r["gd"] for r in rows)
    assert total_w == total_l, f"{label} Sanity Check 失败: sum(wins)={total_w} != sum(losses)={total_l}"
    assert total_gf == total_ga, f"{label} Sanity Check 失败: sum(gf)={total_gf} != sum(ga)={total_ga}"
    assert total_gd == 0, f"{label} Sanity Check 失败: sum(gd)={total_gd} != 0"
    print(f"  ✅ {label} Sanity Check 通过: {len(rows)} 队 | 胜=负={total_w} | 进=失={total_gf} | GD=0")


def sync_standings(save, team_to_club, players_info):
    """全自动提取 pol_d1, bel_d1 及已加载主流联赛的完整积分榜、射手榜、助攻榜"""
    standings_path = DATA_DIR / "standings_multi.json"
    sdata = json.loads(standings_path.read_text(encoding="utf-8"))

    all_tables = list(save.league_tables())
    all_pss = list(save.player_season_stats())

    # 目标联赛识别器 (按名称关键词/特定 club_uid + 球队数量精确识别)
    def match_league(lt):
        cid_set = {team_to_club.get(r.team_id, (None,))[0] for r in lt.rows}
        names_str = "|".join(team_to_club.get(r.team_id, (None, ""))[1] for r in lt.rows)
        n = len(lt.rows)
        comp = getattr(lt, "competition_id", None)
        if comp == 23 and 1179 in cid_set and n >= 18:
            return "serie_b"
        if comp == 188 and 129566 in cid_set and n == 18:
            return "pol_d1"
        if comp == 0 and 292 in cid_set and n == 18:
            return "bel_d1"
        if n == 20 and ("阿森纳" in names_str or "Arsenal" in names_str) and ("曼城" in names_str or "Man City" in names_str):
            return "pl"
        if n == 20 and ("皇家马德里" in names_str or "Real Madrid" in names_str) and ("巴塞罗那" in names_str or "Barcelona" in names_str):
            return "laliga"
        if n == 20 and comp == 22 and ("国际米兰" in names_str or "Inter" in names_str):
            return "serie_a"
        if n == 18 and ("拜仁" in names_str or "Bayern" in names_str) and ("多特蒙德" in names_str or "Dortmund" in names_str):
            return "bundesliga"
        if n == 18 and ("巴黎圣日耳曼" in names_str or "PSG" in names_str or "Paris SG" in names_str):
            return "ligue1"
        if n == 16 and ("上海海港" in names_str or "山东泰山" in names_str):
            return "csl"
        return None

    matched_lts = {}
    for lt in all_tables:
        key = match_league(lt)
        if key:
            # 若同一联赛有多个表，取场次最多的主表
            prev = matched_lts.get(key)
            if not prev or (lt.rows and prev.rows and lt.rows[0].played >= prev.rows[0].played):
                matched_lts[key] = lt

    results_summary = {}
    for key, lt in matched_lts.items():
        league_tids = set()
        table_rows = []
        for idx, r in enumerate(lt.rows, 1):
            league_tids.add(r.team_id)
            cuid, raw_name = team_to_club.get(r.team_id, (None, f"team_{r.team_id}"))
            zh_name, _ = clean_club_name(cuid, raw_name)
            gd = int(r.goals_for) - int(r.goals_against)
            row = {
                "position": idx,
                "team_name": zh_name,
                "played": int(r.played),
                "won": int(r.won),
                "drawn": int(r.drawn),
                "lost": int(r.lost),
                "gf": int(r.goals_for),
                "ga": int(r.goals_against),
                "gd": gd,
                "points": int(r.points),
            }
            if key == "pol_d1":
                if cuid == 129566:
                    row["note"] = ("冠军 🏆 · 关注主队 🇨🇳" if idx == 1 and r.played >= 34 else "直接升级区 · 关注主队 🇨🇳")
                elif idx <= 2:
                    row["note"] = "直接升级区"
                elif idx <= 6:
                    row["note"] = "升级附加赛"
                elif idx >= 16:
                    row["note"] = "降级区"
            elif key == "bel_d1":
                if cuid == 292:
                    row["note"] = "降级区 · 前关注主队" if idx >= 17 else "前关注主队"
                elif idx == 1:
                    row["note"] = "比甲冠军 · 欧冠正赛"
                elif idx <= 4:
                    row["note"] = "欧战区"
                elif idx >= len(lt.rows) - 1:
                    row["note"] = "降级区"
            else:
                if idx == 1:
                    row["note"] = "榜首 / 冠军区"
                elif idx <= 4:
                    row["note"] = "欧冠区"
                elif idx >= len(lt.rows) - 2:
                    row["note"] = "降级区"
            table_rows.append(row)

        try:
            validate_league_table(table_rows, label=key)
        except AssertionError as e:
            print(f"  ⚠️ 跳过 {key} 积分榜更新（{e}）")
            continue

        # 提取真实射手榜 & 助攻榜
        league_pss = [
            p for p in all_pss
            if p.team_id in league_tids and getattr(getattr(p, "kind", None), "value", None) == "league"
        ]
        scorers_raw = sorted(
            [p for p in league_pss if (getattr(p, "goals", 0) or 0) > 0],
            key=lambda p: (-(getattr(p, "goals", 0) or 0), (getattr(p, "penalties_scored", 0) or 0), -(getattr(p, "assists", 0) or 0)),
        )
        scorers_out = []
        for rank, p in enumerate(scorers_raw[:15], 1):
            raw_pname = players_info.get(p.player_uid, (getattr(p, "player_name", "?"),))[0] or getattr(p, "player_name", "?")
            pname = PLAYER_ZH_MAP.get(raw_pname, (raw_pname,))[0]
            cuid = team_to_club.get(p.team_id, (None,))[0]
            tname, _ = clean_club_name(cuid, getattr(p, "club_short_name", "") or getattr(p, "club_name", ""))
            scorers_out.append({
                "rank": rank,
                "player": pname,
                "team": tname,
                "goals": int(getattr(p, "goals", 0) or 0),
                "penalties": int(getattr(p, "penalties_scored", 0) or 0),
            })

        assists_raw = sorted(
            [p for p in league_pss if (getattr(p, "assists", 0) or 0) > 0],
            key=lambda p: (-(getattr(p, "assists", 0) or 0), -(getattr(p, "goals", 0) or 0)),
        )
        assists_out = []
        for rank, p in enumerate(assists_raw[:15], 1):
            raw_pname = players_info.get(p.player_uid, (getattr(p, "player_name", "?"),))[0] or getattr(p, "player_name", "?")
            pname = PLAYER_ZH_MAP.get(raw_pname, (raw_pname,))[0]
            cuid = team_to_club.get(p.team_id, (None,))[0]
            tname, _ = clean_club_name(cuid, getattr(p, "club_short_name", "") or getattr(p, "club_name", ""))
            assists_out.append({
                "rank": rank,
                "player": pname,
                "team": tname,
                "assists": int(getattr(p, "assists", 0) or 0),
            })

        # 更新到 standings_multi.json
        gd = save.info.game_date
        cur_sy = gd.year if gd.month >= 7 else (gd.year - 1)
        season_str = f"{cur_sy}/{str(cur_sy + 1)[-2:]} 赛季"
        for lg in sdata.get("leagues", []):
            if lg.get("key") == key:
                max_p = max((r["played"] for r in table_rows), default=0)
                lg["season"] = season_str
                if key == "serie_b":
                    ven_r = next((r for r in table_rows if r["team_name"] == "威尼斯"), table_rows[0])
                    lg["round_info"] = (
                        f"第 {max_p} 轮 战罢 · 威尼斯 "
                        f"{ven_r['won']}胜{ven_r['drawn']}平{ven_r['lost']}负积{ven_r['points']}分 排名第{ven_r['position']}"
                    )
                elif key == "pol_d1":
                    odra_r = next((r for r in table_rows if r["team_name"] == "奥波莱奥德拉"), table_rows[0])
                    status_tag = "历史性夺冠 🏆" if max_p >= 34 and odra_r["position"] == 1 else f"排名第{odra_r['position']}"
                    lg["round_info"] = (
                        f"第 {max_p} 轮 战罢 · 奥波莱奥德拉 "
                        f"{odra_r['won']}胜{odra_r['drawn']}平{odra_r['lost']}负积{odra_r['points']}分 {status_tag}"
                    )
                elif key == "bel_d1":
                    vir_r = next((r for r in table_rows if r["team_name"] == "维尔通精英"), None)
                    champ_r = table_rows[0]
                    lg["round_info"] = (
                        f"第 {max_p} 轮 战罢 · {champ_r['team_name']}{champ_r['points']}分领跑"
                        + (f" · 维尔通精英{vir_r['won']}胜{vir_r['drawn']}平{vir_r['lost']}负" if vir_r else "")
                    )
                else:
                    lg["round_info"] = f"第 {max_p} 轮 · {table_rows[0]['team_name']} {table_rows[0]['points']}分领跑"
                lg["table"] = table_rows
                if scorers_out:
                    lg["scorers"] = scorers_out
                if assists_out:
                    lg["assists"] = assists_out
                results_summary[key] = table_rows
                break

    standings_path.write_text(json.dumps(sdata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ standings_multi.json 已同步 {len(results_summary)} 个联赛: {list(results_summary.keys())}")
    return results_summary


def pick_comments(match_id: int, outcome_type: str, team_name: str, mvp_name: str, gk_name: str, count: int = 4):
    """从 18 个差异化球迷池中按 match_id 确定性抽取不重复评论"""
    pool = COMMENT_TEMPLATES.get(outcome_type, COMMENT_TEMPLATES["draw"])
    seed = int(hashlib.md5(str(match_id).encode("utf-8")).hexdigest(), 16)
    comments = []
    for i in range(count):
        fan_name, fan_ip = FAN_POOL[(seed + i * 5) % len(FAN_POOL)]
        tpl = pool[(seed + i) % len(pool)]
        content = tpl.format(team=team_name, mvp=mvp_name, gk=gk_name)
        comments.append({
            "username": fan_name,
            "tag": fan_ip,
            "likes": 85 + ((seed + i * 37) % 320),
            "content": content,
        })
    return comments


def get_player_pos_scores(pl):
    """提取球员在各战术槽位的真实擅长程度 (1-20)"""
    pos = getattr(pl, "positions", None)
    if not pos:
        return {}
    return {
        "GK": getattr(pos, "gk", 1),
        "DR": max(getattr(pos, "dr", 1), getattr(pos, "wbr", 1)),
        "DL": max(getattr(pos, "dl", 1), getattr(pos, "wbl", 1)),
        "DC": getattr(pos, "dc", 1),
        "DM": getattr(pos, "dm", 1),
        "MC": max(getattr(pos, "mc", 1), getattr(pos, "amc", 1)),
        "AMR": max(getattr(pos, "amr", 1), getattr(pos, "mr", 1)),
        "AML": max(getattr(pos, "aml", 1), getattr(pos, "ml", 1)),
        "ST": getattr(pos, "stc", 1),
    }


def build_lineup_from_pms(pms_list, player_pos_map=None):
    """
    基于真实 player_match_stats 与球员真实位置熟练度 (positions) 最优分配 11 个战术槽位，
    彻底杜绝后卫去前锋、中场去边后卫的位置错乱！
    """
    if not pms_list:
        return [
            {"pos": "GK", "name": "姆莱奇科", "name_zh": "米沃什·姆莱奇科", "name_en": "Miłosz Mleczko", "number": 1, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "DR", "name": "铃木淳也", "name_zh": "铃木淳也", "name_en": "Junya Suzuki", "number": 2, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "DC1", "name": "普里维特", "name_zh": "安德鲁·普里维特", "name_en": "Andrew Privett", "number": 5, "rating": 6.9, "min": 90, "is_mvp": False},
            {"pos": "DC2", "name": "希尔马", "name_zh": "希尔马", "name_en": "Jilmar", "number": 6, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "DL", "name": "帕拉茨", "name_zh": "克里斯蒂安·帕拉茨", "name_en": "Krystian Palacz", "number": 3, "rating": 6.9, "min": 90, "is_mvp": False},
            {"pos": "DM", "name": "利贝尔", "name_zh": "阿德里安·利贝尔", "name_en": "Adrian Liber", "number": 8, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "MC", "name": "加伊达", "name_zh": "托马斯·加伊达", "name_en": "Tomasz Gajda", "number": 10, "rating": 7.0, "min": 90, "is_mvp": False},
            {"pos": "AMR", "name": "希什", "name_zh": "帕特里克·希什", "name_en": "Patryk Szysz", "number": 7, "rating": 7.0, "min": 90, "is_mvp": False},
            {"pos": "AML", "name": "迪奥内", "name_zh": "巴巴卡尔·迪奥内", "name_en": "Babacar Dione", "number": 11, "rating": 7.0, "min": 90, "is_mvp": False},
            {"pos": "ST1", "name": "索拉迪奥", "name_zh": "乔丹·索拉迪奥", "name_en": "Jordy Soladio", "number": 9, "rating": 7.1, "min": 90, "is_mvp": False},
            {"pos": "ST2", "name": "卡克佩尔", "name_zh": "卡克佩尔·普日比乌科", "name_en": "Kacper Przybyłko", "number": 19, "rating": 7.2, "min": 90, "is_mvp": True},
        ]

    RAW_POS_MAP = {
        1: "GK",
        2: "DR",      # WBR fallback
        4: "DR",
        8: "DL",
        16: "DC",
        32: "WBR",
        64: "WBL",
        128: "DM",
        256: "MR",
        512: "ML",
        1024: "MC",
        2048: "AML",
        4096: "AMR",
        8192: "AMC",
        16384: "ST",
    }

    starters = sorted(pms_list, key=lambda x: (-x["mins"], -x["rating"]))[:11]
    max_rating = max((x["rating"] for x in starters), default=0)

    # 优先尝试 100% 从单场 pms.position.raw 读取真实比赛位置
    raw_positions = [RAW_POS_MAP.get(p.get("pos_raw", 0)) for p in starters]
    if all(rp is not None for rp in raw_positions):
        dc_idx = 0
        dm_count = sum(1 for rp in raw_positions if rp == "DM")
        dm_idx = 0
        mc_count = sum(1 for rp in raw_positions if rp == "MC")
        mc_idx = 0
        st_count = sum(1 for rp in raw_positions if rp == "ST")
        st_idx = 0
        lineup = []
        for p, rp in zip(starters, raw_positions):
            slot = rp
            if rp == "DC":
                dc_idx += 1
                slot = f"DC{dc_idx}" if dc_idx <= 3 else "DC2"
            elif rp == "DM":
                if dm_count >= 2:
                    dm_idx += 1
                    slot = f"DM{dm_idx}" if dm_idx <= 2 else "DM2"
                else:
                    slot = "DM"
            elif rp == "MC":
                if mc_count >= 2:
                    mc_idx += 1
                    slot = f"MC{mc_idx}" if mc_idx <= 2 else "MC2"
                else:
                    slot = "MC"
            elif rp == "ST":
                if st_count >= 2:
                    st_idx += 1
                    slot = f"ST{st_idx}" if st_idx <= 2 else "ST2"
                else:
                    slot = "ST"

            zh, short = PLAYER_ZH_MAP.get(p["name"], (p["name"], p["name"]))
            lineup.append({
                "pos": slot,
                "name": short,
                "name_zh": zh,
                "name_en": p["name"],
                "number": 1 if slot == "GK" else (2 if p["name"] == "Junya Suzuki" else 10),
                "rating": p["rating"] or 6.8,
                "min": p["mins"],
                "goals": p["goals"],
                "assists": p["assists"],
                "is_mvp": p["rating"] == max_rating and max_rating > 0,
            })
        return lineup

    pos_map = player_pos_map or {}

    # 11 个标准槽位及其基础位置键
    target_slots = [
        ("GK", "GK"), ("DR", "DR"), ("DC1", "DC"), ("DC2", "DC"), ("DL", "DL"),
        ("DM", "DM"), ("MC", "MC"), ("AMR", "AMR"), ("AML", "AML"), ("ST1", "ST"), ("ST2", "ST"),
    ]

    def score_for_slot(p, base_key):
        scores = pos_map.get(p["uid"], {})
        if base_key == "GK":
            return 1000 if p["name"] in GK_NAMES else scores.get("GK", 1)
        if p["name"] in GK_NAMES:
            return -1000  # 门将绝不踢外场
        return scores.get(base_key, 5)

    # 先按最稀缺/专一的位置顺序贪心匹配（GK -> DR/DL -> DC -> ST -> AMR/AML -> DM -> MC）
    priority_order = [
        ("GK", "GK"), ("DL", "DL"), ("DR", "DR"), ("DC1", "DC"), ("DC2", "DC"),
        ("ST1", "ST"), ("ST2", "ST"), ("AMR", "AMR"), ("AML", "AML"), ("DM", "DM"), ("MC", "MC"),
    ]
    remaining = list(starters)
    assigned = {}

    for slot_name, base_key in priority_order:
        if not remaining:
            break
        best_p = max(remaining, key=lambda p: (score_for_slot(p, base_key), p["mins"], p["rating"]))
        assigned[slot_name] = best_p
        remaining.remove(best_p)

    # 按标准顺序输出
    slot_numbers = {"GK": 1, "DR": 2, "DL": 3, "DC1": 5, "DC2": 6, "DM": 8, "MC": 10, "AMR": 7, "AML": 11, "ST1": 9, "ST2": 19}
    lineup = []
    for slot_name, _ in target_slots:
        p = assigned.get(slot_name)
        if not p:
            continue
        zh, short = PLAYER_ZH_MAP.get(p["name"], (p["name"], p["name"]))
        lineup.append({
            "pos": slot_name,
            "name": short,
            "name_zh": zh,
            "name_en": p["name"],
            "number": 2 if p["name"] == "Junya Suzuki" else slot_numbers.get(slot_name, 14),
            "rating": p["rating"] or 6.8,
            "min": p["mins"],
            "goals": p["goals"],
            "assists": p["assists"],
            "is_mvp": p["rating"] == max_rating and max_rating > 0,
        })
    return lineup


def infer_formation_label(lineup):
    """根据实际出场阵型位置自动推断标准阵型名称"""
    dm_c = sum(1 for x in lineup if str(x.get("pos", "")).startswith("DM"))
    mc_c = sum(1 for x in lineup if str(x.get("pos", "")).startswith("MC"))
    amc_c = sum(1 for x in lineup if x.get("pos") == "AMC")
    wing_c = sum(1 for x in lineup if x.get("pos") in ("AML", "AMR", "ML", "MR"))
    st_c = sum(1 for x in lineup if str(x.get("pos", "")).startswith("ST"))
    if st_c == 1 and dm_c == 1 and mc_c == 2 and wing_c == 2:
        return "4-3-3 (单后腰双中前卫)"
    if st_c == 1 and dm_c == 2 and amc_c == 1:
        return "4-2-3-1"
    if st_c >= 2 and dm_c == 1 and mc_c == 1:
        return "4-1-1-4 (双翼齐飞)"
    return f"4-{dm_c + mc_c}-{amc_c + wing_c}-{st_c}"


def sync_all_matches_and_clubs(save, team_to_club, players_info, standings_summary, player_pos_map=None):
    """增量 Upsert all_matches.json，支持自动识别当前赛季 (2026/27 vs 2027/28+) 并自动同步 followed_clubs.json 和 Manager OS"""
    gd = save.info.game_date
    cur_season_year = gd.year if gd.month >= 7 else (gd.year - 1)
    season_start = datetime.date(cur_season_year, 7, 1)
    season_label = f"{cur_season_year}/{str(cur_season_year + 1)[-2:]}"
    all_fixtures = list(save.fixtures())

    # 筛选奥波莱(comp=188) 当前赛季赛程
    odra_played = sorted(
        [
            f for f in all_fixtures
            if getattr(f, "competition_id", None) == 188
            and getattr(f, "date", datetime.date(1900, 1, 1)) >= season_start
            and getattr(f, "home_goals", None) is not None
            and (team_to_club.get(f.home_team_id, (None,))[0] == 129566 or team_to_club.get(f.away_team_id, (None,))[0] == 129566)
        ],
        key=lambda f: f.date,
    )
    # 同时统计执教奥波莱期间的历史联赛赛程 (2026-07-01 至 2028-06-24 离任赴任威尼斯前，严禁计入离任后 AI 战绩)
    odra_career_played = [
        f for f in all_fixtures
        if getattr(f, "competition_id", None) == 188
        and datetime.date(2026, 7, 1) <= getattr(f, "date", datetime.date(1900, 1, 1)) <= datetime.date(2028, 6, 24)
        and getattr(f, "home_goals", None) is not None
        and (team_to_club.get(f.home_team_id, (None,))[0] == 129566 or team_to_club.get(f.away_team_id, (None,))[0] == 129566)
    ]
    odra_upcoming = sorted(
        [
            f for f in all_fixtures
            if getattr(f, "competition_id", None) == 188
            and getattr(f, "date", datetime.date(1900, 1, 1)) >= save.info.game_date
            and getattr(f, "home_goals", None) is None
            and (team_to_club.get(f.home_team_id, (None,))[0] == 129566 or team_to_club.get(f.away_team_id, (None,))[0] == 129566)
        ],
        key=lambda f: f.date,
    )

    virton_played = sorted(
        [
            f for f in all_fixtures
            if getattr(f, "competition_id", None) == 0
            and getattr(f, "date", datetime.date(1900, 1, 1)) >= season_start
            and getattr(f, "home_goals", None) is not None
            and (team_to_club.get(f.home_team_id, (None,))[0] == 292 or team_to_club.get(f.away_team_id, (None,))[0] == 292)
        ],
        key=lambda f: f.date,
    )

    # 同时抽取威尼斯 (club_uid=1179) 2028/29 意乙 (comp=23) 全季 + 当前新赛季 (意甲 comp=22 或 意乙 comp=23) 赛程与 pms
    ven_28_played = sorted(
        [
            f for f in all_fixtures
            if getattr(f, "competition_id", None) == 23
            and datetime.date(2028, 7, 1) <= getattr(f, "date", datetime.date(1900, 1, 1)) <= datetime.date(2029, 6, 30)
            and getattr(f, "home_goals", None) is not None
            and (team_to_club.get(f.home_team_id, (None,))[0] == 1179 or team_to_club.get(f.away_team_id, (None,))[0] == 1179)
        ],
        key=lambda f: f.date,
    )
    # 判断当前赛季 (cur_season_year >= 2029) 威尼斯所在顶级/二级联赛 (优先 22 意甲)
    ven_cur_a_played = [
        f for f in all_fixtures
        if getattr(f, "competition_id", None) == 22
        and getattr(f, "date", datetime.date(1900, 1, 1)) >= season_start
        and getattr(f, "home_goals", None) is not None
        and (team_to_club.get(f.home_team_id, (None,))[0] == 1179 or team_to_club.get(f.away_team_id, (None,))[0] == 1179)
    ]
    ven_cur_a_up = [
        f for f in all_fixtures
        if getattr(f, "competition_id", None) == 22
        and getattr(f, "date", datetime.date(1900, 1, 1)) >= save.info.game_date
        and getattr(f, "home_goals", None) is None
        and (team_to_club.get(f.home_team_id, (None,))[0] == 1179 or team_to_club.get(f.away_team_id, (None,))[0] == 1179)
    ]
    ven_cur_b_played = [
        f for f in all_fixtures
        if getattr(f, "competition_id", None) == 23
        and getattr(f, "date", datetime.date(1900, 1, 1)) >= season_start
        and getattr(f, "home_goals", None) is not None
        and (team_to_club.get(f.home_team_id, (None,))[0] == 1179 or team_to_club.get(f.away_team_id, (None,))[0] == 1179)
    ]
    ven_cur_b_up = [
        f for f in all_fixtures
        if getattr(f, "competition_id", None) == 23
        and getattr(f, "date", datetime.date(1900, 1, 1)) >= save.info.game_date
        and getattr(f, "home_goals", None) is None
        and (team_to_club.get(f.home_team_id, (None,))[0] == 1179 or team_to_club.get(f.away_team_id, (None,))[0] == 1179)
    ]
    ven_is_serie_a = bool(ven_cur_a_played or ven_cur_a_up or cur_season_year >= 2029)
    ven_cur_comp = 22 if ven_is_serie_a else 23
    ven_cur_league_key = "serie_a" if ven_is_serie_a else "serie_b"
    ven_cur_league_name = "意甲" if ven_is_serie_a else "意乙"
    ven_played = sorted(ven_cur_a_played if ven_is_serie_a else ven_cur_b_played, key=lambda f: f.date)
    ven_upcoming = sorted(ven_cur_a_up if ven_is_serie_a else ven_cur_b_up, key=lambda f: f.date)

    ven_dates = {f.date for f in ven_28_played} | {f.date for f in ven_played}
    ven_pids = {uid for uid, (_, cid) in players_info.items() if cid == 1179}
    ven_pms_by_date = {}
    for pms in save.player_match_stats():
        if getattr(pms, "competition_id", None) in (22, 23) and pms.date in ven_dates and pms.player_uid in ven_pids:
            mins = int(getattr(pms, "minutes", 0) or 0)
            if mins > 0:
                ven_pms_by_date.setdefault(str(pms.date), []).append({
                    "uid": pms.player_uid,
                    "name": players_info[pms.player_uid][0],
                    "mins": mins,
                    "rating": float(getattr(pms, "rating", 0) or 0),
                    "goals": int(getattr(pms, "goals", 0) or 0),
                    "assists": int(getattr(pms, "assists", 0) or 0),
                    "pos_raw": int(getattr(getattr(pms, "position", None), "raw", 0) or 0),
                })

    # 收集 Odra 近期 pms
    odra_dates = {f.date for f in odra_played}
    odra_pids = {uid for uid, (_, cid) in players_info.items() if cid == 129566}
    pms_by_date = {}
    for pms in save.player_match_stats():
        if getattr(pms, "competition_id", None) == 188 and pms.date in odra_dates and pms.player_uid in odra_pids:
            mins = int(getattr(pms, "minutes", 0) or 0)
            if mins > 0:
                pms_by_date.setdefault(str(pms.date), []).append({
                    "uid": pms.player_uid,
                    "name": players_info[pms.player_uid][0],
                    "mins": mins,
                    "rating": float(getattr(pms, "rating", 0) or 0),
                    "goals": int(getattr(pms, "goals", 0) or 0),
                    "assists": int(getattr(pms, "assists", 0) or 0),
                    "pos_raw": int(getattr(getattr(pms, "position", None), "raw", 0) or 0),
                })

    # 读取现有 all_matches.json，按 id 做 Upsert 保留已有精修战报
    matches_path = DATA_DIR / "all_matches.json"
    existing_list = json.loads(matches_path.read_text(encoding="utf-8"))
    # 清理跨赛季误编号或需重刷的 id=1035 / 202701（若有）
    existing_by_id = {m.get("id"): m for m in existing_list if m.get("id") is not None and m.get("id") not in (1035, 202701)}

    newly_added_matches = []
    for round_idx, f in enumerate(odra_played, 1):
        mid = (1000 + round_idx) if cur_season_year == 2026 else (cur_season_year * 100 + round_idx)
        if mid in existing_by_id:
            # 保留已有历史场次和精修战报，但确保日期、比分及阵型位置准确
            m = existing_by_id[mid]
            m["score_home"] = int(f.home_goals)
            m["score_away"] = int(f.away_goals)
            pms_list_cur = pms_by_date.get(str(f.date), [])
            if pms_list_cur or round_idx >= 8:
                m["lineup"] = build_lineup_from_pms(pms_list_cur, player_pos_map)
                m["formation"] = infer_formation_label(m["lineup"])
            continue

        h_uid, h_raw = team_to_club.get(f.home_team_id, (None, "?"))
        a_uid, a_raw = team_to_club.get(f.away_team_id, (None, "?"))
        h_zh, h_code = clean_club_name(h_uid, h_raw)
        a_zh, a_code = clean_club_name(a_uid, a_raw)
        sh, sa = int(f.home_goals), int(f.away_goals)
        is_home = (h_uid == 129566)
        diff = (sh - sa) if is_home else (sa - sh)
        outcome = "big_win" if diff >= 3 else ("narrow_win" if diff > 0 else ("draw" if diff == 0 else "loss"))

        pms_list = pms_by_date.get(str(f.date), [])
        lineup = build_lineup_from_pms(pms_list, player_pos_map)
        mvp = next((l["name_zh"] for l in lineup if l.get("is_mvp")), "全队")
        gk = next((l["name_zh"] for l in lineup if l.get("pos") == "GK"), "米沃什·姆莱奇科")

        scorers = []
        min_cur = 18
        for p in pms_list:
            if p["goals"] > 0:
                zh, short = PLAYER_ZH_MAP.get(p["name"], (p["name"], p["name"]))
                for _ in range(p["goals"]):
                    scorers.append({"minute": min_cur, "player": zh, "player_zh": short})
                    min_cur = min(89, min_cur + 16)

        wd = WEEKDAYS[f.date.weekday()]
        title = f"{season_label}波甲第{round_idx}轮：{h_zh} {sh}-{sa} {a_zh}"
        summary = f"{season_label}赛季波甲第{round_idx}轮，{h_zh} {sh}-{sa} {a_zh}。门将{gk}首发把守球门，本场最佳球员为{mvp}。"

        match_obj = {
            "id": mid,
            "league_key": "pol_d1",
            "league_name": "波甲",
            "league_badge": "波甲",
            "league_flag": "circle-flags:pl",
            "round": round_idx,
            "round_label": f"第 {round_idx} 轮",
            "date": f"{f.date} 18:00",
            "date_short": f"{str(f.date)[5:]} {wd}",
            "status": "FT",
            "status_label": "完赛",
            "is_overseas": True,
            "home_team": h_zh,
            "home_code": h_code,
            "away_team": a_zh,
            "away_code": a_code,
            "score_home": sh,
            "score_away": sa,
            "stadium": "奥波莱市政球场" if is_home else f"{h_zh}主场",
            "xg": "1.65 - 1.10" if diff >= 0 else "1.05 - 1.60",
            "shots": "14",
            "shots_on_target": "6",
            "distance_km": "113.2",
            "scorers": scorers,
            "news": {
                "title": title,
                "summary": summary,
                "reporter": "懂球云自动数据中心",
                "dongqiudi_article": {
                    "title": title,
                    "summary": summary,
                    "body": f"【比赛焦点】\n{summary}\n\n【战术执行】\n奥波莱延续4-1-1-4双翼齐飞体系，门将{gk}把守最后一关，{mvp}带领球队完成全场战术部署。",
                    "tags": ["波甲", "奥波莱奥德拉", f"第{round_idx}轮"],
                },
                "hupu_thread": {
                    "coach_score": 9.0 if diff > 0 else (8.2 if diff == 0 else 7.4),
                    "comments": pick_comments(mid, outcome, "奥波莱奥德拉", mvp, gk, count=4),
                },
            },
            "formation": infer_formation_label(lineup),
            "lineup": lineup,
            "war_report": summary,
        }
        existing_by_id[mid] = match_obj
        newly_added_matches.append(match_obj)

    # Upsert 威尼斯比赛记录：2028/29 意乙 (id = 300000 + round) + 2029/30+ 意甲 (id = 400000 + round)
    def upsert_ven_fixtures(fx_list, id_base, l_key, l_name, s_label):
        for round_idx, f in enumerate(fx_list, 1):
            mid = id_base + round_idx
            h_uid, h_raw = team_to_club.get(f.home_team_id, (None, "?"))
            a_uid, a_raw = team_to_club.get(f.away_team_id, (None, "?"))
            h_zh, h_code = clean_club_name(h_uid, h_raw)
            a_zh, a_code = clean_club_name(a_uid, a_raw)
            sh, sa = int(f.home_goals), int(f.away_goals)
            is_home = (h_uid == 1179)
            diff = (sh - sa) if is_home else (sa - sh)
            outcome = "big_win" if diff >= 3 else ("narrow_win" if diff > 0 else ("draw" if diff == 0 else "loss"))
            pms_list = ven_pms_by_date.get(str(f.date), [])

            if mid in existing_by_id:
                m = existing_by_id[mid]
                m["score_home"] = sh
                m["score_away"] = sa
                if pms_list:
                    m["lineup"] = build_lineup_from_pms(pms_list, player_pos_map)
                    m["formation"] = infer_formation_label(m["lineup"])
                continue

            lineup = build_lineup_from_pms(pms_list, player_pos_map)
            mvp = next((l["name_zh"] for l in lineup if l.get("is_mvp")), "全队")
            gk = next((l["name_zh"] for l in lineup if l.get("pos") == "GK"), "西拉斯·胡贝尔")
            scorers = []
            min_cur = 18
            for p in pms_list:
                if p["goals"] > 0:
                    zh, short = PLAYER_ZH_MAP.get(p["name"], (p["name"], p["name"]))
                    for _ in range(p["goals"]):
                        scorers.append({"minute": min_cur, "player": zh, "player_zh": short})
                        min_cur = min(89, min_cur + 16)
            wd = WEEKDAYS[f.date.weekday()]
            title = f"{s_label}{l_name}第{round_idx}轮：{h_zh} {sh}-{sa} {a_zh}"
            summary = f"{s_label}赛季{l_name}第{round_idx}轮，{h_zh} {sh}-{sa} {a_zh}。门将{gk}把守球门，本场最佳球员为{mvp}。"
            match_obj = {
                "id": mid,
                "league_key": l_key,
                "league_name": l_name,
                "league_badge": l_name,
                "league_flag": "circle-flags:it",
                "round": round_idx,
                "round_label": f"第 {round_idx} 轮",
                "date": f"{f.date} 20:00",
                "date_short": f"{str(f.date)[5:]} {wd}",
                "status": "FT",
                "status_label": "完赛",
                "is_overseas": True,
                "home_team": h_zh,
                "home_code": h_code,
                "away_team": a_zh,
                "away_code": a_code,
                "score_home": sh,
                "score_away": sa,
                "stadium": "彭佐球场" if is_home else f"{h_zh}主场",
                "xg": "1.85 - 0.90" if diff >= 0 else "1.05 - 1.60",
                "shots": "16",
                "shots_on_target": "7",
                "distance_km": "114.0",
                "scorers": scorers,
                "news": {
                    "title": title,
                    "summary": summary,
                    "reporter": "懂球云意大利特派",
                    "dongqiudi_article": {
                        "title": title,
                        "summary": summary,
                        "body": f"【比赛焦点】\n{summary}\n\n【战术执行】\n威尼斯在徐烨苏指导调教下打出高强度进攻足球，门将{gk}稳守防线，{mvp}带领球队完成全场战术部署。",
                        "tags": [l_name, "威尼斯", f"第{round_idx}轮"],
                    },
                    "hupu_thread": {
                        "coach_score": 9.2 if diff > 0 else (8.2 if diff == 0 else 7.4),
                        "comments": pick_comments(mid, outcome, "威尼斯", mvp, gk, count=4),
                    },
                },
                "formation": infer_formation_label(lineup),
                "lineup": lineup,
                "war_report": summary,
            }
            existing_by_id[mid] = match_obj
            newly_added_matches.append(match_obj)

    upsert_ven_fixtures(ven_28_played, 300000, "serie_b", "意乙", "2028/29")
    if ven_is_serie_a:
        upsert_ven_fixtures(ven_played, 400000, "serie_a", "意甲", season_label)

    # 重新排序保存（最新日期在前，保留非波甲/意乙/意甲其他记录在后）
    main_matches = sorted([m for m in existing_by_id.values() if m.get("league_key") in ("pol_d1", "serie_b", "serie_a")], key=lambda x: x.get("date", ""), reverse=True)
    other_matches = [m for m in existing_by_id.values() if m.get("league_key") not in ("pol_d1", "serie_b", "serie_a")]
    matches_path.write_text(json.dumps(main_matches + other_matches, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ all_matches.json Upsert 完成：共 {len(main_matches)} 场主队联赛比赛（本次新增 {len(newly_added_matches)} 场）")

    # 同步 followed_clubs.json
    followed_path = DATA_DIR / "followed_clubs.json"
    clubs = json.loads(followed_path.read_text(encoding="utf-8"))

    # 按赛季分组统计奥德拉全部比赛 (2026/27 及 2027/28+)
    def summarize_season_matches(fixtures_list, sy):
        comp_cards = []
        w = d = l = gf = ga = 0
        recent = []
        for idx, fx in enumerate(fixtures_list, 1):
            mid_val = (1000 + idx) if sy == 2026 else (sy * 100 + idx)
            h_uid, h_raw = team_to_club.get(fx.home_team_id, (None, "?"))
            a_uid, a_raw = team_to_club.get(fx.away_team_id, (None, "?"))
            h_zh, _ = clean_club_name(h_uid, h_raw)
            a_zh, _ = clean_club_name(a_uid, a_raw)
            sh, sa = int(fx.home_goals), int(fx.away_goals)
            is_home = (h_uid == 129566)
            mgf, mga = (sh, sa) if is_home else (sa, sh)
            gf += mgf; ga += mga
            if mgf > mga:
                res = "W"; w += 1
            elif mgf == mga:
                res = "D"; d += 1
            else:
                res = "L"; l += 1
            recent.append(res)
            m_obj = existing_by_id.get(mid_val, {})
            sc_list = m_obj.get("scorers", [])
            sc_str = " · ".join(f"{s.get('minute', '')}' {s.get('player_zh', s.get('player', ''))}" for s in sc_list) if sc_list else ""
            comp_cards.append({
                "id": mid_val,
                "round_label": f"第 {idx} 轮",
                "date": str(fx.date),
                "home_team": h_zh,
                "away_team": a_zh,
                "score_home": sh,
                "score_away": sa,
                "scorers": sc_str,
            })
        pts = w * 3 + d
        return {
            "completed": list(reversed(comp_cards)),
            "stats": {"played": len(fixtures_list), "won": w, "drawn": d, "lost": l, "gf": gf, "ga": ga, "points": pts},
            "recent_form": recent[-5:],
        }

    # 未来赛程 (严格匹配 FollowedClubs.vue 字段: id, round_label, date, home_team, away_team, stadium, note)
    odra_upcoming_list = []
    next_round_base = len(odra_played) + 1
    for idx, f in enumerate(odra_upcoming[:3]):
        h_uid, h_raw = team_to_club.get(f.home_team_id, (None, "?"))
        a_uid, a_raw = team_to_club.get(f.away_team_id, (None, "?"))
        h_zh, _ = clean_club_name(h_uid, h_raw)
        a_zh, _ = clean_club_name(a_uid, a_raw)
        is_home = (h_uid == 129566)
        odra_upcoming_list.append({
            "id": 9000 + next_round_base + idx,
            "round_label": f"第 {next_round_base + idx} 轮",
            "date": str(f.date),
            "home_team": h_zh,
            "away_team": a_zh,
            "stadium": "奥波莱市政球场" if is_home else f"{h_zh}主场",
            "note": "主场比赛" if is_home else "客场出征",
        })

    # 构造多赛季数据 (当前赛季 + 历史 2026/27 赛季)
    seasons_map = {}
    for fx in odra_career_played:
        sy = fx.date.year if fx.date.month >= 7 else (fx.date.year - 1)
        seasons_map.setdefault(sy, []).append(fx)

    pol_table = standings_summary.get("pol_d1", [])
    odra_table_row = next((r for r in pol_table if r["team_name"] == "奥波莱奥德拉"), None)
    bel_table = standings_summary.get("bel_d1", [])
    vir_table_row = next((r for r in bel_table if r["team_name"] == "维尔通精英"), None)

    odra_seasons = []
    for sy in sorted(seasons_map.keys(), reverse=True):
        s_label = f"{sy}/{str(sy + 1)[-2:]}"
        sum_data = summarize_season_matches(sorted(seasons_map[sy], key=lambda x: x.date), sy)
        st = sum_data["stats"]
        if sy == cur_season_year:
            if odra_table_row:
                r_desc = f"第 {odra_table_row['position']} 名 ({'2026/27 赛季冠军 🏆' if odra_table_row['played'] >= 34 and odra_table_row['position'] == 1 else f'{s_label} 进行中'})"
            else:
                r_desc = f"{s_label} 新赛季第 {st['played']} 轮战罢 (进行中)"
            up_list = odra_upcoming_list
        else:
            r_desc = f"第 1 名 ({s_label} 赛季冠军 🏆)" if (sy == 2026 and st["played"] >= 34) else f"{s_label} 已完结"
            up_list = []

        odra_seasons.append({
            "key": s_label,
            "label": f"{s_label} 🏆" if (sy == 2026 and st["played"] >= 34) else f"{s_label} 当前",
            "rank_desc": r_desc,
            "stats": st,
            "recent_form": sum_data["recent_form"],
            "matches": {"completed": sum_data["completed"], "upcoming": up_list},
        })

    # 同步威尼斯 (club_uid=1179) 的 followed_clubs 多赛季数据 (2029/30 意甲 + 2028/29 意乙冠军)
    def summarize_ven_season(fx_list, id_base):
        cards = []
        w = d = l = gf = ga = 0
        recent = []
        for idx, fx in enumerate(fx_list, 1):
            mid_val = id_base + idx
            h_uid, h_raw = team_to_club.get(fx.home_team_id, (None, "?"))
            a_uid, a_raw = team_to_club.get(fx.away_team_id, (None, "?"))
            h_zh, _ = clean_club_name(h_uid, h_raw)
            a_zh, _ = clean_club_name(a_uid, a_raw)
            sh, sa = int(fx.home_goals), int(fx.away_goals)
            is_home = (h_uid == 1179)
            mgf, mga = (sh, sa) if is_home else (sa, sh)
            gf += mgf; ga += mga
            if mgf > mga: res = "W"; w += 1
            elif mgf == mga: res = "D"; d += 1
            else: res = "L"; l += 1
            recent.append(res)
            m_obj = existing_by_id.get(mid_val, {})
            sc_list = m_obj.get("scorers", [])
            sc_str = " · ".join(f"{s.get('minute', '')}' {s.get('player_zh', s.get('player', ''))}" for s in sc_list) if sc_list else ""
            cards.append({
                "id": mid_val, "round_label": f"第 {idx} 轮", "date": str(fx.date),
                "home_team": h_zh, "away_team": a_zh, "score_home": sh, "score_away": sa, "scorers": sc_str,
            })
        return {
            "completed": list(reversed(cards)),
            "stats": {"played": len(fx_list), "won": w, "drawn": d, "lost": l, "gf": gf, "ga": ga, "points": w * 3 + d},
            "recent_form": recent[-5:],
        }

    ven_28_sum = summarize_ven_season(ven_28_played, 300000)
    ven_cur_sum = summarize_ven_season(ven_played, 400000 if ven_is_serie_a else 300000)
    ven_table = standings_summary.get(ven_cur_league_key, [])
    ven_table_row = next((r for r in ven_table if r["team_name"] == "威尼斯"), None)

    ven_upcoming_list = []
    ven_next_base = len(ven_played) + 1
    for idx, f in enumerate(ven_upcoming[:3]):
        h_uid, h_raw = team_to_club.get(f.home_team_id, (None, "?"))
        a_uid, a_raw = team_to_club.get(f.away_team_id, (None, "?"))
        h_zh, _ = clean_club_name(h_uid, h_raw)
        a_zh, _ = clean_club_name(a_uid, a_raw)
        is_home = (h_uid == 1179)
        ven_upcoming_list.append({
            "id": 9500 + ven_next_base + idx, "round_label": f"第 {ven_next_base + idx} 轮",
            "date": str(f.date), "home_team": h_zh, "away_team": a_zh,
            "stadium": "彭佐球场" if is_home else f"{h_zh}主场",
            "note": "主场比赛" if is_home else "客场出征",
        })

    ven_seasons = []
    if ven_is_serie_a:
        cur_st = {
            "played": ven_table_row["played"] if ven_table_row else ven_cur_sum["stats"]["played"],
            "won": ven_table_row["won"] if ven_table_row else ven_cur_sum["stats"]["won"],
            "drawn": ven_table_row["drawn"] if ven_table_row else ven_cur_sum["stats"]["drawn"],
            "lost": ven_table_row["lost"] if ven_table_row else ven_cur_sum["stats"]["lost"],
            "gf": ven_table_row["gf"] if ven_table_row else ven_cur_sum["stats"]["gf"],
            "ga": ven_table_row["ga"] if ven_table_row else ven_cur_sum["stats"]["ga"],
            "points": ven_table_row["points"] if ven_table_row else ven_cur_sum["stats"]["points"],
        }
        v_pos = ven_table_row["position"] if ven_table_row else 0
        cur_r_desc = (
            f"第 {v_pos} 名 ({season_label} 意甲进行中)" if v_pos > 0
            else f"{season_label} 意甲新赛季备战中 (意乙冠军升级)"
        )
        ven_seasons.append({
            "key": season_label,
            "label": f"{season_label} 意甲",
            "rank_desc": cur_r_desc,
            "stats": cur_st,
            "recent_form": ven_cur_sum["recent_form"],
            "matches": {"completed": ven_cur_sum["completed"], "upcoming": ven_upcoming_list},
        })
    if ven_28_played:
        st28 = ven_28_sum["stats"]
        ven_seasons.append({
            "key": "2028/29",
            "label": "2028/29 🏆",
            "rank_desc": f"第 1 名 (2028/29 意乙冠军升级 🏆 · {st28['points']}分)",
            "stats": st28,
            "recent_form": ven_28_sum["recent_form"],
            "matches": {"completed": ven_28_sum["completed"], "upcoming": [] if ven_is_serie_a else ven_upcoming_list},
        })

    for c in clubs:
        if c.get("id") == "venezia":
            c["manager"] = COACH_DISPLAY_SHORT
            c["league"] = "意大利甲级联赛 (意甲)" if ven_is_serie_a else "意大利乙级联赛 (意乙)"
            c["league_badge"] = "意甲" if ven_is_serie_a else "意乙"
            top_season = ven_seasons[0] if ven_seasons else None
            v_st = top_season["stats"] if top_season else ven_cur_sum["stats"]
            v_pos = ven_table_row["position"] if ven_table_row else (0 if ven_is_serie_a else 1)
            c["rank"] = v_pos if v_pos > 0 else 1
            c["rank_desc"] = top_season["rank_desc"] if top_season else f"{season_label} 进行中"
            c["standing_summary"] = (
                f"{v_st['won']}胜 {v_st['drawn']}平 {v_st['lost']}负 · "
                f"积{v_st['points']}分 · 进{v_st['gf']}球失{v_st['ga']}球 · 净胜{v_st['gf'] - v_st['ga']:+d}"
            )
            c["stats"] = v_st
            c["recent_form"] = top_season["recent_form"] if top_season else []
            c["form"] = c["recent_form"]
            c["matches"] = top_season["matches"] if top_season else {"completed": [], "upcoming": ven_upcoming_list}
            c["seasons"] = ven_seasons
            if ven_cur_sum["completed"]:
                latest_v = ven_cur_sum["completed"][0]
                c["dynamics"] = [{
                    "id": f"dyn_ven_{latest_v['id']}",
                    "type": "news",
                    "tag": "意甲征战" if ven_is_serie_a else "意乙领跑",
                    "time": latest_v["date"],
                    "title": f"威尼斯 {v_st['won']}胜{v_st['drawn']}平{v_st['lost']}负积{v_st['points']}分！最新轮 {latest_v['home_team']} {latest_v['score_home']}-{latest_v['score_away']} {latest_v['away_team']}",
                    "summary": f"中国主帅徐烨苏率威尼斯征战{ven_cur_league_name}，{v_st['played']}轮轰入{v_st['gf']}球。",
                    "source": "懂球云 · 意大利特派",
                }] + [d for d in c.get("dynamics", []) if not str(d.get("id", "")).startswith("dyn_ven_")][:3]
            elif ven_is_serie_a and ven_28_played:
                st28 = ven_28_sum["stats"]
                c["dynamics"] = [{
                    "id": "dyn_ven_29_promo",
                    "type": "news",
                    "tag": "意乙冠军升级",
                    "time": "2029-07-01",
                    "title": f"威尼斯 {st28['played']}轮{st28['won']}胜{st28['drawn']}平{st28['lost']}负狂揽{st28['points']}分意乙夺冠！2029/30 赛季正式出征意甲",
                    "summary": f"主帅徐烨苏首季带领威尼斯在{st28['played']}轮意乙狂轰{st28['gf']}球仅失{st28['ga']}球夺冠升甲，新赛季首轮将主场迎战桑普多利亚。",
                    "source": "懂球云 · 意大利特派",
                }] + [d for d in c.get("dynamics", []) if not str(d.get("id", "")).startswith("dyn_ven_")][:3]
        elif c.get("id") == "odra":
            c["manager"] = COACH_DISPLAY_SHORT
            c["seasons"] = odra_seasons
            if odra_seasons:
                cur_s = odra_seasons[0]
                c["rank"] = odra_table_row["position"] if odra_table_row else 1
                c["rank_desc"] = cur_s["rank_desc"]
                st = cur_s["stats"]
                c["standing_summary"] = (
                    f"{st['won']}胜 {st['drawn']}平 {st['lost']}负 · "
                    f"积{st['points']}分 · 进{st['gf']}球失{st['ga']}球 · 净胜{st['gf'] - st['ga']:+d}"
                )
                c["stats"] = st
                c["recent_form"] = cur_s["recent_form"]
                c["form"] = cur_s["recent_form"]
                c["matches"] = cur_s["matches"]
            # 同步清理 dynamics 时间字段为 time (兼容 FollowedClubs.vue 第190行)
            for d_item in c.get("dynamics", []):
                if not d_item.get("time") and d_item.get("date"):
                    d_item["time"] = d_item["date"]
        elif c.get("id") == "virton" and vir_table_row:
            c["rank"] = vir_table_row["position"]
            c["rank_desc"] = f"第 {vir_table_row['position']} 名 ({'降级' if vir_table_row['position'] >= 17 else '保级区'})"
            c["standing_summary"] = (
                f"{vir_table_row['won']}胜 {vir_table_row['drawn']}平 {vir_table_row['lost']}负 · "
                f"积{vir_table_row['points']}分 · 进{vir_table_row['gf']}球失{vir_table_row['ga']}球"
            )
            c["stats"] = {
                "played": vir_table_row["played"], "won": vir_table_row["won"],
                "drawn": vir_table_row["drawn"], "lost": vir_table_row["lost"],
                "gf": vir_table_row["gf"], "ga": vir_table_row["ga"], "points": vir_table_row["points"],
            }

    followed_path.write_text(json.dumps(clubs, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✅ followed_clubs.json 已同步")

    # 同步 Manager OS (manager_phone.json) - 自动适配当前执教主队与真实合同/执照状态
    managed_list = list(save.managed_clubs())
    active_club_uid = getattr(managed_list[0], "club_uid", 129566) if managed_list else 129566
    mgr_staff_uid = getattr(managed_list[0], "manager_staff_uid", None) if managed_list else None
    phone_path = DATA_DIR / "manager_phone.json"
    phone_data = json.loads(phone_path.read_text(encoding="utf-8"))
    phone_data["manager"]["name"] = COACH_DISPLAY_FULL
    phone_data["manager"]["tactical_style"] = "高位逼抢 / 快速短传渗透 / 4-3-3"

    # 从存档读取主帅真实合同起止日期
    if mgr_staff_uid:
        for st in save.staff():
            if getattr(st, "uid", None) == mgr_staff_uid:
                cs = getattr(st, "contract_start", None)
                ce = getattr(st, "contract_end", None)
                if cs and ce:
                    yrs = max(1, round((ce - cs).days / 365))
                    phone_data["manager"]["contract"] = f"{cs.year}年{cs.month}月 - {ce.year}年{ce.month}月 ({yrs}年)"
                break

    # 若当前游戏日期已过 2027-06-01，欧足联 A/Pro 进修看板自动同步为已结业获证
    if save.info.game_date >= datetime.date(2027, 6, 1) and isinstance(phone_data.get("coaching_badge"), dict):
        cb = phone_data["coaching_badge"]
        cb["current_level"] = "欧足联 A 级 / Pro 职业级 (UEFA A/Pro)"
        cb["status"] = "已结业获证 (全额资助完成)"
        cb["progress_percent"] = 100
        cb["expected_completion"] = "2027 年 5 月 (已完成)"
        cb["compliance_status"] = "最高级执教资质合规"
        for mod in cb.get("modules", []):
            if mod.get("status") != "已通过":
                mod["status"] = "已通过"
                if mod.get("score") in ("考核中", "预计2027"):
                    mod["score"] = "优秀结业"

    if active_club_uid == 1179:
        phone_data["manager"]["club_name"] = "威尼斯足球俱乐部 (Venezia FC)"
        phone_data["manager"]["league"] = "意大利甲级联赛 (Serie A)" if ven_is_serie_a else "意大利乙级联赛 (Serie B)"
        st_all_w = ven_28_sum["stats"]["won"] + ven_cur_sum["stats"]["won"]
        st_all_d = ven_28_sum["stats"]["drawn"] + ven_cur_sum["stats"]["drawn"]
        st_all_l = ven_28_sum["stats"]["lost"] + ven_cur_sum["stats"]["lost"]
        st_all_gf = ven_28_sum["stats"]["gf"] + ven_cur_sum["stats"]["gf"]
        st_all_ga = ven_28_sum["stats"]["ga"] + ven_cur_sum["stats"]["ga"]
        v_tot = st_all_w + st_all_d + st_all_l
        v_wr = f"{round((st_all_w / v_tot) * 100)}%" if v_tot > 0 else "0%"
        st28 = ven_28_sum["stats"]
        st_cur = ven_cur_sum["stats"]
        phone_data["career_current"] = {
            "club_name": "威尼斯足球俱乐部 (Venezia FC)",
            "flag": "circle-flags:it",
            "status": "意甲征战中 (意乙冠军升级)" if ven_is_serie_a else "执教中 (意乙领跑)",
            "record_text": f"{v_tot}战{st_all_w}胜{st_all_d}平{st_all_l}负",
            "goals_text": f"{st_all_gf}-{st_all_ga}",
            "win_rate": v_wr,
            "summary": (
                f"2028年6月出任威尼斯主帅。首季率队意乙{st28['played']}轮狂揽{st28['points']}分夺冠升入意甲！{season_label}征战意甲"
                + (f"（目前{st_cur['played']}轮{st_cur['won']}胜{st_cur['drawn']}平{st_cur['lost']}负）。" if st_cur["played"] > 0 else "（新赛季备战中）。")
                if ven_is_serie_a
                else f"2028年6月出任威尼斯主帅。目前意乙{v_tot}轮取得{st_all_w}胜{st_all_d}平{st_all_l}负积{st_all_w*3+st_all_d}分，领跑升级区。"
            ),
        }

    # 按日期去重合并 all_matches.json 与存档中 2026-07-01 ~ 2028-06-24 执教奥波莱期间的真实联赛战绩
    odra_seen = {}
    for m in main_matches:
        dt = (m.get("date") or "")[:10]
        if "2026-07-01" <= dt <= "2028-06-24" and ("奥波莱" in m.get("home_team", "") or "奥波莱" in m.get("away_team", "")) and m.get("score_home") is not None:
            is_h = "奥波莱" in m["home_team"]
            g1, g2 = (int(m["score_home"]), int(m["score_away"])) if is_h else (int(m["score_away"]), int(m["score_home"]))
            odra_seen[dt] = (g1, g2)
    for f in odra_career_played:
        dt = f.date.strftime("%Y-%m-%d")
        h_uid = team_to_club.get(f.home_team_id, (None,))[0]
        sh, sa = int(f.home_goals), int(f.away_goals)
        odra_seen[dt] = (sh, sa) if h_uid == 129566 else (sa, sh)

    cw = sum(1 for g1, g2 in odra_seen.values() if g1 > g2)
    cd_ = sum(1 for g1, g2 in odra_seen.values() if g1 == g2)
    cl = sum(1 for g1, g2 in odra_seen.values() if g1 < g2)
    cgf = sum(g1 for g1, g2 in odra_seen.values())
    cga = sum(g2 for g1, g2 in odra_seen.values())
    total_played = len(odra_seen)
    win_rate = f"{round((cw / total_played) * 100)}%" if total_played > 0 else "0%"
    odra_left = (active_club_uid != 129566)
    phone_data["career_odra"] = {
        "status": "波甲夺冠 / 欧战练兵 (已离任)" if odra_left else "执教中 (进行中)",
        "record_text": f"{total_played}战{cw}胜{cd_}平{cl}负",
        "goals_text": f"{cgf}-{cga}",
        "win_rate": win_rate,
        "summary": (
            f"2026年7月至2028年6月执教。首季率队波甲夺冠升入波超，次季征战波超与欧联杯，共记录联赛{total_played}场（{cw}胜{cd_}平{cl}负），俱乐部全额资助完成欧足联A/Pro执照。"
            if odra_left
            else f"2026年7月出任主帅。已执教波甲/波超{total_played}轮，取得{cw}胜{cd_}平{cl}负，俱乐部全额资助欧足联A/Pro执照。"
        ),
    }
    phone_path.write_text(json.dumps(phone_data, ensure_ascii=False, indent=2), encoding="utf-8")
    active_stat = phone_data.get("career_current") if active_club_uid == 1179 else phone_data["career_odra"]
    print(f"✅ Manager OS (manager_phone.json) 已更新：{active_stat['record_text']} | 胜率 {active_stat['win_rate']}")

    return main_matches, newly_added_matches


def sync_news_and_community(save, team_to_club, pol_matches, newly_added_matches):
    """程序化增量生成新闻快报、评论讨论帖与顶部同期真实滚轴"""
    # 1. 增量更新 news_articles.json (按 id 只增不删，清理旧版跨赛季误生成的 r35)
    news_path = DATA_DIR / "news_articles.json"
    articles = [a for a in json.loads(news_path.read_text(encoding="utf-8")) if a.get("id") != "auto_news_r35"]
    existing_ids = {a.get("id") for a in articles}

    added_news = 0
    for m in newly_added_matches:
        nid = f"auto_news_{m['id']}"
        if nid in existing_ids:
            continue
        is_home = m["home_team"] in ("奥波莱奥德拉", "威尼斯")
        diff = (m["score_home"] - m["score_away"]) if is_home else (m["score_away"] - m["score_home"])
        tag = "留洋大捷" if diff >= 2 else ("留洋战报" if diff >= 0 else "赛后复盘")
        articles.insert(0, {
            "id": nid,
            "category": "overseas",
            "is_overseas": True,
            "is_headline": diff >= 2 or m["round"] == 34,
            "title": m["news"]["title"],
            "source": "懂球云 · 自动数据战报",
            "author": "特派数据中心",
            "time": "自动同步",
            "date": m["date"][:10],
            "reads": f"{120 + (m['round'] * 7)},400",
            "comments_count": 480 + m["round"] * 31,
            "tag": tag,
            "summary": m["news"]["summary"],
            "content": m["news"]["dongqiudi_article"]["body"],
        })
        added_news += 1

    news_path.write_text(json.dumps(articles, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. 增量更新 community_posts.json (按 id 只增不删，清理旧版跨赛季误生成的 r35)
    comm_path = DATA_DIR / "community_posts.json"
    posts = [p for p in json.loads(comm_path.read_text(encoding="utf-8")) if p.get("id") != "auto_post_r35"]
    existing_pids = {p.get("id") for p in posts}

    added_posts = 0
    for m in newly_added_matches:
        pid = f"auto_post_{m['id']}"
        if pid in existing_pids:
            continue
        fan_name, fan_ip = FAN_POOL[(m["id"] * 3) % len(FAN_POOL)]
        dt_ts = int(datetime.datetime.strptime(m["date"][:10], "%Y-%m-%d").timestamp() * 1000)
        posts.insert(0, {
            "id": pid,
            "category": "留洋专区",
            "category_badge": "留洋专区",
            "title": f"[赛后评分] {m['news']['title']}",
            "author": fan_name,
            "avatar": "",
            "tag": fan_ip,
            "time": m["date"][:10],
            "created_at": dt_ts,
            "reply_count": 320 + m["round"] * 18,
            "likes": 1800 + m["round"] * 140,
            "is_hot": m["round"] >= 30,
            "content": f"{m['news']['summary']}\n\n主帅 {COACH_DISPLAY_FULL} 本场评分：{m['news']['hupu_thread']['coach_score']} 分。大家如何评价本场球队表现？",
            "replies": [
                {
                    "id": f"rc_{m['id']}_{idx}",
                    "username": c["username"],
                    "avatar": "",
                    "tag": c["tag"],
                    "time": m["date"][:10],
                    "likes": c["likes"],
                    "content": c["content"],
                }
                for idx, c in enumerate(m["news"]["hupu_thread"]["comments"])
            ],
        })
        added_posts += 1

    comm_path.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. 顶部滚轴 ticker_matches.json：主队最新 2 场 + 存档内同期真实其他比赛
    tickers = []
    for m in pol_matches[:2]:
        tickers.append({
            "id": f"ticker_{m['id']}",
            "match_id": m["id"],
            "league": m.get("league_name", "意乙"),
            "league_short": f"{m.get('league_name', '')}{m['round_label']}",
            "status": "FT",
            "time": "完赛",
            "is_overseas": True,
            "home_team": m["home_team"],
            "home_logo": "",
            "away_team": m["away_team"],
            "away_logo": "",
            "score_home": m["score_home"],
            "score_away": m["score_away"],
            "highlights": m["news"]["summary"][:28] + "...",
            "home_code": m["home_code"],
            "away_code": m["away_code"],
            "home_color": "#ea580c" if m["home_code"] == "VEN" else ("#dc2626" if m["home_code"] == "ODR" else "#334155"),
            "away_color": "#ea580c" if m["away_code"] == "VEN" else ("#dc2626" if m["away_code"] == "ODR" else "#334155"),
            "league_flag": m.get("league_flag", "circle-flags:it"),
        })

    # 从存档选取同期真实完赛非主队比赛作为滚轴背景
    latest_date = datetime.date.fromisoformat(pol_matches[0]["date"][:10]) if pol_matches else save.info.game_date
    bg_fixtures = [
        f for f in save.fixtures()
        if getattr(f, "home_goals", None) is not None
        and getattr(f, "competition_id", None) in (23, 188, 7, 11, 22)
        and abs((f.date - latest_date).days) <= 7
        and team_to_club.get(f.home_team_id, (None,))[0] not in (1179, 129566)
        and team_to_club.get(f.away_team_id, (None,))[0] not in (1179, 129566)
    ]
    comp_labels = {23: ("意乙", "circle-flags:it"), 188: ("波甲", "circle-flags:pl"), 7: ("英超", "circle-flags:gb-eng"), 11: ("法甲", "circle-flags:fr"), 22: ("意甲", "circle-flags:it")}
    for idx, f in enumerate(bg_fixtures[:2]):
        h_uid, h_raw = team_to_club.get(f.home_team_id, (None, "?"))
        a_uid, a_raw = team_to_club.get(f.away_team_id, (None, "?"))
        h_zh, h_code = clean_club_name(h_uid, h_raw)
        a_zh, a_code = clean_club_name(a_uid, a_raw)
        lg_name, lg_flag = comp_labels.get(f.competition_id, ("欧洲联赛", "circle-flags:eu"))
        tickers.append({
            "id": f"ticker_bg_{idx}_{f.date}",
            "match_id": 2000 + idx,
            "league": lg_name,
            "league_short": f"{lg_name}同期",
            "status": "FT",
            "time": "完赛",
            "is_overseas": False,
            "home_team": h_zh,
            "home_logo": "",
            "away_team": a_zh,
            "away_logo": "",
            "score_home": int(f.home_goals),
            "score_away": int(f.away_goals),
            "highlights": f"{f.date} 同期焦点对决",
            "home_code": h_code,
            "away_code": a_code,
            "home_color": "#1e293b",
            "away_color": "#0f766e",
            "league_flag": lg_flag,
        })

    (DATA_DIR / "ticker_matches.json").write_text(json.dumps(tickers, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ 资讯与社区增量同步完成：新增新闻 {added_news} 条，新增讨论帖 {added_posts} 条，滚轴 {len(tickers)} 场")


def main():
    print("=" * 60)
    print("🚀 开始执行 FM26 Companion Hub 全自动零 AI 同步")
    print("=" * 60)

    # Step 1: 复用现有阵容与转会脚本
    print("\n[1/5] 执行 build_rich_squad.py...")
    build_rich_squad.main()

    print("\n[2/5] 执行 sync_real_transfers.py...")
    sync_real_transfers.sync_transfers()

    # Step 2: 统一清洗主帅姓名
    print("\n[3/5] 统一主帅姓名映射...")
    sanitize_coach_names_in_data()

    # 打开最新存档的临时副本（彻底防止 FM 运行/自动保存时触发 SaveChangedError）
    save_path = get_latest_save()
    print(f"\n[4/5] 正在解析最新存档: {save_path}")
    tmp_save = os.path.join(tempfile.gettempdir(), f"fm_sync_copy_{os.getpid()}.fm")
    shutil.copy2(str(save_path), tmp_save)
    try:
        with fmsave.open(tmp_save) as save:
            team_to_club = {}
            for c in save.clubs():
                for t in getattr(c, "teams", []):
                    team_to_club[t.team_id] = (c.uid, c.name)
            all_players = list(save.players())
            players_info = {pl.uid: (pl.name or pl.full_name or "", pl.club_uid) for pl in all_players}
            player_pos_map = {pl.uid: get_player_pos_scores(pl) for pl in all_players if pl.club_uid in (1179, 129566, 292)}

            standings_summary = sync_standings(save, team_to_club, players_info)
            main_matches, newly_added = sync_all_matches_and_clubs(save, team_to_club, players_info, standings_summary, player_pos_map)

            print("\n[5/5] 增量生成资讯与社区数据...")
            sync_news_and_community(save, team_to_club, main_matches, newly_added)

            # 生成标准中文 + Emoji 提交信息供 sync_and_push.bat 使用
            gd_str = str(getattr(save.info, "game_date", ""))
            commit_msg = f"✨ feat: 自动同步 FM 存档最新数据 ({gd_str})" if newly_added else f"🔧 chore: 自动同步 FM 存档数据 ({gd_str})"
            (ROOT_DIR / ".git_commit_msg.tmp").write_text(commit_msg, encoding="utf-8")
    finally:
        if os.path.exists(tmp_save):
            os.remove(tmp_save)

    print("\n🎉 全流程零 AI 一键同步全部完成！")


if __name__ == "__main__":
    main()

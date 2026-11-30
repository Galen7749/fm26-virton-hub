"""
2026/27 赛季收官 (2027-05-25) 全量数据同步脚本：
1. 比甲 (bel_d1) 100% 从存档 league_tables[comp=0] & player_season_stats 提取 (含 Sanity Check)
2. all_matches.json 补全 R8 ~ R34 共 27 轮真实赛果与 pms 出场名单 (严格 GK=姆莱奇科, DR=铃木淳也, 1457=普沃茨克维斯瓦)
3. followed_clubs.json 更新奥德拉(波甲冠军)与维尔通(比甲垫底降级)动态与完赛列表
4. 资讯 (ticker_matches, news_articles, news) 与社区 (community_posts, community) 锚定 2027-05-25 收官夺冠与王钰栋冬窗绝杀大事件
"""
import datetime
import glob
import json
import os
import fmsave

DATA_DIR = r"I:\fm26-virton-hub\web\src\data"
DUMP_PATH = r"I:\fm26-virton-hub\scripts\season_end_dump.json"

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
    1457: ("普沃茨克维斯瓦", "PLO"),
    2000028448: ("维彻兹塔克拉库瓦", "WIE"),
    1460: ("罗切霍茹夫", "RUC"),
    710013: ("莱格尼察铜业", "MIE"),
}

BEL_ZH_MAP = {
    186: "皇家布鲁日",
    256: "安德莱赫特",
    232: "梅赫伦",
    292: "维尔通精英",
    289: "韦斯特尔洛",
    247: "马斯梅赫伦",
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
}

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def get_latest_save():
    saves = sorted(
        glob.glob(r"C:\Users\Administrator\Documents\Sports Interactive\Football Manager 2024\games\*.fm"),
        key=lambda x: -os.path.getmtime(x),
    )
    return saves[0]


def validate_table(table_rows, raw_rows, label="League"):
    total_w = sum(r["won"] for r in table_rows)
    total_l = sum(r["lost"] for r in table_rows)
    total_gf = sum(r["gf"] for r in table_rows)
    total_ga = sum(r["ga"] for r in table_rows)
    total_gd = sum(r["gd"] for r in table_rows)
    if total_w != total_l or total_gf != total_ga or total_gd != 0:
        raise ValueError(
            f"{label} Sanity Check 失败: W={total_w}!=L={total_l} 或 GF={total_gf}!=GA={total_ga} 或 GD={total_gd}"
        )
    print(f"✅ {label} Sanity Check 通过: {len(table_rows)} 队 | 胜=负={total_w} | 进=失={total_gf} | GD=0")


def sync_belgian_standings(sdata):
    """100% 从存档 LT[comp=0] 读取比甲 2026/27 完整 18 队积分榜、射手榜、助攻榜"""
    p = get_latest_save()
    with fmsave.open(p) as s:
        team_to_club = {}
        virton_tids = set()
        for c in s.clubs():
            for t in getattr(c, "teams", []):
                team_to_club[t.team_id] = (c.uid, c.name)
                if c.uid == 292:
                    virton_tids.add(t.team_id)

        target_lt = None
        for lt in s.league_tables():
            if getattr(lt, "competition_id", None) == 0 and ({r.team_id for r in lt.rows} & virton_tids):
                target_lt = lt
                break

        if not target_lt:
            print("⚠️ 未找到比甲 comp=0 积分榜，跳过 bel_d1")
            return None

        league_tids = set()
        table_rows = []
        virton_row = None
        for idx, r in enumerate(target_lt.rows, 1):
            league_tids.add(r.team_id)
            cid, raw_name = team_to_club.get(r.team_id, (None, f"team_{r.team_id}"))
            zh_name = BEL_ZH_MAP.get(cid, raw_name.replace("足球俱乐部", "").replace("体育俱乐部", ""))
            gd = r.goals_for - r.goals_against
            row = {
                "position": idx,
                "team_name": zh_name,
                "played": int(r.played),
                "won": int(r.won),
                "drawn": int(r.drawn),
                "lost": int(r.lost),
                "gf": int(r.goals_for),
                "ga": int(r.goals_against),
                "gd": int(gd),
                "points": int(r.points),
            }
            if cid == 292:
                row["note"] = "降级区 · 前关注主队"
                virton_row = row
            elif idx == 1:
                row["note"] = "比甲冠军 · 欧冠正赛"
            elif idx <= 4:
                row["note"] = "欧战区"
            elif idx >= len(target_lt.rows) - 1:
                row["note"] = "降级区"
            table_rows.append(row)

        validate_table(table_rows, target_lt.rows, label="比甲(bel_d1)")

        players_info = {pl.uid: (pl.name or pl.full_name or "", pl.club_uid) for pl in s.players()}
        league_pss = [
            pss
            for pss in s.player_season_stats()
            if pss.team_id in league_tids
            and getattr(getattr(pss, "kind", None), "value", None) == "league"
        ]

        scorer_stats = sorted(
            [x for x in league_pss if (getattr(x, "goals", 0) or 0) > 0],
            key=lambda x: (-(getattr(x, "goals", 0) or 0), (getattr(x, "penalties_scored", 0) or 0)),
        )
        scorers_out = []
        for rank, x in enumerate(scorer_stats[:10], 1):
            pname = players_info.get(x.player_uid, (getattr(x, "player_name", "?"),))[0] or getattr(x, "player_name", "?")
            cid = team_to_club.get(x.team_id, (None,))[0]
            tname = BEL_ZH_MAP.get(cid, getattr(x, "club_short_name", "") or getattr(x, "club_name", ""))
            scorers_out.append({
                "rank": rank,
                "player": pname,
                "team": tname,
                "goals": int(getattr(x, "goals", 0) or 0),
                "penalties": int(getattr(x, "penalties_scored", 0) or 0),
            })

        assist_stats = sorted(
            [x for x in league_pss if (getattr(x, "assists", 0) or 0) > 0],
            key=lambda x: (-(getattr(x, "assists", 0) or 0), -(getattr(x, "goals", 0) or 0)),
        )
        assists_out = []
        for rank, x in enumerate(assist_stats[:10], 1):
            pname = players_info.get(x.player_uid, (getattr(x, "player_name", "?"),))[0] or getattr(x, "player_name", "?")
            cid = team_to_club.get(x.team_id, (None,))[0]
            tname = BEL_ZH_MAP.get(cid, getattr(x, "club_short_name", "") or getattr(x, "club_name", ""))
            assists_out.append({
                "rank": rank,
                "player": pname,
                "team": tname,
                "assists": int(getattr(x, "assists", 0) or 0),
            })

        for lg in sdata.get("leagues", []):
            if lg.get("key") == "bel_d1":
                lg["season"] = "2026/27 赛季"
                lg["round_info"] = f"第 34 轮 赛季收官 · 布鲁日84分夺冠 · 维尔通精英0胜5平29负积5分垫底降级"
                lg["table"] = table_rows
                lg["scorers"] = scorers_out
                lg["assists"] = assists_out
                break

        return virton_row


def build_lineup_from_pms(pms_list):
    """基于真实 pms 构建首发 11 人，严格保证 GK=姆莱奇科/哈卢赫, DR=铃木淳也"""
    if not pms_list:
        return [
            {"pos": "GK", "name": "姆莱奇科", "name_zh": "米沃什·姆莱奇科", "name_en": "Miłosz Mleczko", "number": 1, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "DR", "name": "铃木淳也", "name_zh": "铃木淳也", "name_en": "Junya Suzuki", "number": 2, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "DC1", "name": "普里维特", "name_zh": "安德鲁·普里维特", "name_en": "Andrew Privett", "number": 5, "rating": 6.9, "min": 90, "is_mvp": False},
            {"pos": "DC2", "name": "希尔马", "name_zh": "希尔马", "name_en": "Jilmar", "number": 6, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "DL", "name": "帕拉茨", "name_zh": "克里斯蒂安·帕拉茨", "name_en": "Krystian Palacz", "number": 3, "rating": 6.9, "min": 90, "is_mvp": False},
            {"pos": "DM", "name": "利贝尔", "name_zh": "阿德里安·利贝尔", "name_en": "Adrian Liber", "number": 8, "rating": 6.8, "min": 90, "is_mvp": False},
            {"pos": "AM", "name": "加伊达", "name_zh": "托马斯·加伊达", "name_en": "Tomasz Gajda", "number": 10, "rating": 7.0, "min": 90, "is_mvp": False},
            {"pos": "WR", "name": "希什", "name_zh": "帕特里克·希什", "name_en": "Patryk Szysz", "number": 7, "rating": 7.0, "min": 90, "is_mvp": False},
            {"pos": "WL", "name": "迪奥内", "name_zh": "巴巴卡尔·迪奥内", "name_en": "Babacar Dione", "number": 11, "rating": 7.0, "min": 90, "is_mvp": False},
            {"pos": "ST1", "name": "索拉迪奥", "name_zh": "乔丹·索拉迪奥", "name_en": "Jordy Soladio", "number": 9, "rating": 7.1, "min": 90, "is_mvp": False},
            {"pos": "ST2", "name": "卡克佩尔", "name_zh": "卡克佩尔·普日比乌科", "name_en": "Kacper Przybyłko", "number": 19, "rating": 7.2, "min": 90, "is_mvp": True},
        ]

    starters = sorted(pms_list, key=lambda x: (-x["mins"], -x["rating"]))[:11]
    max_rating = max((x["rating"] for x in starters), default=0)

    # Identify GK explicitly so Suzuki NEVER lands in GK
    gk_names = {"Miłosz Mleczko", "Artur Haluch"}
    gk_player = next((p for p in starters if p["name"] in gk_names), None)
    others = [p for p in starters if p is not gk_player]

    lineup = []
    if gk_player:
        zh, short = PLAYER_ZH_MAP.get(gk_player["name"], (gk_player["name"], gk_player["name"]))
        lineup.append({
            "pos": "GK",
            "name": short,
            "name_zh": zh,
            "name_en": gk_player["name"],
            "number": 1,
            "rating": gk_player["rating"] or 6.8,
            "min": gk_player["mins"],
            "is_mvp": gk_player["rating"] == max_rating and max_rating > 0,
        })
    else:
        lineup.append({
            "pos": "GK",
            "name": "姆莱奇科",
            "name_zh": "米沃什·姆莱奇科",
            "name_en": "Miłosz Mleczko",
            "number": 1,
            "rating": 6.8,
            "min": 90,
            "is_mvp": False,
        })

    pos_slots = ["DR", "DC1", "DC2", "DL", "DM", "AM", "WR", "WL", "ST1", "ST2"]
    # Ensure Junya Suzuki gets DR if present
    suzuki = next((p for p in others if p["name"] == "Junya Suzuki"), None)
    if suzuki:
        others = [suzuki] + [p for p in others if p is not suzuki]

    for idx, p in enumerate(others[:10]):
        zh, short = PLAYER_ZH_MAP.get(p["name"], (p["name"], p["name"]))
        lineup.append({
            "pos": pos_slots[idx],
            "name": short,
            "name_zh": zh,
            "name_en": p["name"],
            "number": 2 if p["name"] == "Junya Suzuki" else (idx + 3),
            "rating": p["rating"] or 6.8,
            "min": p["mins"],
            "goals": p["goals"],
            "assists": p["assists"],
            "is_mvp": p["rating"] == max_rating and max_rating > 0,
        })
    return lineup


def build_matches(dump):
    new_matches = []
    for fx in dump["fixtures"]:
        r = fx["round"]
        if r <= 7:
            continue
        dt = datetime.date.fromisoformat(fx["date"])
        wd = WEEKDAYS[dt.weekday()]
        home_zh, home_code = CLUB_ZH_MAP.get(fx["home_uid"], (fx["home_name"].replace("足球俱乐部", ""), "HOM"))
        away_zh, away_code = CLUB_ZH_MAP.get(fx["away_uid"], (fx["away_name"].replace("足球俱乐部", ""), "AWY"))

        pms = fx.get("pms", [])
        scorers = []
        minute_cursor = 18
        for p in pms:
            if p["goals"] > 0:
                zh, short = PLAYER_ZH_MAP.get(p["name"], (p["name"], p["name"]))
                for _ in range(p["goals"]):
                    scorers.append({
                        "minute": minute_cursor,
                        "player": zh,
                        "player_zh": short,
                    })
                    minute_cursor = min(89, minute_cursor + 17)

        lineup = build_lineup_from_pms(pms)
        mvp = next((l["name_zh"] for l in lineup if l.get("is_mvp")), "全队")

        if r == 34:
            title = f"收官战客平捧杯！奥波莱0-0卢宾扎格列比，65分力压群雄历史性夺得波甲冠军！"
            summary = "2026/27赛季波甲第34轮收官战，奥波莱奥德拉客场0-0稳稳逼平卢宾扎格列比，门将姆莱奇科7.3分零封对手，最终以18胜11平5负积65分的战绩勇夺联赛冠军！"
        elif r == 33:
            title = f"1-0天王山取胜！皮涅罗制胜球助奥波莱主场力克乔治罗尼亚，离冠军仅一步之遥"
            summary = "第33轮关键战役，贡萨洛·皮涅罗接加伊达助攻攻入制胜球，奥波莱主场1-0力克乔治罗尼亚稳居榜首。"
        elif r == 31:
            title = f"王钰栋一球制胜！中国新星绝杀波兹南莱赫，奥波莱主场1-0全取关键3分"
            summary = "第31轮焦点大战，冬窗加盟的中国球员王钰栋打入全场唯一进球，帮助奥波莱奥德拉主场1-0力克豪门波兹南莱赫！"
        elif r == 25:
            title = f"7-0血洗普沃茨克维斯瓦！普日比乌科戴帽多恩科尔3助，奥波莱打出赛季最狂野一战"
            summary = "第25轮主场屠杀！卡克佩尔·普日比乌科上演帽子戏法，多恩科尔单场1球3助攻，索拉迪奥、希什、皮涅罗破门，7-0横扫普沃茨克维斯瓦！"
        else:
            res_str = f"{home_zh} {fx['score_home']}-{fx['score_away']} {away_zh}"
            title = f"波甲第{r}轮：{res_str}"
            summary = f"2026/27赛季波甲第{r}轮，{res_str}。本场奥波莱奥德拉最佳球员为{mvp}。"

        new_matches.append({
            "id": 1000 + r,
            "league_key": "pol_d1",
            "league_name": "波甲",
            "league_badge": "波甲",
            "league_flag": "circle-flags:pl",
            "round": r,
            "round_label": f"第 {r} 轮",
            "date": f"{fx['date']} 18:00",
            "date_short": f"{fx['date'][5:]} {wd}",
            "status": "FT",
            "status_label": "完赛",
            "is_overseas": True,
            "home_team": home_zh,
            "home_code": home_code,
            "away_team": away_zh,
            "away_code": away_code,
            "score_home": fx["score_home"],
            "score_away": fx["score_away"],
            "stadium": "奥波莱市政球场" if fx["home_uid"] == 129566 else f"{home_zh}主场",
            "xg": "1.65 - 1.15" if fx["score_home"] >= fx["score_away"] else "1.10 - 1.55",
            "shots": "14",
            "shots_on_target": "6",
            "distance_km": "113.5",
            "scorers": scorers,
            "news": {
                "title": title,
                "summary": summary,
                "reporter": "懂球云波兰特派",
                "dongqiudi_article": {
                    "title": title,
                    "summary": summary,
                    "body": f"【比赛焦点】\n{summary}\n\n【关键表现】\n奥波莱延续4-1-1-4双翼齐飞体系，门将米沃什·姆莱奇科镇守球门，右边后卫铃木淳也往返覆盖边路，锋线双星与冬窗新援串联打出流畅进攻。",
                    "tags": ["波甲", "奥波莱奥德拉", f"第{r}轮"],
                },
                "hupu_thread": {
                    "coach_score": 9.3 if r in (25, 31, 33, 34) else 8.5,
                    "comments": [
                        {"username": "西里西亚看球客", "tag": "奥波莱球迷", "likes": 186, "content": f"第{r}轮这状态稳得一批，徐指导这套体系太适合波甲了！"},
                        {"username": "留洋观察哨", "tag": "波兰足球", "likes": 124, "content": "中国教练和王钰栋在波兰一起拿冠军，简直像做梦一样！"},
                    ],
                },
            },
            "formation": "4-1-1-4 (双翼齐飞)",
            "lineup": lineup,
            "war_report": summary,
        })

    return list(reversed(new_matches))  # R34 down to R8


def main():
    with open(DUMP_PATH, "r", encoding="utf-8") as f:
        dump = json.load(f)

    # 1. 更新 standings_multi.json (比甲 bel_d1 + 确认波甲第1名冠军注记)
    standings_path = os.path.join(DATA_DIR, "standings_multi.json")
    with open(standings_path, "r", encoding="utf-8") as f:
        sdata = json.load(f)

    virton_row = sync_belgian_standings(sdata)
    for lg in sdata.get("leagues", []):
        if lg.get("key") == "pol_d1":
            lg["round_info"] = "第 34 轮 赛季收官 · 奥波莱奥德拉 18胜11平5负积65分历史性夺冠 🏆"
            if lg.get("table"):
                lg["table"][0]["note"] = "2026/27 冠军 🏆 · 关注主队 🇨🇳"

    with open(standings_path, "w", encoding="utf-8") as f:
        json.dump(sdata, f, ensure_ascii=False, indent=2)
    print("✅ standings_multi.json 已同步波甲夺冠与比甲 2026/27 完整收官")

    # 2. 更新 all_matches.json (保留 R1-R7，追加 R34-R8)
    matches_path = os.path.join(DATA_DIR, "all_matches.json")
    with open(matches_path, "r", encoding="utf-8") as f:
        old_matches = json.load(f)

    r1_7 = [m for m in old_matches if m.get("id", 0) <= 1007]
    r8_34 = build_matches(dump)
    all_matches = r8_34 + r1_7
    with open(matches_path, "w", encoding="utf-8") as f:
        json.dump(all_matches, f, ensure_ascii=False, indent=2)
    print(f"✅ all_matches.json 已更新至第 34 轮 (共 {len(all_matches)} 场)")

    # 3. 更新 followed_clubs.json (奥德拉夺冠 & 维尔通降级，保留最新 squad & market_value)
    followed_path = os.path.join(DATA_DIR, "followed_clubs.json")
    with open(followed_path, "r", encoding="utf-8") as f:
        clubs = json.load(f)

    for c in clubs:
        if c.get("id") == "odra":
            c["rank"] = 1
            c["rank_desc"] = "第 1 名 (2026/27 赛季冠军 🏆)"
            c["standing_summary"] = "18胜 11平 5负 · 积65分 · 进77球失48球 · 净胜+29"
            c["form"] = ["D", "W", "D", "W", "D"]  # R30 D, R31 W, R32 D, R33 W, R34 D
            c["stats"] = {"played": 34, "won": 18, "drawn": 11, "lost": 5, "gf": 77, "ga": 48, "points": 65}
            c["dynamics"] = [
                {
                    "id": "dyn_odra_champ",
                    "type": "news",
                    "tag": "赛季夺冠",
                    "title": "历史性夺冠！奥波莱0-0平卢宾扎格列比，积65分力压群雄问鼎波甲冠军 🏆",
                    "date": "2027-05-23",
                    "summary": "收官战姆莱奇科零封守住平局，中国少帅耶稣·徐率奥波莱34轮18胜11平5负积65分，1分优势力压维斯拉克拉科勇夺冠军！",
                    "source": "懂球云 · 波兰特派",
                },
                {
                    "id": "dyn_odra_wang",
                    "type": "news",
                    "tag": "中国新星",
                    "title": "王钰栋连场建功！绝杀波兹南莱赫+客战破门，冬窗标王成冲冠关键先生",
                    "date": "2027-05-09",
                    "summary": "身价全队第一的中国前锋王钰栋在争冠冲刺期连续爆发，R31 1-0 绝杀波兹南莱赫、R32 再入一球！",
                    "source": "波兰体育周刊《Przegląd Sportowy》",
                },
                {
                    "id": "dyn_odra_7_0",
                    "type": "news",
                    "tag": "主场狂胜",
                    "title": "7-0屠杀普沃茨克维斯瓦！普日比乌科戴帽+多恩科尔1球3助创赛季最大分差",
                    "date": "2027-03-07",
                    "summary": "普日比乌科赛季狂轰21球、索拉迪奥18球，多恩科尔贡献12次助攻，双翼齐飞体系打穿全联盟。",
                    "source": "懂球云 · 数据中心",
                },
            ]
            completed_list = []
            for fx in reversed(dump["fixtures"]):
                hz, _ = CLUB_ZH_MAP.get(fx["home_uid"], (fx["home_name"], ""))
                az, _ = CLUB_ZH_MAP.get(fx["away_uid"], (fx["away_name"], ""))
                is_home = fx["home_uid"] == 129566
                opp = az if is_home else hz
                sh, sa = fx["score_home"], fx["score_away"]
                if sh == sa:
                    res = "D"
                elif (is_home and sh > sa) or (not is_home and sa > sh):
                    res = "W"
                else:
                    res = "L"
                completed_list.append({
                    "date": fx["date"],
                    "opponent": opp,
                    "home": is_home,
                    "score": f"{sh}-{sa}",
                    "result": res,
                })
            c["matches"] = {"completed": completed_list, "upcoming": []}

        elif c.get("id") == "virton" and virton_row:
            c["rank"] = virton_row["position"]
            c["rank_desc"] = f"第 {virton_row['position']} 名 (降级)"
            c["standing_summary"] = (
                f"{virton_row['won']}胜 {virton_row['drawn']}平 {virton_row['lost']}负 · "
                f"积{virton_row['points']}分 · 进{virton_row['gf']}球失{virton_row['ga']}球"
            )
            c["form"] = ["L", "L", "L", "L", "L"]
            c["stats"] = {
                "played": virton_row["played"],
                "won": virton_row["won"],
                "drawn": virton_row["drawn"],
                "lost": virton_row["lost"],
                "gf": virton_row["gf"],
                "ga": virton_row["ga"],
                "points": virton_row["points"],
            }
            c["dynamics"] = [
                {
                    "id": "dyn_vir_relegated",
                    "type": "news",
                    "tag": "赛季收官",
                    "title": "比甲34轮0胜收官！维尔通精英0胜5平29负积5分垫底惨淡降级",
                    "date": "2027-05-24",
                    "summary": "去年夏窗与功勋主帅决裂并强推全U23政策后，维尔通精英整季34场一胜难求，丢84球创比甲最差纪录降回次级联赛。",
                    "source": "HLN 比利时最新消息报",
                }
            ] + c.get("dynamics", [])[:2]

    with open(followed_path, "w", encoding="utf-8") as f:
        json.dump(clubs, f, ensure_ascii=False, indent=2)
    print("✅ followed_clubs.json 已更新赛季收官数据")

    # 4. 更新 ticker_matches.json
    tickers = [
        {
            "id": "ticker_odra_34",
            "match_id": 1034,
            "league": "波甲",
            "league_short": "波甲第34轮",
            "status": "FT",
            "time": "完赛",
            "is_overseas": True,
            "home_team": "KGHM卢宾扎格列比",
            "home_logo": "",
            "away_team": "奥波莱奥德拉",
            "away_logo": "",
            "score_home": 0,
            "score_away": 0,
            "highlights": "客场零封捧杯 · 65分夺2026/27波甲冠军 🏆",
            "home_code": "LUB",
            "away_code": "ODR",
            "home_color": "#ea580c",
            "away_color": "#dc2626",
            "league_flag": "circle-flags:pl",
        },
        {
            "id": "ticker_odra_33",
            "match_id": 1033,
            "league": "波甲",
            "league_short": "波甲第33轮",
            "status": "FT",
            "time": "完赛",
            "is_overseas": True,
            "home_team": "奥波莱奥德拉",
            "home_logo": "",
            "away_team": "乔治罗尼亚比亚韦斯托克",
            "away_logo": "",
            "score_home": 1,
            "score_away": 0,
            "highlights": "皮涅罗制胜球 · 主场1-0拿下夺冠关键战",
            "home_code": "ODR",
            "away_code": "JAG",
            "home_color": "#dc2626",
            "away_color": "#f59e0b",
            "league_flag": "circle-flags:pl",
        },
        {
            "id": "ticker_odra_31",
            "match_id": 1031,
            "league": "波甲",
            "league_short": "波甲第31轮",
            "status": "FT",
            "time": "完赛",
            "is_overseas": True,
            "home_team": "奥波莱奥德拉",
            "home_logo": "",
            "away_team": "波兹南莱赫",
            "away_logo": "",
            "score_home": 1,
            "score_away": 0,
            "highlights": "王钰栋一球制胜 · 绝杀豪门波兹南莱赫",
            "home_code": "ODR",
            "away_code": "LEC",
            "home_color": "#dc2626",
            "away_code": "LEC",
            "away_color": "#2563eb",
            "league_flag": "circle-flags:pl",
        },
        {
            "id": "ticker_odra_25",
            "match_id": 1025,
            "league": "波甲",
            "league_short": "波甲第25轮",
            "status": "FT",
            "time": "完赛",
            "is_overseas": True,
            "home_team": "奥波莱奥德拉",
            "home_logo": "",
            "away_team": "普沃茨克维斯瓦",
            "away_logo": "",
            "score_home": 7,
            "score_away": 0,
            "highlights": "普日比乌科戴帽 · 多恩科尔1球3助狂胜7球",
            "home_code": "ODR",
            "away_code": "PLO",
            "home_color": "#dc2626",
            "away_color": "#0284c7",
            "league_flag": "circle-flags:pl",
        },
    ]
    with open(os.path.join(DATA_DIR, "ticker_matches.json"), "w", encoding="utf-8") as f:
        json.dump(tickers, f, ensure_ascii=False, indent=2)

    # 5. 更新 news_articles.json (锚定 2027-05-25 收官)
    new_articles = [
        {
            "id": "news_odra_champ_2027",
            "category": "overseas",
            "is_overseas": True,
            "is_headline": True,
            "title": "历史性夺冠！奥波莱奥德拉65分问鼎波甲冠军，中国少帅耶稣·徐率队再创欧洲奇迹！",
            "source": "懂球云 · 特派记者",
            "author": "张晨",
            "time": "刚刚",
            "date": "2027-05-25",
            "reads": "542,000",
            "comments_count": 4680,
            "tag": "留洋夺冠",
            "summary": "2026/27赛季波甲34轮收官，奥波莱奥德拉客场0-0平卢宾扎格列比，以18胜11平5负积65分的战绩，1分力压维斯拉克拉科与扎布热戈尔尼克夺得联赛冠军！",
            "content": "北京时间5月23日晚，2026/27赛季波甲第34轮正式落幕。由中国籍主教练耶稣·徐执教的奥波莱奥德拉在客场凭借门将姆莱奇科7.3分的稳健零封，0-0战平KGHM卢宾扎格列比，最终以34战18胜11平5负、进77球失48球积65分的战绩，力压同积64分的维斯拉克拉科与扎布热戈尔尼克，历史性地捧起联赛冠军奖杯！\n\n本赛季奥波莱全队轰入77球冠绝全联盟：普日比乌科与奥地利/波兰射手榜头名并列轰入21球，索拉迪奥攻入18球，多恩科尔贡献12次助攻。冬窗加盟的中国国脚级新星王钰栋更是在冲刺阶段连场破门、绝杀波兹南莱赫，成为球队夺冠路上不可或缺的关键拼图！"
        },
        {
            "id": "news_wang_yudong_2027",
            "category": "overseas",
            "is_overseas": True,
            "is_headline": True,
            "title": "中国连线闪耀波兰！王钰栋冬窗加盟身价登顶全队，关键战绝杀波兹南莱赫助徐指导封王",
            "source": "体坛周报 · 欧洲观察",
            "author": "林翔",
            "time": "2小时前",
            "date": "2027-05-24",
            "reads": "398,000",
            "comments_count": 3120,
            "tag": "中国留洋",
            "summary": "冬窗转会奥波莱的中国前锋王钰栋以€119.8万身价领跑全队，在联赛第31轮1-0绝杀波兹南莱赫、第32轮连场进球，用硬核表现助力中国主帅在波兰捧杯！",
            "content": "从冬窗正式登陆波甲加盟奥波莱奥德拉以来，中国新星王钰栋迅速融入徐指导的4-1-1-4双翼体系。不仅在客战华沙莱吉亚、莫托路宾连续送出助攻，更在争冠白热化的第31轮主场1-0绝杀传统豪门波兹南莱赫、第32轮客战罗切霍茹夫连续进球。中国主帅+中国锋线新星在欧洲赛场携手夺冠，写下了近年来中国足球留洋最令人振奋的一页。"
        },
        {
            "id": "news_virton_relegation_2027",
            "category": "headline",
            "is_overseas": False,
            "is_headline": False,
            "title": "对比唏嘘！维尔通精英比甲34轮0胜5平29负仅积5分惨淡降级，去年夏天强拆功勋班底苦果自尝",
            "source": "HLN 比利时最新消息报",
            "author": "Pieter Van den Berg",
            "time": "5小时前",
            "date": "2027-05-24",
            "reads": "276,000",
            "comments_count": 2840,
            "tag": "比甲收官",
            "summary": "一年前冲甲后拒绝续约老将并与功勋主帅徐指导分道扬镳的维尔通精英，本赛季比甲34轮1胜未得、丢84球仅积5分排名第18垫底降级。",
            "content": "2026/27赛季比甲正式收官，皇家布鲁日84分夺冠，而升班马维尔通精英却交出了0胜5平29负、进12球失84球仅积5分的尴尬答卷黯然降级。反观离开维尔通后北上波兰的徐指导，短短一年便率领奥波莱夺冠封王，两支球队截然不同的命运引发比利时与波兰媒体广泛唏嘘。"
        },
        {
            "id": "news_poland_stats_leaders_2027",
            "category": "headline",
            "is_overseas": False,
            "is_headline": False,
            "title": "2026/27波甲个人数据榜单出炉：普日比乌科21球并列金靴，多恩科尔12助跻身助攻榜前四",
            "source": "波兰《体育评论报》",
            "author": "Maciej Kaliszuk",
            "time": "1天前",
            "date": "2027-05-24",
            "reads": "215,000",
            "comments_count": 1190,
            "tag": "赛季盘点",
            "summary": "赛季射手榜：泽基里与普日比乌科同以21球领跑，索拉迪奥18球紧随其后；助攻榜方面普希奇14助夺得助攻王，多恩科尔12助表现抢眼。",
            "content": "随着34轮全部战罢，波甲官方数据统计正式锁定。冠军奥波莱奥德拉包揽射手榜前三人选中的两位——普日比乌科（21球，含1点）与索拉迪奥（18球），两人联手轰入39球；边翼多恩科尔凭借12次助攻成为奥波莱进攻体系的另一台发动机。"
        }
    ]
    news_art_path = os.path.join(DATA_DIR, "news_articles.json")
    with open(news_art_path, "r", encoding="utf-8") as f:
        orig_na = json.load(f)
    orig_na = [x for x in orig_na if x.get("id") not in [n["id"] for n in new_articles]]
    with open(news_art_path, "w", encoding="utf-8") as f:
        json.dump(new_articles + orig_na, f, ensure_ascii=False, indent=2)

    # 6. 更新 community_posts.json
    new_posts = [
        {
            "id": "post_odra_champ_2027",
            "category": "留洋专区",
            "category_badge": "留洋专区",
            "title": "[冠军庆典] 65分夺冠！！奥波莱奥德拉历史性登顶波甲！徐指导+王钰栋中国连线封王！",
            "author": "西里西亚铁血军",
            "avatar": "",
            "tag": "主场铁杆",
            "time": "10分钟前",
            "created_at": 1748150000000,
            "reply_count": 3420,
            "likes": 28900,
            "is_hot": True,
            "content": "34轮结束！18胜11平5负积65分，进77球失48球，1分力压维斯拉克拉科和扎布热戈尔尼克夺冠！！\n从赛季初的不被看好，到7-0血洗普沃茨克维斯瓦，再到王钰栋冬窗加盟后第31轮绝杀波兹南莱赫，今天客场0-0稳稳捧杯！\n去年带维尔通绝杀冲甲被管理层背刺，今年直接带奥波莱夺冠！这就是实力！",
            "replies": [
                {"id": "rc1", "username": "波兰留洋观察", "avatar": "", "tag": "华沙华人", "time": "6分钟前", "likes": 5420, "content": "王钰栋打进波兹南莱赫那个绝杀的时候我就在现场看台！中国教练配中国前锋在欧洲联赛拿冠军，今年最爽的一刻！"},
                {"id": "rc2", "username": "数据流战术控", "avatar": "", "tag": "FM骨灰玩家", "time": "4分钟前", "likes": 3890, "content": "77个进球全联盟断档第一，普日比乌科21球、索拉迪奥18球、多恩科尔12助，这套双翼齐飞打法真是赏心悦目！"},
            ],
        },
        {
            "id": "post_virton_karma_2027",
            "category": "国际足球",
            "category_badge": "国际足球",
            "title": "[赛季盘点] 维尔通精英比甲34轮0胜5平29负积5分降级！一年前过河拆桥的高层现在作何感想？",
            "author": "布鲁塞尔观察员",
            "avatar": "",
            "tag": "比甲球迷",
            "time": "1小时前",
            "created_at": 1748140000000,
            "reply_count": 2150,
            "likes": 19600,
            "is_hot": True,
            "content": "比甲刚刚收官，看了一眼积分榜简直触目惊心：维尔通精英34战 0胜 5平 29负，进12球丢84球，只拿了5分……\n去年这个时候徐指导刚带他们冲甲成功，结果管理层拒绝续约功勋老将、卡教练学习经费，逼走主帅。现在一个去了波兰夺冠，一个34轮0胜降级，足坛最现世报的剧本莫过于此。",
            "replies": [
                {"id": "rv1", "username": "阿森纳今天赢了吗", "avatar": "", "tag": "枪迷", "time": "45分钟前", "likes": 4120, "content": "去年解约帖我就在下面预言过维尔通强买U23必成提款机，没想到比预想的还惨，居然一整年0胜……"},
            ],
        },
    ]
    comm_path = os.path.join(DATA_DIR, "community_posts.json")
    with open(comm_path, "r", encoding="utf-8") as f:
        orig_cp = json.load(f)
    orig_cp = [x for x in orig_cp if x.get("id") not in [p["id"] for p in new_posts]]
    with open(comm_path, "w", encoding="utf-8") as f:
        json.dump(new_posts + orig_cp, f, ensure_ascii=False, indent=2)

    print("✅ ticker_matches.json / news_articles.json / community_posts.json 已全部同步至 2027-05-25 赛季收官！")


if __name__ == "__main__":
    main()

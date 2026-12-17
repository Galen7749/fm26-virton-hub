import json
from pathlib import Path
import datetime
import glob
import os
import shutil
import tempfile
import fmsave

SAVE_DIR = r"C:\Users\Administrator\Documents\Sports Interactive\Football Manager 2024\games\*.fm"
FOLLOWED_PATH = Path(r"I:\fm26-virton-hub\web\src\data\followed_clubs.json")

# 货币换算系数常量 CURRENCY_MULTIPLIER (从底层原始单位换算为游戏显示货币)
CURRENCY_MULTIPLIER = 1.0

ZH_NAME_MAP = {
    # Odra Opole
    "Kacper Przybyłko": "卡克佩尔·普日比乌科",
    "Jordy Soladio": "霍尔迪·索拉迪奥",
    "Patryk Szysz": "帕特里克·西什",
    "Babacar Dione": "巴巴卡尔·迪奥内",
    "Marin Pilj": "马林·皮尔伊",
    "Tomasz Gajda": "托马斯·加伊达",
    "Adrian Liber": "阿德里安·利贝尔",
    "Franciszek Franczak": "弗朗西斯泽克·弗朗恰克",
    "Jilmar": "希尔马",
    "Andrew Privett": "安德鲁·普里维特",
    "Junya Suzuki": "铃木淳也",
    "Mateusz Spychała": "马特乌什·斯皮哈瓦",
    "Krystian Palacz": "克里斯蒂安·帕拉茨",
    "Jakub Szrek": "雅库布·什雷克",
    "Miłosz Mleczko": "米沃什·姆莱奇科",
    "Artur Haluch": "阿尔图尔·哈卢赫",
    "Branislav Spáčil": "布拉尼斯拉夫·斯帕奇尔",
    "Joshua Pérez": "约书亚·佩雷斯",
    "Stanisław Gieroba": "斯坦尼斯瓦夫·吉耶罗巴",
    "Mathieu Scalet": "马修·斯卡莱",
    "Szymon Szkliński": "希蒙·什克林斯基",
    "Szymon Mida": "希蒙·米达",
    "Adam Wójcik": "亚当·沃伊奇克",
    "Jakub Pochcioł": "雅库布·波赫乔乌",
    "Jakub Nykiel": "雅库布·尼克尔",
    "Marcel Białowąs": "马塞尔·比亚沃翁斯",
    "Marcin Staś": "马尔钦·斯塔斯",
    "Nemanja Mijušković": "内马尼亚·米尤斯科维奇",
    "Cássio": "卡西奥",
    "Wang Yudong": "王钰栋",
    "Milton Valenzuela": "米尔顿·巴伦苏埃拉",
    "Gonzalo Piñeiro": "贡萨洛·皮涅罗",
    "José Alberti": "何塞·阿尔贝蒂",
    "Edoardo Iannoni": "爱德华多·伊安诺尼",
    "Jacky Donkor": "贾基·多恩科尔",
    "Michał Feliks": "米哈乌·费利克斯",
    "Gyrano Kerk": "吉拉诺·克尔克",
    "Sahmkou Camara": "萨姆库·卡马拉",
    "Reggie Walsh": "雷吉·沃尔什",
    "Neo Rapoo": "尼奥·拉普",
    "Jakub Mądrzyk": "雅库布·蒙德日克",
    "Miłosz Matysik": "米沃什·马蒂西克",
    "Artemijus Tutyškinas": "阿尔特米尤斯·图蒂什基纳斯",
    "Amadou Danté": "阿马杜·丹特",
    "Michał Gusta": "米哈乌·古斯塔",
    "Kamil Pędzich": "卡米尔·彭齐赫",
    # Venezia FC
    "Silas Huber": "西拉斯·胡贝尔",
    "Kota Tawaratsumida": "俵积田晃太",
    "Akor Adams": "阿科尔·亚当斯",
    "Armel Bella-Kotchap": "阿梅尔·贝拉-科查普",
    "Luis Quintero": "路易斯·金特罗",
    "Warren Bondo": "沃伦·邦多",
    "Gianluca Busio": "詹卢卡·布西奥",
    "Mattéo Tramoni": "马泰奥·特拉莫尼",
    "Albion Rrahmani": "阿尔比恩·拉赫马尼",
    "Almugera Kabar": "阿尔穆格拉·卡巴尔",
    "Elijah Dijkstra": "伊莱贾·代克斯特拉",
    "Vasco Moreira": "瓦斯科·莫雷拉",
    "Lamine Fanne": "拉明·范内",
    "Andrea Adorante": "安德烈亚·阿多兰特",
    "Marin Šverko": "马林·什韦尔科",
    "Max Arfsten": "马克斯·阿夫斯滕",
    "Þórir Jóhann Helgason": "索里尔·赫尔加松",
    "Przemysław Frankowski": "普热梅斯瓦夫·弗兰科夫斯基",
    "Michael Venturi": "迈克尔·文图里",
    "Matteo Dagasso": "马泰奥·达加索",
    "Marko Farji": "马尔科·法尔吉",
    "Edoardo Mariani": "爱德华多·马里亚尼",
    "Redouane Halhal": "里杜安·哈尔哈尔",
    "Davide Donadei": "达维德·多纳代伊",
    "Yevgen Morozov": "叶夫根·莫罗佐夫",
    "Mario Perlingieri": "马里奥·佩林吉耶里",
    "Aleksander Wyganowski": "亚历山大·维加诺夫斯基",
    "Alejandro Garnacho": "亚历杭德罗·加纳乔",
    "Mattia Viti": "马蒂亚·维蒂",
    "Che Adams": "切·亚当斯",
    "Danila Krutov": "达尼拉·克鲁托夫",
    # Manchester United
    "Willian Pacho": "威廉·帕乔",
    "Bart Verbruggen": "巴特·费尔布吕亨",
    "Tino Livramento": "蒂诺·利夫拉门托",
    "Benjamin Šeško": "本杰明·谢什科",
    "Anthony Gordon": "安东尼·戈登",
    "Can Uzun": "詹·乌尊",
    "João Neves": "若昂·内维斯",
    "Vitor Roque": "维托尔·罗克",
    "Kenneth Taylor": "肯尼思·泰勒",
    "Bryan Mbeumo": "布莱恩·姆贝莫",
    "Matthijs de Ligt": "马泰斯·德里赫特",
    "Leny Yoro": "莱尼·约罗",
    "Maghnes Akliouche": "马格内斯·阿克利乌什",
    "Awale Schuermans": "阿瓦莱·舒尔曼斯",
    "Ayden Heaven": "艾登·海文",
    "Trent Alexander-Arnold": "特伦特·亚历山大-阿诺德",
    "Moron Baptiste": "莫隆·巴蒂斯特",
    "Jacob Ambæk": "雅各布·安贝克",
    "David Raum": "大卫·劳姆",
    "Kostantis Tzolakis": "康斯坦蒂斯·措拉基斯",
    "JJ Gabriel": "JJ·加布里埃尔",
    "Lisandro Martínez": "利桑德罗·马丁内斯",
    "Diogo Dalot": "迪奥戈·达洛特",
    "Marcus Rashford": "马库斯·拉什福德",
    "Bruno Fernandes": "布鲁诺·费尔南德斯",
    "Christian Comotto": "克里斯蒂安·科莫托",
    "Amir Ibragimov": "阿米尔·伊布拉吉莫夫",

    # Virton
    "Thomas Vincensini": "托马斯·文森辛尼",
    "Kelyan Cavelier": "凯利安·卡维利耶",
    "Arthur Drouart": "阿瑟·德鲁瓦特",
    "Florian Lesquoy": "弗洛里安·莱斯夸",
    "Srdjan Spiridonovic": "斯尔詹·斯皮里多诺维奇",
    "Baptiste Guillaume": "巴蒂斯特·吉约姆",
    "Karim Cissé": "卡里姆·西塞",
    "Moussa Sylla": "穆萨·西拉",
    "El Haddadi": "埃尔·哈达迪",
    "Paul Wade": "保罗·韦德",
    "Aymeric Amoussou": "艾梅里克·阿莫苏",
    "De Waele": "德瓦勒",
    "Verhulst": "维尔赫斯特",
    "Yanis Lentini": "亚尼斯·伦蒂尼",
    "Maxime Guillaume": "马克西姆·纪尧姆",
    "Sullivan Coulibaly": "沙利文·库利巴利",
    "Allan Tchaptchet": "阿兰·特查普切特",
    "Antoine Valério": "安托万·瓦莱里奥",
    "Aliou Dembélé": "阿卢·登贝莱"
}

NATION_MAP = {
    161: ("波兰", "circle-flags:pl"),
    55: ("中国", "circle-flags:cn"),
    61: ("日本", "circle-flags:jp"),
    200: ("日本", "circle-flags:jp"),
    187: ("阿根廷", "circle-flags:ar"),
    189: ("巴西", "circle-flags:br"),
    191: ("哥伦比亚", "circle-flags:co"),
    195: ("乌拉圭", "circle-flags:uy"),
    150: ("意大利", "circle-flags:it"),
    143: ("法国", "circle-flags:fr"),
    131: ("比利时", "circle-flags:be"),
    135: ("克罗地亚", "circle-flags:hr"),
    168: ("斯洛伐克", "circle-flags:sk"),
    247: ("黑山", "circle-flags:me"),
    120: ("美国", "circle-flags:us"),
    36: ("塞内加尔", "circle-flags:sn"),
    17: ("几内亚", "circle-flags:gn"),
    26: ("马里", "circle-flags:ml"),
    40: ("南非", "circle-flags:za"),
    117: ("苏里南", "circle-flags:sr"),
    138: ("丹麦", "circle-flags:dk"),
    139: ("英格兰", "circle-flags:gb-eng"),
    153: ("立陶宛", "circle-flags:lt"),
    145: ("德国", "circle-flags:de"),
    172: ("瑞士", "circle-flags:ch"),
    33: ("尼日利亚", "circle-flags:ng"),
    219: ("科索沃", "circle-flags:xk"),
    158: ("荷兰", "circle-flags:nl"),
    162: ("葡萄牙", "circle-flags:pt"),
    148: ("冰岛", "circle-flags:is"),
    60: ("伊拉克", "circle-flags:iq"),
    29: ("摩洛哥", "circle-flags:ma"),
    174: ("乌克兰", "circle-flags:ua"),
    109: ("法国", "circle-flags:fr"),
    101: ("比利时", "circle-flags:be"),
    102: ("波黑", "circle-flags:ba"),
    110: ("格鲁吉亚", "circle-flags:ge"),
    115: ("爱尔兰", "circle-flags:ie"),
    124: ("克罗地亚", "circle-flags:hr"),
    140: ("黑山", "circle-flags:me"),
    148: ("葡萄牙", "circle-flags:pt"),
    155: ("塞内加尔", "circle-flags:sn"),
    156: ("斯洛伐克", "circle-flags:sk"),
    159: ("西班牙", "circle-flags:es"),
    164: ("瑞典", "circle-flags:se"),
    165: ("瑞士", "circle-flags:ch"),
    173: ("美国", "circle-flags:us"),
    178: ("巴西", "circle-flags:br"),
    179: ("阿根廷", "circle-flags:ar"),
    183: ("哥伦比亚", "circle-flags:co"),
    772: ("萨尔瓦多", "circle-flags:sv"),
}

def get_pos_label(p):
    nats = getattr(p, 'natural_positions', None) or ()
    if nats:
        first = str(nats[0]).upper()
        if 'GK' in first: return 'GK'
        if 'DR' in first or 'WBR' in first: return 'DR'
        if 'DL' in first or 'WBL' in first: return 'DL'
        if 'DC' in first or 'SW' in first: return 'DC'
        if 'DM' in first: return 'DM'
        if 'MC' in first: return 'MC'
        if 'ML' in first: return 'ML'
        if 'MR' in first: return 'MR'
        if 'AML' in first: return 'AML'
        if 'AMR' in first: return 'AMR'
        if 'AMC' in first: return 'AMC'
        if 'ST' in first: return 'ST'
    pos = getattr(p, 'positions', None)
    if pos:
        if pos.gk >= 15: return 'GK'
        if pos.stc >= 15: return 'ST'
        if pos.amr >= 15: return 'AMR'
        if pos.aml >= 15: return 'AML'
        if pos.amc >= 15: return 'AMC'
        if pos.mc >= 15: return 'MC'
        if pos.dm >= 15: return 'DM'
        if pos.dr >= 15 or pos.wbr >= 15: return 'DR'
        if pos.dl >= 15 or pos.wbl >= 15: return 'DL'
        if pos.dc >= 15: return 'DC'
    return 'MC'

def extract_player_data(p, squad_number):
    raw_name = p.name or p.full_name or "Unknown"
    zh_name = ZH_NAME_MAP.get(raw_name, raw_name)
    nation_info = NATION_MAP.get(p.nation_id, ("欧洲", "circle-flags:eu"))
    pos = get_pos_label(p)

    # Attributes
    attr = p.attributes
    is_gk = (pos == 'GK')

    # Contract & Value
    raw_wage = p.contract.wage if hasattr(p, 'contract') and hasattr(p.contract, 'wage') else 1200
    wage = int(raw_wage * CURRENCY_MULTIPLIER)
    end_date = str(p.contract.end) if hasattr(p, 'contract') and hasattr(p.contract.end, 'isoformat') else "2027-06-30"
    raw_t_val = getattr(p, 'transfer_value', 100000) or 100000
    t_val = raw_t_val * CURRENCY_MULTIPLIER
    val_str = f"€{t_val / 10000:.1f}万" if t_val >= 10000 else f"€{int(t_val)}"

    return {
        "uid": p.uid,
        "number": squad_number,
        "name": raw_name,
        "name_zh": zh_name,
        "name_en": raw_name,
        "age": p.age,
        "height_cm": getattr(p, 'height_cm', 182) or 182,
        "position": pos,
        "natural_positions": [str(x) for x in (getattr(p, 'natural_positions', None) or [pos])],
        "nation": nation_info[0],
        "flag": nation_info[1],
        "market_value": val_str,
        "wage_weekly": f"€{wage:,}/周",
        "contract_until": end_date,
        "ca": getattr(p.ability, 'current', 85) if hasattr(p, 'ability') else 85,
        "pa": getattr(p.ability, 'potential', 120) if hasattr(p, 'ability') else 120,
        "left_foot": getattr(p, 'left_foot', 10) or 10,
        "right_foot": getattr(p, 'right_foot', 20) or 20,
        "attributes": {
            "physical": {
                "acceleration": getattr(attr, 'acceleration', 10),
                "pace": getattr(attr, 'pace', 10),
                "stamina": getattr(attr, 'stamina', 10),
                "strength": getattr(attr, 'strength', 10),
                "jumping_reach": getattr(attr, 'jumping_reach', 10),
                "agility": getattr(attr, 'agility', 10),
                "balance": getattr(attr, 'balance', 10),
                "natural_fitness": getattr(attr, 'natural_fitness', 10)
            },
            "technical": {
                "finishing": getattr(attr, 'finishing', 10),
                "heading": getattr(attr, 'heading', 10),
                "dribbling": getattr(attr, 'dribbling', 10),
                "passing": getattr(attr, 'passing', 10),
                "first_touch": getattr(attr, 'first_touch', 10),
                "technique": getattr(attr, 'technique', 10),
                "tackling": getattr(attr, 'tackling', 10),
                "marking": getattr(attr, 'marking', 10),
                "crossing": getattr(attr, 'crossing', 10),
                "long_shots": getattr(attr, 'long_shots', 10),
                "corners": getattr(attr, 'corners', 10),
                "free_kicks": getattr(attr, 'free_kick_taking', 10),
                "penalty_taking": getattr(attr, 'penalty_taking', 10)
            },
            "mental": {
                "composure": getattr(attr, 'composure', 10),
                "concentration": getattr(attr, 'concentration', 10),
                "decisions": getattr(attr, 'decisions', 10),
                "anticipation": getattr(attr, 'anticipation', 10),
                "vision": getattr(attr, 'vision', 10),
                "work_rate": getattr(attr, 'work_rate', 10),
                "teamwork": getattr(attr, 'teamwork', 10),
                "off_the_ball": getattr(attr, 'off_the_ball', 10),
                "bravery": getattr(attr, 'bravery', 10),
                "aggression": getattr(attr, 'aggression', 10),
                "leadership": getattr(attr, 'leadership', 10),
                "determination": getattr(attr, 'determination', 10),
                "positioning": getattr(attr, 'positioning', 10),
                "flair": getattr(attr, 'flair', 10)
            },
            "goalkeeping": {
                "reflexes": getattr(attr, 'reflexes', 1),
                "one_on_ones": getattr(attr, 'one_on_ones', 1),
                "handling": getattr(attr, 'handling', 1),
                "aerial_reach": getattr(attr, 'aerial_reach', 1),
                "command_of_area": getattr(attr, 'command_of_area', 1),
                "communication": getattr(attr, 'communication', 1),
                "kicking": getattr(attr, 'kicking', 1),
                "throwing": getattr(attr, 'throwing', 1),
                "rushing_out": getattr(attr, 'rushing_out', 1),
                "punching": getattr(attr, 'punching', 1)
            }
        }
    }

def main():
    with open(FOLLOWED_PATH, 'r', encoding='utf-8') as f:
        followed_data = json.load(f)

    saves = sorted(glob.glob(SAVE_DIR), key=lambda x: -os.path.getmtime(x))
    if not saves:
        raise FileNotFoundError(f"No save found in {SAVE_DIR}")
    latest_save = saves[0]
    tmp_save = os.path.join(tempfile.gettempdir(), f"fm_squad_copy_{os.getpid()}.fm")
    shutil.copy2(latest_save, tmp_save)

    try:
        with fmsave.open(tmp_save) as save:
            all_players = list(save.players())
            print(f"Total players in save: {len(all_players)}")

            # -1. Manchester United (club_uid = 680)
            mu_club = next((c for c in followed_data if c['id'] == 'man_utd'), None)
            if not mu_club:
                mu_club = {
                    "id": "man_utd",
                    "name": "曼彻斯特联",
                    "short_name": "曼联",
                    "code": "MUN",
                    "english_name": "Manchester United",
                    "flag": "circle-flags:gb-eng",
                    "league": "英格兰足球超级联赛 (英超)",
                    "league_badge": "英超",
                    "stadium": "老特拉福德球场",
                    "manager": "徐烨苏",
                    "is_followed": True,
                    "rank": 1,
                    "rank_desc": "2030/31 英超进行中",
                    "standing_summary": "",
                    "stats": {"played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0, "points": 0},
                    "recent_form": [],
                    "form": [],
                    "market_value": "€0.0万",
                    "dynamics": [],
                    "matches": {"completed": [], "upcoming": []},
                    "squad": [],
                    "transfers": {"in": [], "out": []},
                }
                followed_data.insert(0, mu_club)
            mu_fm = [p for p in all_players if p.club_uid == 680 and getattr(p.ability, 'current', 0) >= 80]
            mu_fm.sort(key=lambda p: getattr(p.ability, 'current', 0), reverse=True)
            print(f"First team Manchester United players: {len(mu_fm)}")
            mu_club['squad'] = [extract_player_data(p, idx + 1) for idx, p in enumerate(mu_fm[:27])]
            total_mu = sum((getattr(p, 'transfer_value', 100000) or 100000) * CURRENCY_MULTIPLIER for p in mu_fm[:27])
            mu_club['market_value'] = f"€{total_mu / 10000:.1f}万"

            # 0. Venezia FC (club_uid = 1179)
            ven_club = next((c for c in followed_data if c['id'] == 'venezia'), None)
            if ven_club:
                ven_fm = [p for p in all_players if p.club_uid == 1179 and getattr(p.ability, 'current', 0) >= 60]
                ven_fm.sort(key=lambda p: getattr(p.ability, 'current', 0), reverse=True)
                print(f"First team Venezia FC players: {len(ven_fm)}")
                ven_club['squad'] = [extract_player_data(p, idx + 1) for idx, p in enumerate(ven_fm[:26])]
                total_ven = sum((getattr(p, 'transfer_value', 100000) or 100000) * CURRENCY_MULTIPLIER for p in ven_fm[:26])
                ven_club['market_value'] = f"€{total_ven / 10000:.1f}万"

            # 1. Odra Opole (club_uid = 129566)
            odra_club = next((c for c in followed_data if c['id'] == 'odra' or c['id'] == 'odra_opole'), None)
            if odra_club:
                odra_fm = [p for p in all_players if p.club_uid == 129566 and getattr(p.ability, 'current', 0) >= 40]
                odra_fm.sort(key=lambda p: getattr(p.ability, 'current', 0), reverse=True)
                print(f"First team Odra Opole players: {len(odra_fm)}")
                odra_club['squad'] = [extract_player_data(p, idx + 1) for idx, p in enumerate(odra_fm[:26])]
                total_odra = sum((getattr(p, 'transfer_value', 100000) or 100000) * CURRENCY_MULTIPLIER for p in odra_fm[:26])
                odra_club['market_value'] = f"€{total_odra / 10000:.1f}万"

            # 2. Virton (club_uid = 292)
            virton_club = next((c for c in followed_data if c['id'] == 'virton'), None)
            if virton_club:
                virton_fm = [p for p in all_players if p.club_uid == 292]
                virton_fm.sort(key=lambda p: getattr(p.ability, 'current', 0), reverse=True)
                print(f"Virton players: {len(virton_fm)}")
                virton_club['squad'] = [extract_player_data(p, idx + 1) for idx, p in enumerate(virton_fm[:24])]
                total_virton = sum((getattr(p, 'transfer_value', 100000) or 100000) * CURRENCY_MULTIPLIER for p in virton_fm[:24])
                virton_club['market_value'] = f"€{total_virton / 10000:.1f}万"
    finally:
        if os.path.exists(tmp_save):
            os.remove(tmp_save)

    with open(FOLLOWED_PATH, 'w', encoding='utf-8') as f:
        json.dump(followed_data, f, ensure_ascii=False, indent=2)

    print("Successfully built rich squad with real FM attributes into followed_clubs.json!")

if __name__ == '__main__':
    main()

import datetime
import glob
import json
import os
import fmsave

saves = sorted(
    glob.glob(r"C:\Users\Administrator\Documents\Sports Interactive\Football Manager 2024\games\*.fm"),
    key=lambda x: -os.path.getmtime(x),
)
p = saves[0]

with fmsave.open(p) as s:
    print("=== SAVE INFO ===")
    print("game_date:", s.info.game_date)

    # 1. Check clubs & managers
    clubs = {c.uid: c for c in s.clubs()}
    team_to_club = {}
    for c in clubs.values():
        for t in getattr(c, "teams", []):
            team_to_club[t.team_id] = (c.uid, c.name)

    # Check human managers / staff for Odra (129566) and Virton (292)
    print("\n=== MANAGERS CHECK ===")
    for st in s.staff():
        if getattr(st, "club_uid", None) in (129566, 292):
            job = getattr(st, "job", None)
            if "manager" in str(job).lower() or "head_coach" in str(job).lower() or getattr(st, "is_human", False):
                print(f"  club={st.club_uid} | {getattr(st,'name','')} | job={job} | human={getattr(st,'is_human',None)}")

    # 2. Check Virton in league_tables
    virton_tids = {t.team_id for t in getattr(clubs[292], "teams", [])}
    print("\n=== VIRTON LEAGUE TABLES ===")
    for i, lt in enumerate(s.league_tables()):
        if {r.team_id for r in lt.rows} & virton_tids:
            print(f"LT[{i}] comp_id={lt.competition_id} rows={len(lt.rows)}")
            for idx, r in enumerate(lt.rows, 1):
                cid, cname = team_to_club.get(r.team_id, (None, f"team_{r.team_id}"))
                if cid == 292 or idx <= 3 or idx >= len(lt.rows) - 2:
                    print(f"  {idx:2d}. {cname} (uid={cid}) P={r.played} W={r.won} D={r.drawn} L={r.lost} GF={r.goals_for} GA={r.goals_against} Pts={r.points}")

    # 3. Extract all Odra comp=188 fixtures (Rounds 1-34)
    odra_fix = [
        f for f in s.fixtures()
        if f.competition_id == 188
        and getattr(f, "home_goals", None) is not None
        and (team_to_club.get(f.home_team_id, (None,))[0] == 129566 or team_to_club.get(f.away_team_id, (None,))[0] == 129566)
    ]
    odra_fix.sort(key=lambda x: x.date)
    print(f"\n=== ODRA COMP 188 TOTAL PLAYED: {len(odra_fix)} ===")
    for r_idx, f in enumerate(odra_fix, 1):
        hc, hn = team_to_club.get(f.home_team_id, (None, "?"))
        ac, an = team_to_club.get(f.away_team_id, (None, "?"))
        print(f"  R{r_idx:2d} | {f.date} | {hn} {f.home_goals}-{f.away_goals} {an}")

    # 4. Extract player_match_stats for Rounds 8-34
    odra_players = {pl.uid: (pl.name or pl.full_name or "", pl.uid) for pl in s.players() if getattr(pl, "club_uid", None) == 129566}
    # Map by date for matches from R8 onwards
    r8_plus_dates = {f.date for f in odra_fix[7:]}
    pms_by_date = {}
    for pms in s.player_match_stats():
        if pms.date in r8_plus_dates and pms.player_uid in odra_players:
            mins = int(getattr(pms, "minutes", 0) or 0)
            if mins > 0:
                pms_by_date.setdefault(str(pms.date), []).append({
                    "uid": pms.player_uid,
                    "name": odra_players[pms.player_uid][0],
                    "mins": mins,
                    "rating": float(getattr(pms, "rating", 0) or 0),
                    "goals": int(getattr(pms, "goals", 0) or 0),
                    "assists": int(getattr(pms, "assists", 0) or 0),
                })

    out = {
        "game_date": str(s.info.game_date),
        "fixtures": [
            {
                "round": r_idx,
                "date": str(f.date),
                "home_uid": team_to_club.get(f.home_team_id, (None,))[0],
                "home_name": team_to_club.get(f.home_team_id, (None, "?"))[1],
                "away_uid": team_to_club.get(f.away_team_id, (None,))[0],
                "away_name": team_to_club.get(f.away_team_id, (None, "?"))[1],
                "score_home": int(f.home_goals),
                "score_away": int(f.away_goals),
                "pms": sorted(pms_by_date.get(str(f.date), []), key=lambda x: (-x["mins"], -x["rating"])),
            }
            for r_idx, f in enumerate(odra_fix, 1)
        ],
    }
    with open(r"I:\fm26-virton-hub\scripts\season_end_dump.json", "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2)
    print("\n✅ Saved scripts/season_end_dump.json")

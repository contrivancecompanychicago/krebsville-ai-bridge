"""From bridge root with a disposable DB, run
PYTHONPATH="/absolute/path/to/part1/backend:$PWD" python -P check_zone0.py
"""
from fastapi.testclient import TestClient
from app.main import app as main_game
import runpy
source = runpy.run_path("app.py")
prequel, STORY = source["app"], source["STORY"]
from zone0_handoff import Handoff


def paths(scene="arrival"):
    if scene == "ending":
        yield []
    for choice in STORY[scene]["choices"]:
        for tail in paths(choice["next_scene"]):
            yield [choice["id"]] + tail


with TestClient(prequel) as bridge, TestClient(main_game) as game:
    for n, path in enumerate(paths(), 1):
        sid = bridge.post("/api/onboarding/start", json={"player_name":"Avery"}).json()["session_id"]
        handoff = Handoff(bridge, game, sid)
        try:
            handoff.enter()
        except ValueError:
            pass
        else:
            raise AssertionError("Premature entry")
        for choice in path:
            end = bridge.post("/api/onboarding/advance", json={"session_id":sid,"choice_id":choice})
            end.raise_for_status()
        if path[-1] == "refuse":
            assert handoff.enter()["status"] == "outside"
        result = handoff.enter(reconsider=path[-1]=="refuse")
        assert result == handoff.enter()
        assert result["prequel"]["stats"] == end.json()["stats"]
        p = result["player"]
        assert game.get("/api/players/"+p["player_id"]).json() == p
        assert (p["name"],p["current_zone_id"],p["credits"],p["time_tokens"]) == ("Avery",1,3480,39)
    print(n, "paths passed")

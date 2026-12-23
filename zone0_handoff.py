"""Zone 0 client for Colab or the terminal. Run the bridge on 8000 and
Part 1 on 8001. Use one Handoff per game and keep the returned player_id.

    import httpx
    with httpx.Client(base_url="http://127.0.0.1:8000") as bridge, \
         httpx.Client(base_url="http://127.0.0.1:8001") as game:
        transfer = Handoff(bridge, game, session_id)
        result = transfer.enter()

Refusal leaves the witness outside. Call enter(reconsider=True) only after
the player explicitly changes their mind. Keep result for prequel stats and
history, which are not fields in the main game's player database.
"""

from threading import Lock


def _read(response):
    response.raise_for_status()
    return response.json()


class Handoff:
    def __init__(self, bridge, game, session_id):
        self.bridge = bridge
        self.game = game
        self.session_id = session_id
        self.result = None
        self.lock = Lock()

    def enter(self, *, reconsider=False):
        with self.lock:
            if self.result is not None:
                return self.result
            session = _read(self.bridge.get(
                f"/api/onboarding/session/{self.session_id}"
            ))
            last = (session["history"] or [None])[-1]
            if session["current_scene"] != "ending" or last not in (
                "choice:accept", "choice:refuse"
            ):
                raise ValueError("Finish the dispatch decision first.")
            if last == "choice:refuse" and not reconsider:
                return {"status": "outside", "prequel": session}

            zone = _read(self.game.get("/api/zones/1"))
            if (zone["id"], zone["zone_key"], zone["status"]) != (
                1, "zone0_emergency_room_bay", "OPEN"
            ):
                raise ValueError("Emergency Room Bay is unavailable.")
            player = _read(self.game.post("/api/players", json={
                "name": session["player_name"], "current_zone_id": zone["id"]
            }))
            self.result = {
                "status": "entered", "zone": zone, "player": player,
                "prequel": session, "reconsidered": last == "choice:refuse",
            }
            return self.result

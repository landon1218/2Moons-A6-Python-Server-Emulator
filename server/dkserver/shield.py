"""The shield: the green bar above the HP bar ("Shield" in the Stats window, "PK Shield" in A11's texts).

A player's (PvP) hit meets the shield first; only what it cannot hold reaches the HP.  Monsters go straight for the HP, as in the original
(A9 DekaronServer 0x5ae170); config.json "shield_vs_monsters": true makes monsters hit the shield too.

The client works the same numbers out for itself (0x64f170), so both sides must use its formulas:
  most       ((DEF as in the Stats window, worn armour included * DEF_WEIGHTPOINT + level * LEVELWEIGHTPOINT + max HP * HP_WEIGHTPOINT) * EFFICIENCY + SHIELD_MAX_ADD) * (100 + SHIELD_MAX_MUL) %
  a second   SHIELD_RPS + SHIELD_RPS_LF * level + SHIELD_RECOVERY_ADD / 100        (pcclass.csv)
  broken     at 0 nothing comes back for 60 s
Every packet with the player's own HP has the shield next to it (0x5090003 +0xc, 0x6000007 +0x20, 0x6000100 +0x18, 0x5060006 +0xc, 0x5280004 +0x10).
Shield 0 in one of them means "just broken" to the client (0x748d50) and starts its 60 s again."""
import time

BROKEN_S = 60.0


class ShieldMixin:
    def shown_defense(self):
        """The first number of "Def" in the Stats window (0x64dad0 -> 0x63d1f0).  Less than that here and the client fills its bar up to
        its own, higher maximum, and every packet with our lower value takes a piece off again."""
        from . import items as I
        c, T = self.cls(), I.table()
        worn = sum((T.get(I.norm(it)["i"]) or {}).get("dfn", 0) for _, it in self.fit_gear())
        base = self.stat("con") * c["CON_DEFENSE_RATIO"] + self.ch["level"] * c["LEVEL_DEFENSE_RATIO"] + worn + self.mod("DEFENSE_MIN_ADD")
        return max(0, int(base * (1 + self.mod("DEFENSE_MUL") / 100.0)))

    def shield_max(self):
        c = self.cls()
        base = min(65535, self.shown_defense()) * c["DEF_WEIGHTPOINT"] + self.ch["level"] * c["LEVELWEIGHTPOINT"] + self.max_hp() * c["HP_WEIGHTPOINT"]
        return max(0, int((base * c["EFFICIENCY"] + self.mod("SHIELD_MAX_ADD")) * (1 + self.mod("SHIELD_MAX_MUL") / 100.0)))

    def shield_rate(self):
        """Points a second."""
        c = self.cls()
        return max(0.0, c["SHIELD_RPS"] + c["SHIELD_RPS_LF"] * self.ch["level"] + self.mod("SHIELD_RECOVERY_ADD") / 100.0)

    @property
    def shield(self):
        return int(self.ch.get("shield", 0))

    @shield.setter
    def shield(self, v):
        self.ch["shield"] = max(0, min(int(v), 0x7FFFFFFF))
        if self.ch["shield"]: self.ch.pop("shield_down", None)
        elif not self.ch.get("shield_down"): self.ch["shield_down"] = int(time.time())

    def shield_login(self):
        """Characters from before the shield existed start with a full one; time spent away counts."""
        ch, now = self.ch, int(time.time()); away = now - ch.get("shield_at", 0)
        if "shield_at" not in ch: ch.pop("shield_down", None); ch["shield"] = self.shield_max()
        elif not ch.get("shield_down"): ch["shield"] = int(min(self.shield_max(), self.shield + away * self.shield_rate()))
        elif now - ch["shield_down"] > BROKEN_S:
            self.shield = max(1, min(self.shield_max(), (now - ch["shield_down"] - BROKEN_S) * self.shield_rate()))
        ch["shield_at"] = now

    def shield_tick(self, now):
        last, self._shield_tick = getattr(self, "_shield_tick", now), now
        ch, top = self.ch, self.shield_max(); ch["shield_at"] = int(time.time())
        if self.dead or not top: return
        if ch.get("shield_down"):
            if time.time() - ch["shield_down"] < BROKEN_S: return
            self.shield = 1; self.send_points()                  # the client waits for this
        elif not self.shield: self.shield = 1                    # never had one
        have = getattr(self, "_shield_part", 0.0) + self.shield_rate() * max(0.0, now - last); self._shield_part = have % 1
        if self.shield != top: self.shield = max(1, min(top, self.shield + int(have)))

    def shield_heal(self, n):
        """Skills and potions; also sets up a broken one again -> points it gained."""
        a = self.shield; self.shield = min(self.shield_max(), a + max(0, int(n)))
        self.send_points(); return self.shield - a

    def shield_hit(self, dmg):
        """-> what is left of dmg for the HP"""
        if dmg <= 0: return dmg
        have = min(self.shield, self.shield_max()); self.shield = have - dmg
        if have and not self.shield: self.sys_msg("Your shield is broken. It comes back in %d seconds." % BROKEN_S)
        return max(0, dmg - have)

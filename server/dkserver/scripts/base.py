"""What every dungeon script is built on.  The commands (spawn, notice, timer ..) are methods of the running dungeon, instances.Run."""


class Script:
    KIDS = ()                                                               # the stages, each with its own events

    def __init__(self, run):
        self.run = run; self.kids = [k(run) for k in self.KIDS]

    def __getattr__(self, name): return getattr(self.run, name)

    def kid(self, n): return self.kids[n] if 0 <= n < len(self.kids) else 0

    def _nothing(self, *a): return 0

    on_create = on_map_move = on_timer = on_get_item = on_kill_monster = on_destroy_brick = on_npc_click = on_npc_answer = on_end = on_mission_fail = on_kill_pc = on_kill_pc_by = _nothing
    on_level_up = on_close_pc = on_call_event = on_use_and_delete_item = on_limit_item_end = on_suicidal_monster = on_end_pk = on_delete_status = priv_84 = priv_88 = _nothing

    def can_enter(self, *a): return 1

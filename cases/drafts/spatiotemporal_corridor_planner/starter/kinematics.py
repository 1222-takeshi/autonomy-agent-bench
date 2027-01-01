"""corridor格子上の運動制約。形のみのひな形。"""


def transition(config, state, lane, v_idx):
    """合法なら次状態dict、不可能ならNone。"""
    return {"s_idx": state["s_idx"], "lane": lane, "v_idx": v_idx, "lc_cooldown": 0}

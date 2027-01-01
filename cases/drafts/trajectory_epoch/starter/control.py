"""目標点を車体座標に変換して操舵する。"""
import math


def command(target, ego, wheelbase_m, max_steer_rad):
    dx, dy = target[0] - ego[0], target[1] - ego[1]
    c, s = math.cos(ego[2]), math.sin(ego[2])
    x, y = c*dx + s*dy, -s*dx + c*dy
    length2 = x*x + y*y
    steer = 0.0 if length2 == 0 else math.atan(2*wheelbase_m*y / length2)
    return [abs(target[3]), max(-max_steer_rad, min(max_steer_rad, steer))]

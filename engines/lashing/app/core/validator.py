import math

from .standards import (GRAVITY, INERTIA_ACCEL, ROAD_CONDITION_GAMMA1,
                       SPEED_LIMIT_GAMMA3, TRAILER_SPEC, TRAILER_TYPE_GAMMA4,
                       TRANSPORT_DISTANCE_GAMMA2, WIND_LEVEL_PRESSURE)


class EngineeringValidator:
    def __init__(self, cargo_dim, trailer_info, cargo_cog, mass_t, swl,
                 friction, trailer_type, axis_count, trailer_sub,
                 road_slope_long, road_slope_trans, wind_level,
                 road_condition, transport_distance, speed_limit,
                 axis_spacing=None, scenario="flat", wind_dir=+1):
        # 基本参数
        self.lc, self.wc, self.hc = cargo_dim
        self.tl, self.tw, self.z_surface_ground = trailer_info
        self.cog_x = cargo_cog['x_offset']
        self.cog_y = cargo_cog['y_offset']
        self.cog_z = cargo_cog['h']
        self.m_t = mass_t
        self.m_kg = mass_t * 1000
        self.swl_t = swl
        self.swl_kg = swl * 1000
        self.mu = friction
        self.trailer_type = trailer_type
        self.trailer_sub = trailer_sub
        self.axis_count = axis_count
        self.tire_per_axis = TRAILER_SPEC["tires_per_axle"][trailer_type]
        # 轴距只给三视图用，验算不读；填错就退回默认值
        default_spacing = TRAILER_SPEC["axle_spacing_default"]
        try:
            self.axis_spacing = float(axis_spacing) if axis_spacing else default_spacing
        except (TypeError, ValueError):
            self.axis_spacing = default_spacing
        if self.axis_spacing <= 0:
            self.axis_spacing = default_spacing
        self.g = GRAVITY
        # 惯性加速度按 T/APD0010—2024 的修正系数算
        self.gamma1 = ROAD_CONDITION_GAMMA1.get(road_condition, 1.0)
        self.gamma2 = TRANSPORT_DISTANCE_GAMMA2.get(transport_distance, 0.9)
        self.gamma3 = SPEED_LIMIT_GAMMA3.get(speed_limit, 1.0)
        self.gamma4 = TRAILER_TYPE_GAMMA4.get(trailer_type, 1.0)

        self.a_x = INERTIA_ACCEL["longitudinal"] * self.gamma1 * self.gamma2 * self.gamma3
        self.a_y = INERTIA_ACCEL["lateral"] * self.gamma2 * self.gamma3
        self.a_z = INERTIA_ACCEL["vertical"] * self.gamma3 * self.gamma4   # 只列在报告里

        self.Fx_inertia = self.m_kg * self.a_x
        self.Fy_inertia = self.m_kg * self.a_y
        self.Fz_inertia = self.m_kg * self.a_z         # 同上
        self.lash_points = []
        self.total_vert_bind = 0.0

        # 车板与车轮尺寸
        self.z_board_bottom = -TRAILER_SPEC["board_thickness"]
        self.tire_x_offset = -1.0
        self.tire_rect_w = TRAILER_SPEC["tire_width"]
        self.tire_rect_h = TRAILER_SPEC["tire_diameter"]
        self.inner_tire_d = 0.75

        # 道路坡度
        self.slope_long = road_slope_long / 100.0
        self.slope_trans = road_slope_trans / 100.0
        self.alpha_long = math.atan(self.slope_long)
        self.alpha_trans = math.atan(self.slope_trans)

        # 工况
        self.scenario = scenario
        self.wind_dir = wind_dir

        # 风载
        self.wind_level = wind_level
        self.wind_press = WIND_LEVEL_PRESSURE[wind_level]
        self.wind_area = self.lc * self.hc
        self.F_wind = self.wind_press * self.wind_area
        self.F_wind_signed = self.wind_dir * self.F_wind
        self.wind_h = self.hc / 2.0

    def set_lash_points(self, point_list):
        self.lash_points = point_list

    # 工况对应的纵向惯性方向
    def _inertia_x_dir(self):
        return {
            "flat":            0,
            "downhill_brake": -1,
            "uphill_accel":   +1,
            "downhill_accel": +1,
            "uphill_brake":   -1,
        }.get(self.scenario, 0)

    def validate_loading(self):
        max_x_offset = self.tl * 0.1
        max_y_offset = self.tw * 0.1
        if abs(self.cog_x) > max_x_offset or abs(self.cog_y) > max_y_offset:
            return False, (f"配载不合格：重心偏移超出限制 "
                           f"(限值: Δx = {max_x_offset:.2f} m，Δy = {max_y_offset:.2f} m)")
        return True, "配载检查通过：重心位置符合要求"

    def calc_slide_check(self):
        G = self.m_kg * self.g

        # 重力分量
        G_z = G * math.cos(self.alpha_long) * math.cos(self.alpha_trans)
        Gx_mag = G * abs(math.sin(self.alpha_long)) * math.cos(self.alpha_trans)
        Gy_signed = G * math.cos(self.alpha_long) * math.sin(self.alpha_trans)

        # 前后滑各取最不利的坡度方向
        Gx_for_front = -Gx_mag
        Gx_for_back  = +Gx_mag

        # 惯性力幅值
        Fx_mag = self.Fx_inertia
        Fy_mag = self.Fy_inertia

        # 各分项按最不利方向定符号
        Fx_inertia_front = -Fx_mag
        Fx_inertia_back  = +Fx_mag
        Fy_inertia_right = +Fy_mag
        Fy_inertia_left  = -Fy_mag

        # 风载带方向
        F_wind_signed = self.F_wind_signed

        # 逐根绑扎带分解到各方向
        bind_front = 0.0
        bind_back  = 0.0
        bind_right = 0.0
        bind_left  = 0.0
        F_down_total = 0.0
        total_h_bind = 0.0
        total_vert_bind = 0.0
        lash_detail = []

        for idx, lash in enumerate(self.lash_points):
            cx, cy, cz = lash["cargo_pt"]
            tx, ty, tz = lash["trailer_pt"]
            dx = tx - cx
            dy = ty - cy
            dz = tz - cz
            length = math.sqrt(dx**2 + dy**2 + dz**2)
            if length < 1e-6:
                continue

            T = self.swl_kg * self.g
            Fi_x = T * dx / length
            Fi_y = T * dy / length
            Fi_z = T * dz / length

            cos_h = math.sqrt(dx**2 + dy**2) / length
            cos_v = abs(dz) / length
            single_h = T * cos_h
            single_v = T * cos_v
            total_h_bind += single_h
            total_vert_bind += single_v

            # 按符号累加到对应方向
            if Fi_x > 0:
                bind_front += Fi_x
            else:
                bind_back += -Fi_x
            if Fi_y > 0:
                bind_left += Fi_y
            else:
                bind_right += -Fi_y
            if Fi_z < 0:
                F_down_total += -Fi_z

            lash_detail.append({
                "idx": idx + 1,
                "cargo": (cx, cy, cz),
                "trailer": (tx, ty, tz),
                "space_len": length,
                "horiz_coeff": cos_h,
                "vert_coeff": cos_v,
                "single_h_force": single_h,
                "single_v_force": single_v,
                "Fi_x": Fi_x,
                "Fi_y": Fi_y,
                "Fi_z": Fi_z,
                "F_down": -Fi_z if Fi_z < 0 else 0.0,
            })

        self.total_vert_bind = F_down_total

        # 下压分力算进正压力，摩擦力跟着变大
        N_total = G_z + F_down_total
        F_friction = N_total * self.mu

        # 各分项的净外力
        Fx_net_front = Fx_inertia_front + Gx_for_front   # 负值
        Fx_net_back  = Fx_inertia_back  + Gx_for_back    # 正值
        Fy_right_net = Fy_inertia_right + Gy_signed + F_wind_signed
        Fy_left_net  = Fy_inertia_left  + Gy_signed + F_wind_signed

        # 扣掉摩擦后剩下的滑移需求
        req_front = max(-Fx_net_front - F_friction, 0)
        req_back  = max( Fx_net_back  - F_friction, 0)
        req_right = max( Fy_right_net - F_friction, 0)
        req_left  = max(-Fy_left_net  - F_friction, 0)

        slide_items = []

        # 前滑
        ok_front = bind_front >= req_front
        slide_items.append({
            "name": "前滑验算（纵坡下坡制动）",
            "formula": [
                "1. 货物自重 G = m × g",
                f"   m = {self.m_kg:.2f} kg，g = {self.g} m/s²，G = {G:.2f} N",
                f"2. 道路纵坡 {self.slope_long*100:.1f}%，坡度角 α_x = arctan({self.slope_long:.3f}) = {math.degrees(self.alpha_long):.3f}°",
                f"3. 垂直坡面分量 G_z = G·cosα_x·cosα_y = {G_z:.2f} N",
                "4. 工况1（前滑，下坡制动）：坡度分力与惯性力均指向车头（-x）",
                f"   G_x = -G·sinα_x·cosα_y = {Gx_for_front:.2f} N",
                "5. 纵向惯性加速度",
                f"   a_x = 9 m/s² × γ1·γ2·γ3 = 9 × {self.gamma1} × {self.gamma2} × {self.gamma3} = {self.a_x:.3f} m/s²",
                f"   F_{{I,x}} = m × a_x = {self.m_kg:.2f} × {self.a_x:.3f} = {Fx_mag:.2f} N",
                f"6. 绑扎带竖向分力合力 F_{{b,z}} = Σ max(-F_{{i,z}}, 0) = {F_down_total:.2f} N（i = 1, 2, ..., n 为绑扎带编号）",
                f"7. 法向力 N = G_z + F_{{b,z}} = {G_z:.2f} + {F_down_total:.2f} = {N_total:.2f} N",
                f"8. 摩擦力 F_f = N × μ = {N_total:.2f} × {self.mu} = {F_friction:.2f} N",
                f"9. 纵向净外力 F_{{x,1}} = -F_{{I,x}} + G_x = -{Fx_mag:.2f} + ({Gx_for_front:.2f}) = {Fx_net_front:.2f} N",
                f"10. 滑移需求 F_{{req,1}} = max(-F_{{x,1}} - F_f, 0) = {req_front:.2f} N",
                f"11. 绑扎抗力 F_{{b,1}} = Σ max(F_{{i,x}}, 0) = {bind_front:.2f} N（仅计入拉向车尾 +x 的分力）",
                "判定条件：F_{b,1} ≥ F_{req,1}",
            ],
            "inertia": Fx_inertia_front,
            "slope_force": Gx_for_front,
            "friction": F_friction,
            "need": req_front,
            "bind": bind_front,
            "ok": ok_front,
            "desc": (f"计算结果：F_{{b,1}} = {bind_front:.2f} N "
                     f"{'≥' if ok_front else '<'} F_{{req,1}} = {req_front:.2f} N，"
                     f"判定：{'合格' if ok_front else '不合格'}")
        })

        # 后滑
        ok_back = bind_back >= req_back
        slide_items.append({
            "name": "后滑验算（纵坡上坡加速）",
            "formula": [
                "1. 货物自重 G = m × g",
                f"   m = {self.m_kg:.2f} kg，g = {self.g} m/s²，G = {G:.2f} N",
                f"2. 道路纵坡 {self.slope_long*100:.1f}%，坡度角 α_x = arctan({self.slope_long:.3f}) = {math.degrees(self.alpha_long):.3f}°",
                f"3. 垂直坡面分量 G_z = G·cosα_x·cosα_y = {G_z:.2f} N",
                "4. 工况2（后滑，上坡加速）：坡度分力与惯性力均指向车尾（+x）",
                f"   G_x = +G·sinα_x·cosα_y = {Gx_for_back:.2f} N",
                "5. 纵向惯性加速度",
                f"   a_x = 9 m/s² × γ1·γ2·γ3 = 9 × {self.gamma1} × {self.gamma2} × {self.gamma3} = {self.a_x:.3f} m/s²",
                f"   F_{{I,x}} = m × a_x = {self.m_kg:.2f} × {self.a_x:.3f} = {Fx_mag:.2f} N",
                f"6. 绑扎带竖向分力合力 F_{{b,z}} = Σ max(-F_{{i,z}}, 0) = {F_down_total:.2f} N（i = 1, 2, ..., n 为绑扎带编号）",
                f"7. 法向力 N = G_z + F_{{b,z}} = {G_z:.2f} + {F_down_total:.2f} = {N_total:.2f} N，"
                f"摩擦力 F_f = N × μ = {F_friction:.2f} N",
                f"8. 纵向净外力 F_{{x,2}} = +F_{{I,x}} + G_x = +{Fx_mag:.2f} + {Gx_for_back:.2f} = {Fx_net_back:.2f} N",
                f"9. 滑移需求 F_{{req,2}} = max(F_{{x,2}} - F_f, 0) = {req_back:.2f} N",
                f"10. 绑扎抗力 F_{{b,2}} = Σ max(-F_{{i,x}}, 0) = {bind_back:.2f} N（仅计入拉向车头 -x 的分力）",
                "判定条件：F_{b,2} ≥ F_{req,2}",
            ],
            "inertia": Fx_inertia_back,
            "slope_force": Gx_for_back,
            "friction": F_friction,
            "need": req_back,
            "bind": bind_back,
            "ok": ok_back,
            "desc": (f"计算结果：F_{{b,2}} = {bind_back:.2f} N "
                     f"{'≥' if ok_back else '<'} F_{{req,2}} = {req_back:.2f} N，"
                     f"判定：{'合格' if ok_back else '不合格'}")
        })

        # 右滑
        ok_right = bind_right >= req_right
        slide_items.append({
            "name": "右滑验算（横坡下滑+横风推力）",
            "formula": [
                "1. 货物自重 G = m × g",
                f"   m = {self.m_kg:.2f} kg，g = {self.g} m/s²，G = {G:.2f} N",
                f"2. 道路横坡 {self.slope_trans*100:.1f}%，坡度角 α_y = arctan({self.slope_trans:.3f}) = {math.degrees(self.alpha_trans):.3f}°",
                f"3. 横向坡度分力 G_y = G·sinα_y·cosα_x = {Gy_signed:.2f} N（+y 向右为正）",
                f"   垂直分量 G_z = G·cosα_x·cosα_y = {G_z:.2f} N",
                f"4. 侧向风载：风压 p = {self.wind_press} N/m²，迎风面积 A = L × H = {self.lc:.2f} × {self.hc:.2f} = {self.wind_area:.2f} m²",
                f"   F_w = p × A = {self.wind_press} × {self.wind_area:.2f} = {self.F_wind:.2f} N，"
                f"方向系数 s_w = {self.wind_dir:+d}（+1 为 +y 向右），计入净外力取 s_w·F_w = {F_wind_signed:.2f} N",
                "5. 工况3（右滑）：横向惯性向右（+y）",
                f"   a_y = 4.9 m/s² × γ2·γ3 = 4.9 × {self.gamma2} × {self.gamma3} = {self.a_y:.3f} m/s²",
                f"   F_{{I,y}} = m × a_y = {self.m_kg:.2f} × {self.a_y:.3f} = {Fy_mag:.2f} N",
                f"6. 绑扎带竖向分力合力 F_{{b,z}} = Σ max(-F_{{i,z}}, 0) = {F_down_total:.2f} N（i = 1, 2, ..., n 为绑扎带编号）",
                f"7. 法向力 N = G_z + F_{{b,z}} = {G_z:.2f} + {F_down_total:.2f} = {N_total:.2f} N，"
                f"摩擦力 F_f = N × μ = {F_friction:.2f} N",
                f"8. 横向净外力 F_{{y,3}} = F_{{I,y}} + G_y + s_w·F_w = {Fy_mag:.2f} + {Gy_signed:.2f} + {F_wind_signed:.2f} = {Fy_right_net:.2f} N",
                f"9. 滑移需求 F_{{req,3}} = max(F_{{y,3}} - F_f, 0) = {req_right:.2f} N",
                f"10. 绑扎抗力 F_{{b,3}} = Σ max(-F_{{i,y}}, 0) = {bind_right:.2f} N（仅计入拉向左侧 -y 的分力）",
                "判定条件：F_{b,3} ≥ F_{req,3}",
            ],
            "inertia": Fy_inertia_right,
            "slope_force": Gy_signed,
            "wind_force": F_wind_signed,
            "friction": F_friction,
            "need": req_right,
            "bind": bind_right,
            "ok": ok_right,
            "desc": (f"计算结果：F_{{b,3}} = {bind_right:.2f} N "
                     f"{'≥' if ok_right else '<'} F_{{req,3}} = {req_right:.2f} N，"
                     f"判定：{'合格' if ok_right else '不合格'}")
        })

        # 左滑
        ok_left = bind_left >= req_left
        slide_items.append({
            "name": "左滑验算（横坡上滑-横风抵消）",
            "formula": [
                "1. 货物自重 G = m × g",
                f"   m = {self.m_kg:.2f} kg，g = {self.g} m/s²，G = {G:.2f} N",
                f"2. 道路横坡 {self.slope_trans*100:.1f}%，坡度角 α_y = arctan({self.slope_trans:.3f}) = {math.degrees(self.alpha_trans):.3f}°",
                f"3. 横向坡度分力 G_y = G·sinα_y·cosα_x = {Gy_signed:.2f} N（+y 向右为正）",
                f"   垂直分量 G_z = G·cosα_x·cosα_y = {G_z:.2f} N",
                f"4. 侧向风载 F_w = {self.F_wind:.2f} N，方向系数 s_w = {self.wind_dir:+d}（+1 为 +y 向右），"
                f"计入净外力取 s_w·F_w = {F_wind_signed:.2f} N",
                "5. 工况4（左滑）：横向惯性向左（-y）",
                f"   a_y = 4.9 m/s² × γ2·γ3 = 4.9 × {self.gamma2} × {self.gamma3} = {self.a_y:.3f} m/s²",
                f"   F_{{I,y}} = m × a_y = {self.m_kg:.2f} × {self.a_y:.3f} = {Fy_mag:.2f} N",
                f"6. 绑扎带竖向分力合力 F_{{b,z}} = Σ max(-F_{{i,z}}, 0) = {F_down_total:.2f} N（i = 1, 2, ..., n 为绑扎带编号）",
                f"7. 法向力 N = G_z + F_{{b,z}} = {G_z:.2f} + {F_down_total:.2f} = {N_total:.2f} N，"
                f"摩擦力 F_f = N × μ = {F_friction:.2f} N",
                f"8. 横向净外力 F_{{y,4}} = -F_{{I,y}} + G_y + s_w·F_w = -{Fy_mag:.2f} + {Gy_signed:.2f} + {F_wind_signed:.2f} = {Fy_left_net:.2f} N",
                f"9. 滑移需求 F_{{req,4}} = max(-F_{{y,4}} - F_f, 0) = {req_left:.2f} N",
                f"10. 绑扎抗力 F_{{b,4}} = Σ max(F_{{i,y}}, 0) = {bind_left:.2f} N（仅计入拉向右侧 +y 的分力）",
                "判定条件：F_{b,4} ≥ F_{req,4}",
            ],
            "inertia": Fy_inertia_left,
            "slope_force": Gy_signed,
            "wind_force": F_wind_signed,
            "friction": F_friction,
            "need": req_left,
            "bind": bind_left,
            "ok": ok_left,
            "desc": (f"计算结果：F_{{b,4}} = {bind_left:.2f} N "
                     f"{'≥' if ok_left else '<'} F_{{req,4}} = {req_left:.2f} N，"
                     f"判定：{'合格' if ok_left else '不合格'}")
        })

        return {
            "slide_items": slide_items,
            "total_h_bind": total_h_bind,
            "weight": G,
            "weight_normal": G_z,
            "lash_detail": lash_detail,
        }

    def calc_turn_over_check(self):
        G = self.m_kg * self.g
        G_z = G * math.cos(self.alpha_long) * math.cos(self.alpha_trans)
        Gx_mag = G * abs(math.sin(self.alpha_long)) * math.cos(self.alpha_trans)
        Gy_signed = G * math.cos(self.alpha_long) * math.sin(self.alpha_trans)

        h_cog = self.cog_z
        x_off = self.cog_x
        y_off = self.cog_y
        half_tl = self.tl / 2
        half_tw = self.tw / 2
        F_bind_down = self.total_vert_bind
        F_wind_signed = self.F_wind_signed

        Fx_mag = self.Fx_inertia
        Fy_mag = self.Fy_inertia

        Fx_net_front = -Fx_mag - Gx_mag
        Fx_net_back  = +Fx_mag + Gx_mag
        Fy_right_over = +Fy_mag + Gy_signed
        Fy_left_over  = -Fy_mag + Gy_signed

        turn_items = []

        # 前翻
        anti_front = G_z * (half_tl - x_off) + F_bind_down * (half_tl - x_off)
        overturn_front = max(-Fx_net_front, 0) * h_cog
        ok_front = anti_front > overturn_front
        turn_items.append({
            "name": "前翻验算（含纵坡下滑+绑扎下压增抗）",
            "formula": [
                "1. 抗倾覆力臂 L_{res,1} = L/2 - Δx",
                f"   L = {self.tl:.2f} m，Δx = {x_off:.2f} m，L_{{res,1}} = {half_tl - x_off:.2f} m",
                "2. 抗倾覆力矩 M_{r,1} = (G_z + F_{b,z}) × L_{res,1}",
                f"   G_z = {G_z:.2f} N，F_{{b,z}} = {F_bind_down:.2f} N",
                f"   M_{{r,1}} = ({G_z:.2f} + {F_bind_down:.2f}) × {half_tl - x_off:.2f} = {anti_front:.2f} N·m",
                "3. 倾覆力 F_{o,1}（指向车头 -x，使货物前倾）",
                f"   F_{{I,x}} = m × a_x = {self.m_kg:.2f} × {self.a_x:.3f} = {Fx_mag:.2f} N，"
                f"G_x = G·sinα_x·cosα_y = {Gx_mag:.2f} N（车头方向，取幅值）",
                f"   F_{{o,1}} = F_{{I,x}} + G_x = {Fx_mag:.2f} + {Gx_mag:.2f} = {Fx_mag + Gx_mag:.2f} N",
                "4. 倾覆力矩 M_{o,1} = F_{o,1} × h_G",
                f"   h_G = {h_cog:.2f} m",
                f"   M_{{o,1}} = {Fx_mag + Gx_mag:.2f} × {h_cog:.2f} = {overturn_front:.2f} N·m",
                "判定条件：M_{r,1} > M_{o,1}",
            ],
            "anti_m": anti_front,
            "over_m": overturn_front,
            "ok": ok_front,
            "desc": (f"M_{{r,1}} = {anti_front:.2f} N·m "
                     f"{'>' if ok_front else '≤'} M_{{o,1}} = {overturn_front:.2f} N·m，"
                     f"判定：{'合格' if ok_front else '不合格'}")
        })

        # 后翻
        anti_back = G_z * (half_tl + x_off) + F_bind_down * (half_tl + x_off)
        overturn_back = max(Fx_net_back, 0) * h_cog
        ok_back = anti_back > overturn_back
        turn_items.append({
            "name": "后翻验算（含纵坡上坡+绑扎下压增抗）",
            "formula": [
                "1. 抗倾覆力臂 L_{res,2} = L/2 + Δx",
                f"   L = {self.tl:.2f} m，Δx = {x_off:.2f} m，L_{{res,2}} = {half_tl + x_off:.2f} m",
                "2. 抗倾覆力矩 M_{r,2} = (G_z + F_{b,z}) × L_{res,2}",
                f"   M_{{r,2}} = ({G_z:.2f} + {F_bind_down:.2f}) × {half_tl + x_off:.2f} = {anti_back:.2f} N·m",
                "3. 倾覆力 F_{o,2}（指向车尾 +x，使货物后倾）",
                f"   F_{{I,x}} = m × a_x = {Fx_mag:.2f} N，"
                f"G_x = G·sinα_x·cosα_y = {Gx_mag:.2f} N（车尾方向，取幅值）",
                f"   F_{{o,2}} = F_{{I,x}} + G_x = {Fx_mag:.2f} + {Gx_mag:.2f} = {Fx_mag + Gx_mag:.2f} N",
                "4. 倾覆力矩 M_{o,2} = F_{o,2} × h_G",
                f"   h_G = {h_cog:.2f} m，M_{{o,2}} = {Fx_mag + Gx_mag:.2f} × {h_cog:.2f} = {overturn_back:.2f} N·m",
                "判定条件：M_{r,2} > M_{o,2}",
            ],
            "anti_m": anti_back,
            "over_m": overturn_back,
            "ok": ok_back,
            "desc": (f"M_{{r,2}} = {anti_back:.2f} N·m "
                     f"{'>' if ok_back else '≤'} M_{{o,2}} = {overturn_back:.2f} N·m，"
                     f"判定：{'合格' if ok_back else '不合格'}")
        })

        # 右翻
        anti_right = G_z * (half_tw - y_off) + F_bind_down * (half_tw - y_off)
        overturn_right = (max(Fy_right_over, 0) * h_cog
                          + max(F_wind_signed, 0) * self.wind_h)
        ok_right = anti_right > overturn_right
        turn_items.append({
            "name": "右翻验算（横坡侧倾+横风倾覆+绑扎下压增抗）",
            "formula": [
                "1. 抗倾覆力臂 L_{res,3} = W/2 - Δy",
                f"   W = {self.tw:.2f} m，Δy = {y_off:.2f} m，L_{{res,3}} = {half_tw - y_off:.2f} m",
                "2. 抗倾覆力矩 M_{r,3} = (G_z + F_{b,z}) × L_{res,3}",
                f"   M_{{r,3}} = ({G_z:.2f} + {F_bind_down:.2f}) × {half_tw - y_off:.2f} = {anti_right:.2f} N·m",
                "3. 横向倾覆力 F_{o,3}（使货物向右倾覆；G_y 带方向，向右为正）",
                f"   F_{{I,y}} = m × a_y = {self.m_kg:.2f} × {self.a_y:.3f} = {Fy_mag:.2f} N，"
                f"G_y = G·sinα_y·cosα_x = {Gy_signed:.2f} N",
                f"   F_{{o,3}} = F_{{I,y}} + G_y = {Fy_mag:.2f} + {Gy_signed:.2f} = {Fy_right_over:.2f} N",
                "4. 倾覆力矩 M_{o,3} = max(F_{o,3}, 0) × h_G + max(s_w·F_w, 0) × h_w",
                f"   h_G = {h_cog:.2f} m，h_w = {self.wind_h:.2f} m，s_w·F_w = {F_wind_signed:.2f} N",
                f"   M_{{o,3}} = {overturn_right:.2f} N·m",
                "判定条件：M_{r,3} > M_{o,3}",
            ],
            "anti_m": anti_right,
            "over_m": overturn_right,
            "ok": ok_right,
            "desc": (f"M_{{r,3}} = {anti_right:.2f} N·m "
                     f"{'>' if ok_right else '≤'} M_{{o,3}} = {overturn_right:.2f} N·m，"
                     f"判定：{'合格' if ok_right else '不合格'}")
        })

        # 左翻
        anti_left = G_z * (half_tw + y_off) + F_bind_down * (half_tw + y_off)
        overturn_left = (max(-Fy_left_over, 0) * h_cog
                         + max(-F_wind_signed, 0) * self.wind_h)
        ok_left = anti_left > overturn_left
        turn_items.append({
            "name": "左翻验算（横坡内侧-横风抵消+绑扎下压增抗）",
            "formula": [
                "1. 抗倾覆力臂 L_{res,4} = W/2 + Δy",
                f"   W = {self.tw:.2f} m，Δy = {y_off:.2f} m，L_{{res,4}} = {half_tw + y_off:.2f} m",
                "2. 抗倾覆力矩 M_{r,4} = (G_z + F_{b,z}) × L_{res,4}",
                f"   M_{{r,4}} = ({G_z:.2f} + {F_bind_down:.2f}) × {half_tw + y_off:.2f} = {anti_left:.2f} N·m",
                "3. 横向倾覆力 F_{o,4}（使货物向左倾覆；G_y 向右为正，起抵抗作用）",
                f"   F_{{I,y}} = m × a_y = {Fy_mag:.2f} N，G_y = G·sinα_y·cosα_x = {Gy_signed:.2f} N",
                f"   F_{{o,4}} = F_{{I,y}} - G_y = {Fy_mag:.2f} - ({Gy_signed:.2f}) = {Fy_mag - Gy_signed:.2f} N",
                "4. 倾覆力矩 M_{o,4} = max(F_{o,4}, 0) × h_G + max(-s_w·F_w, 0) × h_w",
                f"   h_G = {h_cog:.2f} m，h_w = {self.wind_h:.2f} m，s_w·F_w = {F_wind_signed:.2f} N",
                f"   M_{{o,4}} = {overturn_left:.2f} N·m",
                "判定条件：M_{r,4} > M_{o,4}",
            ],
            "anti_m": anti_left,
            "over_m": overturn_left,
            "ok": ok_left,
            "desc": (f"M_{{r,4}} = {anti_left:.2f} N·m "
                     f"{'>' if ok_left else '≤'} M_{{o,4}} = {overturn_left:.2f} N·m，"
                     f"判定：{'合格' if ok_left else '不合格'}")
        })

        return turn_items

    def get_all_check_result(self):
        slide = self.calc_slide_check()
        slide_list = slide["slide_items"]
        total_h_bind = slide["total_h_bind"]
        G = slide["weight"]
        G_z = slide["weight_normal"]
        lash_detail = slide["lash_detail"]
        turn_list = self.calc_turn_over_check()

        safe = (all(i["ok"] for i in slide_list)
                and all(i["ok"] for i in turn_list))

        suggest = []
        idx = 1
        if not safe:
            slide_ok = all(i["ok"] for i in slide_list)
            turn_ok = all(i["ok"] for i in turn_list)
            if not slide_ok:
                suggest.append(f"{idx}.滑移风险不满足：增加绑扎带数量、选用高摩擦衬垫、"
                               f"提高绑带SWL额定载荷；")
                idx += 1
            if not turn_ok:
                suggest.append(f"{idx}.倾覆风险不满足：降低货物重心高度、减小重心偏移、"
                               f"增加斜向下绑扎提升下压抗倾覆；")
                idx += 1
            suggest.append(f"{idx}.对称布置多根斜向绑扎带，增大绑扎垂直分力，"
                           f"同步提升防滑与抗倾覆能力；")
            idx += 1
            suggest.append(f"{idx}.当前运输环境：纵坡{self.slope_long*100:.1f}%、"
                           f"横坡{self.slope_trans*100:.1f}%、{self.wind_level}，"
                           f"坡度风力越大风险越高。")

        return {
            "G": G,
            "G_vert": G_z,
            "slide_list": slide_list,
            "turn_list": turn_list,
            "total_h_bind": total_h_bind,
            "lash_detail": lash_detail,
            "total_vert_bind": self.total_vert_bind,
            "wind_info": {"level": self.wind_level,
                          "force": self.F_wind,
                          "force_signed": self.F_wind_signed,
                          "press": self.wind_press,
                          "dir": self.wind_dir},
            "gamma_info": {
                "gamma1": self.gamma1,
                "gamma2": self.gamma2,
                "gamma3": self.gamma3,
                "gamma4": self.gamma4,
                "a_x": self.a_x,
                "a_y": self.a_y,
                "a_z": self.a_z,
                "Fx_inertia": self.Fx_inertia,
                "Fy_inertia": self.Fy_inertia,
            },
            "safe": safe,
            "suggest": suggest,
        }

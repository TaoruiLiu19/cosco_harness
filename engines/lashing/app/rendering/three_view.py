import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from ..core.standards import TRAILER_SPEC
plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 8


def _hide_axis(ax):
    """隐藏坐标轴边框、刻度线与标签。"""
    ax.tick_params(length=0, labelleft=False, labelbottom=False,
                   labelright=False, labeltop=False)
    for s in ax.spines.values():
        s.set_visible(False)


def draw_three_view(validator, save_path="three_view.png", dpi=150):
        tl, tw = validator.tl, validator.tw
        board_bottom_z = -TRAILER_SPEC["board_thickness"]
        cog_x, cog_y, cog_z = validator.cog_x, validator.cog_y, validator.cog_z

        n_ax = validator.axis_count
        # 轴距直接用用户输入，不做截断
        d_sp = validator.axis_spacing
        span = (n_ax - 1) * d_sp
        half = span / 2
        c_rear = tl / 2 - half - 0.8
        c_min = -tl / 2 + half + 0.8
        if c_rear < c_min:
            c_rear = (c_rear + c_min) / 2
        axle_x_list = [c_rear + (i - (n_ax - 1) / 2) * d_sp for i in range(n_ax)]

        cx1, cx2 = -validator.lc / 2 + cog_x, validator.lc / 2 + cog_x
        cy1, cy2 = -validator.wc / 2 + cog_y, validator.wc / 2 + cog_y
        cargo_z_top = validator.hc
        tx1, tx2 = -tl / 2, tl / 2
        ty1, ty2 = -tw / 2, tw / 2

        x_margin = max(tl, validator.lc) * 0.08
        y_margin = max(tw, validator.wc) * 0.25

        ground_z = -validator.z_surface_ground
        # 轮径固定按规格里的真实直径画。车板离地高度小于轮径时，侧视图里
        # 轮胎会压过车板线，这是投影叠加，不用把轮子缩小。
        wheel_r = TRAILER_SPEC["tire_diameter"] / 2
        inner_r = max(wheel_r * 0.55, 0.15)
        axle_z = ground_z + wheel_r
        z_min = ground_z - 1.2
        z_max = cargo_z_top + 0.7

        x_lim = (tx1 - x_margin, tx2 + x_margin)
        y_lim = (ty1 - y_margin, ty2 + y_margin)
        z_lim = (z_min, z_max)
        xr = x_lim[1] - x_lim[0]
        yr = y_lim[1] - y_lim[0]
        zr = z_lim[1] - z_lim[0]

        ML, MR, MT, MB = 0.37, 0.9, 0.3, 0.6
        GAP_H, GAP_V = 0.4, 0.65
        S = min((14.5 - ML - MR - GAP_H) / (xr + yr),
                (10.5 - MT - MB - GAP_V) / (zr + yr))
        figw = ML + xr * S + GAP_H + yr * S + MR
        figh = MT + zr * S + GAP_V + yr * S + MB
        fig = plt.figure(figsize=(figw, figh))

        fx0 = ML / figw
        fy_main = (MB + GAP_V + yr * S) / figh
        fw_main = xr * S / figw
        fh_main = zr * S / figh
        fx_left = (ML + xr * S + GAP_H) / figw
        fw_left = yr * S / figw
        fy_top = MB / figh
        fh_top = yr * S / figh

        validator._layout = {
            "ML": ML, "MR": MR, "MT": MT, "MB": MB,
            "GAP_H": GAP_H, "GAP_V": GAP_V,
            "S": S, "figw": figw, "figh": figh,
            "xr": xr, "yr": yr, "zr": zr,
            "x_lim": x_lim, "y_lim": y_lim, "z_lim": z_lim,
            "fx0": fx0, "fy_main": fy_main,
            "fw_main": fw_main, "fh_main": fh_main,
            "fx_left": fx_left, "fw_left": fw_left,
            "fy_top": fy_top, "fh_top": fh_top,
            "z_min": z_min, "z_max": z_max,
        }

        lw_scale = min(max(S / 0.5, 0.8), 1.35)
        fs_scale = min(max(S / 0.5, 0.75), 1.25)

        def _mm(v):
            return f"{v * 1000:.0f}"

        def _dim_h(ax, x1, x2, y, label, y_ext1=None, y_ext2=None, fs=None):
            fs = fs or 9 * fs_scale
            a = 0.14
            yy1 = y - 0.35 if y_ext1 is None else y_ext1
            yy2 = y - 0.35 if y_ext2 is None else y_ext2
            ax.plot([x1, x1], [yy1, y], color="blue", lw=0.8, zorder=6)
            ax.plot([x2, x2], [yy2, y], color="blue", lw=0.8, zorder=6)
            ax.plot([x1, x2], [y, y], color="blue", lw=0.8, zorder=6)
            ax.add_patch(plt.matplotlib.patches.Polygon(
                [[x1, y], [x1 + a, y - a * 0.35], [x1 + a, y + a * 0.35]],
                closed=True, facecolor="blue", edgecolor="blue", zorder=6))
            ax.add_patch(plt.matplotlib.patches.Polygon(
                [[x2, y], [x2 - a, y - a * 0.35], [x2 - a, y + a * 0.35]],
                closed=True, facecolor="blue", edgecolor="blue", zorder=6))
            ax.text((x1 + x2) / 2, y + 0.04, label, ha="center", va="bottom",
                    color="blue", fontsize=fs, zorder=6)

        def _dim_v(ax, x, y1, y2, label, x_ext1=None, x_ext2=None, fs=None):
            fs = fs or 9 * fs_scale
            a = 0.14
            xx1 = x - 0.35 if x_ext1 is None else x_ext1
            xx2 = x - 0.35 if x_ext2 is None else x_ext2
            ax.plot([xx1, x], [y1, y1], color="blue", lw=0.8, zorder=6)
            ax.plot([xx2, x], [y2, y2], color="blue", lw=0.8, zorder=6)
            ax.plot([x, x], [y1, y2], color="blue", lw=0.8, zorder=6)
            ax.add_patch(plt.matplotlib.patches.Polygon(
                [[x, y1], [x - a * 0.35, y1 + a], [x + a * 0.35, y1 + a]],
                closed=True, facecolor="blue", edgecolor="blue", zorder=6))
            ax.add_patch(plt.matplotlib.patches.Polygon(
                [[x, y2], [x - a * 0.35, y2 - a], [x + a * 0.35, y2 - a]],
                closed=True, facecolor="blue", edgecolor="blue", zorder=6))
            ax.text(x + 0.06, (y1 + y2) / 2, label, ha="left", va="center",
                    color="blue", fontsize=fs, rotation=90, zorder=6)

        ax_main = fig.add_axes([fx0, fy_main, fw_main, fh_main])
        ax_left = fig.add_axes([fx_left, fy_main, fw_left, fh_main])
        ax_top = fig.add_axes([fx0, fy_top, fw_main, fh_top])
        for ax in (ax_main, ax_left, ax_top):
            _hide_axis(ax)
            ax.set_axisbelow(True)
            ax.grid(False)
            ax.patch.set_visible(False)

        ax_main.set_xlim(*x_lim)
        ax_main.set_ylim(*z_lim)
        ax_left.set_xlim(*y_lim)
        ax_left.set_ylim(*z_lim)
        ax_top.set_xlim(*x_lim)
        ax_top.set_ylim(*y_lim)

        # 图框、刻度和投影引线
        outer_bbox = [0.025, 0.045, 0.955, 0.915]
        ax_outer = fig.add_axes(outer_bbox)
        ax_outer.set_xlim(0, 1)
        ax_outer.set_ylim(0, 1)
        ax_outer.set_xticks([])
        ax_outer.set_yticks([])
        ax_outer.patch.set_visible(False)
        ax_outer.set_zorder(-100)
        for sp in ax_outer.spines.values():
            sp.set_visible(True)
            sp.set_linewidth(1.4)
            sp.set_color("black")

        outer_left = outer_bbox[0]
        outer_top = outer_bbox[1] + outer_bbox[3]

        def data_x_to_figx(v):
            return fx0 + (v - x_lim[0]) / xr * fw_main

        def data_y_to_figx_left(v):
            return fx_left + (v - y_lim[0]) / yr * fw_left

        def data_z_to_figy(v):
            return fy_main + (v - z_lim[0]) / zr * fh_main

        def data_y_to_figy_top(v):
            return fy_top + (v - y_lim[0]) / yr * fh_top

        def tick_left(fig_y, label, color="#111"):
            fig.add_artist(Line2D(
                [outer_left, outer_left + 0.006], [fig_y, fig_y],
                transform=fig.transFigure, color=color, lw=0.8, zorder=50))
            fig.text(outer_left - 0.003, fig_y, label,
                     ha='right', va='center', fontsize=7, color=color, zorder=50)

        def tick_top(fig_x, label, color="#111", fontsize=7):
            fig.add_artist(Line2D(
                [fig_x, fig_x], [outer_top, outer_top - 0.005],
                transform=fig.transFigure, color=color, lw=0.8, zorder=50))
            fig.text(fig_x, outer_top - 0.005, label,
                     ha='left', va='bottom', fontsize=fontsize, color=color,
                     rotation=45, rotation_mode='anchor', zorder=50)

        step_mm = 1000

        v = math.ceil(z_lim[0] * 1000 / step_mm) * step_mm
        while v / 1000.0 <= z_lim[1] + 1e-6:
            fy = data_z_to_figy(v / 1000.0)
            if fy_main - 1e-6 <= fy <= fy_main + fh_main + 1e-6:
                lbl = "0" if v == 0 else f"{v:+d}"
                tick_left(fy, lbl, color="#111")
            v += step_mm

        v = math.ceil(y_lim[0] * 1000 / step_mm) * step_mm
        while v / 1000.0 <= y_lim[1] + 1e-6:
            fy = data_y_to_figy_top(v / 1000.0)
            if fy_top - 1e-6 <= fy <= fy_top + fh_top + 1e-6:
                lbl = "0" if v == 0 else f"{v:+d}"
                tick_left(fy, lbl, color="#0d5fa8")
            v += step_mm

        v = math.ceil(cx1 * 1000 / step_mm) * step_mm
        while v / 1000.0 <= cx2 + 1e-6:
            fxx = data_x_to_figx(v / 1000.0)
            if fx0 - 1e-6 <= fxx <= fx0 + fw_main + 1e-6:
                lbl = "0" if v == 0 else f"{v:+d}"
                tick_top(fxx, lbl, color="#111", fontsize=7)
            v += step_mm

        v = math.ceil(cy1 * 1000 / step_mm) * step_mm
        while v / 1000.0 <= cy2 + 1e-6:
            fxx = data_y_to_figx_left(v / 1000.0)
            if fx_left - 1e-6 <= fxx <= fx_left + fw_left + 1e-6:
                lbl = "0" if v == 0 else f"{v:+d}"
                tick_top(fxx, lbl, color="#0d5fa8", fontsize=6.5)
            v += step_mm

        def _on_tick(val_mm, step=step_mm, tol=1.0):
            return abs(val_mm - round(val_mm / step) * step) < tol

        def _project(px_fig, py_fig, x_mm=None, y_mm=None,
                     color="#c04040", z_val_mm=None, top_val_mm=None,
                     left_val_mm=None, top_rot=0):
            if left_val_mm is not None:
                fig.add_artist(Line2D(
                    [outer_left, px_fig], [py_fig, py_fig],
                    transform=fig.transFigure, color=color, lw=0.5,
                    ls=(0, (1, 3)), alpha=0.7, zorder=-5))
                if not _on_tick(left_val_mm):
                    fig.text(outer_left + 0.004, py_fig, f"{left_val_mm:+.0f}",
                             ha='left', va='center', fontsize=6.5, color=color,
                             bbox=dict(boxstyle="round,pad=0.08", fc="white",
                                       ec="none", alpha=0.8), zorder=60)
            if top_val_mm is not None:
                fig.add_artist(Line2D(
                    [px_fig, px_fig], [outer_top, py_fig],
                    transform=fig.transFigure, color=color, lw=0.5,
                    ls=(0, (1, 3)), alpha=0.7, zorder=-5))
                if not _on_tick(top_val_mm):
                    if top_rot == 45:
                        fig.text(px_fig, outer_top - 0.025,
                                 f"{top_val_mm:+.0f}",
                                 ha='left', va='bottom', fontsize=6,
                                 color=color, rotation=45,
                                 rotation_mode='anchor',
                                 bbox=dict(boxstyle="round,pad=0.08",
                                           fc="white", ec="none",
                                           alpha=0.8), zorder=60)
                    else:
                        fig.text(px_fig, outer_top - 0.035,
                                 f"{top_val_mm:+.0f}",
                                 ha='center', va='top', fontsize=6.5,
                                 color=color,
                                 bbox=dict(boxstyle="round,pad=0.08",
                                           fc="white", ec="none",
                                           alpha=0.8), zorder=60)

        # 主视图
        ax_main.plot([tx1, tx2], [0, 0], "k-", lw=2.2 * lw_scale, zorder=4)
        ax_main.plot([tx1, tx2], [board_bottom_z, board_bottom_z],
                     "k-", lw=1.0 * lw_scale, zorder=4)
        ax_main.plot([tx1, tx1], [board_bottom_z, 0], "k-",
                     lw=1.0 * lw_scale, zorder=4)
        ax_main.plot([tx2, tx2], [board_bottom_z, 0], "k-",
                     lw=1.0 * lw_scale, zorder=4)
        ax_main.plot([tx1, tx2], [axle_z, axle_z], color="black", lw=0.5,
                     linestyle="-.", zorder=3)
        ax_main.plot([x_lim[0], x_lim[1]], [ground_z, ground_z], "k--",
                     lw=0.6 * lw_scale, zorder=3)
        for x in axle_x_list:
            ax_main.plot([x, x], [board_bottom_z, axle_z], "k-",
                         lw=0.8 * lw_scale, zorder=4)
            ax_main.add_patch(plt.matplotlib.patches.Circle(
                (x, axle_z), wheel_r, fill=False, ec="black",
                lw=1.3 * lw_scale, zorder=4))
            ax_main.add_patch(plt.matplotlib.patches.Circle(
                (x, axle_z), inner_r, fill=False, ec="black",
                lw=0.9 * lw_scale, zorder=4))
            ax_main.add_patch(plt.matplotlib.patches.Circle(
                (x, axle_z), inner_r * 0.35, fill=False, ec="black",
                lw=0.7 * lw_scale, zorder=4))
        ax_main.plot([cx1, cx2, cx2, cx1, cx1],
                     [0, 0, cargo_z_top, cargo_z_top, 0],
                     "c-", lw=1.8 * lw_scale, zorder=5)
        ax_main.scatter(cog_x, cog_z, marker="*", color="black",
                        s=130 * fs_scale, zorder=11)
        ax_main.scatter(0, 0, marker="o", color="green", s=40, zorder=12)

        pxc_g = fx0 + (cog_x - x_lim[0]) / xr * fw_main
        pyc_g = fy_main + (cog_z - z_lim[0]) / zr * fh_main
        _project(pxc_g, pyc_g, left_val_mm=cog_z * 1000,
                 top_val_mm=cog_x * 1000, color="#555")

        for idx, lp in enumerate(validator.lash_points):
            cx_pt, cy_pt, cz_pt = lp["cargo_pt"]
            tx_pt, ty_pt, tz_pt = lp["trailer_pt"]
            ax_main.plot([cx_pt, tx_pt], [cz_pt, tz_pt], "r-",
                         lw=1.6 * lw_scale, zorder=8)
            ax_main.scatter(cx_pt, cz_pt, c="red", s=28, zorder=9)
            ax_main.scatter(tx_pt, tz_pt, c="black", s=28, zorder=9)
            pxc = fx0 + (cx_pt - x_lim[0]) / xr * fw_main
            pyc = fy_main + (cz_pt - z_lim[0]) / zr * fh_main
            _project(pxc, pyc, left_val_mm=cz_pt * 1000,
                     top_val_mm=cx_pt * 1000, color="#c04040")
            pxt = fx0 + (tx_pt - x_lim[0]) / xr * fw_main
            pyt = fy_main + (tz_pt - z_lim[0]) / zr * fh_main
            _project(pxt, pyt, left_val_mm=tz_pt * 1000,
                     top_val_mm=tx_pt * 1000, color="#333")

        if n_ax >= 2:
            _dim_h(ax_main, axle_x_list[0], axle_x_list[1], ground_z - 0.48,
                   _mm(d_sp), y_ext1=ground_z, y_ext2=ground_z)
        _dim_h(ax_main, tx1, tx2, ground_z - 0.9, _mm(tl),
               y_ext1=0, y_ext2=0)
        _dim_v(ax_main, tx2 + 0.9, ground_z, 0, _mm(validator.z_surface_ground),
               x_ext1=tx2, x_ext2=tx2)
        _dim_v(ax_main, cx1 - 0.8, 0, cargo_z_top, _mm(validator.hc),
               x_ext1=cx1, x_ext2=cx1)
        _dim_h(ax_main, cx1, cx2, cargo_z_top + 0.35, _mm(validator.lc),
               y_ext1=0, y_ext2=0)

        # 左视图
        ax_left.plot([ty1, ty2], [0, 0], "k-", lw=2.2 * lw_scale, zorder=4)
        ax_left.plot([ty1, ty2], [board_bottom_z, board_bottom_z],
                     "k-", lw=1.0 * lw_scale, zorder=4)
        ax_left.plot([ty1, ty1], [board_bottom_z, 0], "k-",
                     lw=1.0 * lw_scale, zorder=4)
        ax_left.plot([ty2, ty2], [board_bottom_z, 0], "k-",
                     lw=1.0 * lw_scale, zorder=4)
        ax_left.plot([y_lim[0], y_lim[1]], [ground_z, ground_z], "k--",
                     lw=0.6 * lw_scale, zorder=3)

        tire_count_map = {"单纵列": 4, "2纵列": 8, "3纵列": 12, "4纵列": 16}
        tire_total = tire_count_map.get(validator.trailer_sub, 4)
        tire_h = 2 * wheel_r
        pairs_per_side = tire_total // 4
        N = 2 * pairs_per_side

        # 轮胎两两一组：放得下就留半个轮宽，放不下就收窄间隙、必要时压轮宽。
        # 组间距不小于组内间隙，图上才看得出分组。
        usable_w = ty2 - ty1
        std_tire_w = validator.tire_rect_w        # 标准轮宽（0.2 m）
        min_gap = 0.03                            # 紧凑工况的最小间隙
        wide_gap = 0.5 * std_tire_w               # 半个轮宽
        gw_wide = 2 * std_tire_w + wide_gap
        space_wide = (usable_w - N * gw_wide) / max(N - 1, 1)

        if N * gw_wide <= usable_w and space_wide >= wide_gap:
            pair_gap = wide_gap
            tire_w = std_tire_w
        else:
            pair_gap = min_gap
            max_w = (usable_w / N - pair_gap) / 2
            tire_w = min(std_tire_w, max(max_w, 0.05))

        gw = 2 * tire_w + pair_gap
        space_between = (usable_w - N * gw) / max(N - 1, 1)
        group_xs = [ty1 + i * (gw + space_between) for i in range(N)]
        for gx in group_xs:
            ax_left.plot([gx + gw / 2, gx + gw / 2],
                         [board_bottom_z, axle_z],
                         "k-", lw=0.8 * lw_scale, zorder=4)
        rounding = tire_w * 0.2
        for side_x0 in group_xs:
            for j in range(2):
                tx = side_x0 + j * (tire_w + pair_gap)
                ax_left.add_patch(plt.matplotlib.patches.FancyBboxPatch(
                    (tx, ground_z), tire_w, tire_h,
                    boxstyle=f"round,pad=0,rounding_size={rounding}",
                    facecolor="white", edgecolor="black",
                    lw=1.0 * lw_scale, zorder=4))
                ax_left.plot([tx + tire_w / 2, tx + tire_w / 2],
                             [ground_z + tire_h * 0.15,
                              ground_z + tire_h * 0.85],
                             "k-", lw=0.5 * lw_scale, zorder=4)
        ax_left.plot([cy1, cy2, cy2, cy1, cy1],
                     [0, 0, cargo_z_top, cargo_z_top, 0],
                     "c-", lw=1.8 * lw_scale, zorder=5)
        ax_left.scatter(cog_y, cog_z, marker="*", color="black",
                        s=130 * fs_scale, zorder=11)
        ax_left.scatter(0, 0, marker="o", color="green", s=40, zorder=12)

        pxc_g = fx_left + (cog_y - y_lim[0]) / yr * fw_left
        pyc_g = fy_main + (cog_z - z_lim[0]) / zr * fh_main
        _project(pxc_g, pyc_g, left_val_mm=cog_z * 1000,
                 top_val_mm=cog_y * 1000, color="#555", top_rot=45)

        for idx, lp in enumerate(validator.lash_points):
            cx_pt, cy_pt, cz_pt = lp["cargo_pt"]
            tx_pt, ty_pt, tz_pt = lp["trailer_pt"]
            ax_left.plot([cy_pt, ty_pt], [cz_pt, tz_pt], "r-",
                         lw=1.6 * lw_scale, zorder=8)
            ax_left.scatter(cy_pt, cz_pt, c="red", s=28, zorder=9)
            ax_left.scatter(ty_pt, tz_pt, c="black", s=28, zorder=9)
            pxc = fx_left + (cy_pt - y_lim[0]) / yr * fw_left
            pyc = fy_main + (cz_pt - z_lim[0]) / zr * fh_main
            _project(pxc, pyc, left_val_mm=cz_pt * 1000,
                     top_val_mm=cy_pt * 1000, color="#c04040", top_rot=45)
            pxt = fx_left + (ty_pt - y_lim[0]) / yr * fw_left
            pyt = fy_main + (tz_pt - z_lim[0]) / zr * fh_main
            _project(pxt, pyt, left_val_mm=tz_pt * 1000,
                     top_val_mm=ty_pt * 1000, color="#333", top_rot=45)

        _dim_h(ax_left, ty1, ty2, ground_z - 0.55, _mm(tw),
               y_ext1=ground_z, y_ext2=ground_z)

        # 俯视图
        ax_top.plot([tx1, tx2, tx2, tx1, tx1], [ty1, ty1, ty2, ty2, ty1],
                    "k-", lw=2.2 * lw_scale, zorder=4)
        ax_top.plot([0, 0], [ty1, ty2], color="black", lw=0.5,
                    linestyle="-.", zorder=3)
        ax_top.plot([tx1, tx2], [0, 0], color="black", lw=0.5,
                    linestyle="-.", zorder=3)
        ax_top.plot([cx1, cx2, cx2, cx1, cx1], [cy1, cy1, cy2, cy2, cy1],
                    "c-", lw=1.8 * lw_scale, zorder=5)
        ax_top.scatter(cog_x, cog_y, marker="*", color="black",
                       s=130 * fs_scale, zorder=11)
        ax_top.scatter(0, 0, marker="o", color="green", s=40, zorder=12)

        pxc_g = fx0 + (cog_x - x_lim[0]) / xr * fw_main
        pyc_g = fy_top + (cog_y - y_lim[0]) / yr * fh_top
        _project(pxc_g, pyc_g, top_val_mm=cog_x * 1000,
                 left_val_mm=cog_y * 1000, color="#555")

        for idx, lp in enumerate(validator.lash_points):
            cx_pt, cy_pt, cz_pt = lp["cargo_pt"]
            tx_pt, ty_pt, tz_pt = lp["trailer_pt"]
            ax_top.plot([cx_pt, tx_pt], [cy_pt, ty_pt], "r-",
                        lw=1.6 * lw_scale, zorder=8)
            ax_top.scatter(cx_pt, cy_pt, c="red", s=28, zorder=9)
            ax_top.scatter(tx_pt, ty_pt, c="black", s=28, zorder=9)
            pxc = fx0 + (cx_pt - x_lim[0]) / xr * fw_main
            pyc = fy_top + (cy_pt - y_lim[0]) / yr * fh_top
            _project(pxc, pyc, top_val_mm=cx_pt * 1000,
                     left_val_mm=cy_pt * 1000, color="#c04040")
            pxt = fx0 + (tx_pt - x_lim[0]) / xr * fw_main
            pyt = fy_top + (ty_pt - y_lim[0]) / yr * fh_top
            _project(pxt, pyt, top_val_mm=tx_pt * 1000,
                     left_val_mm=ty_pt * 1000, color="#333")

        # 图例
        ax_legend = fig.add_axes([fx_left, 0.03, fw_left, 0.34])
        ax_legend.axis("off")
        _legend_handles = [
            plt.Line2D([], [], color="black", lw=2.2, label="挂车车板/车架"),
            plt.Line2D([], [], color="cyan", lw=2, label="货物"),
            plt.Line2D([], [], color="red", lw=1.6, label="绑扎带"),
            plt.Line2D([], [], color="black", lw=1.2, marker="o", ls="",
                       markerfacecolor="white", markeredgecolor="black",
                       label="车轮"),
            plt.Line2D([], [], color="black", marker="*", ms=12, ls="",
                       label="货物重心 ★"),
            plt.Line2D([], [], color="green", marker="o", ms=6, ls="",
                       markerfacecolor="green", markeredgecolor="green",
                       label="原点 (车板中心)"),
            plt.Line2D([], [], color="red", marker="o", ms=6, ls="",
                       markerfacecolor="red", markeredgecolor="red",
                       label="货物端绑扎点（红）"),
            plt.Line2D([], [], color="black", marker="o", ms=6, ls="",
                       markerfacecolor="black", markeredgecolor="black",
                       label="车上绑扎点（黑）"),
            plt.Line2D([], [], color="blue", lw=1.2, label="尺寸标注线"),
        ]
        ax_legend.legend(handles=_legend_handles, loc="center", frameon=False,
                         fontsize=8.5 * fs_scale, handlelength=2.0,
                         borderaxespad=0.4,
                         title="图例    单位：mm", title_fontsize=9.5 * fs_scale)

        plt.savefig(save_path, dpi=dpi)
        plt.close()
        return save_path
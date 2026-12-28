"""Headless HAILPVS project to InputBundle adapter. Does not import Qt."""
import math
from app.core.datamodel import (ArcCorner, CargoParams, FullTrailerParams, InputBundle,
    PolygonObstacle, RightAngleCorner, RoadParams, TractorParams, TrailerParams)
from app.model.project import OBSTACLE_ADAPTER, vehicle_selection, road_selection
from config import (FULL_TRAILER_TYPE, TRAILER_TYPES, TRACTOR_SWING_EXIT_FACTOR,
    HYDRAULIC_AXLE_DEFAULT_STEER_DEG, VERT_SCENARIO, HIGHWAY_GRADES, ROAD_TYPES)

def build_bundle(data):
    m=dict(data)
    coupling, platform=vehicle_selection(m)
    median,widen=road_selection(m)
    hydraulic=platform=="液压"
    full=not hydraulic and coupling=="全挂"
    kind="液压轴线挂车" if hydraulic else FULL_TRAILER_TYPE if full else TRAILER_TYPES[0]
    road_type=m.get("road_type",ROAD_TYPES[0])
    arc=road_type=="圆弧弯道"
    grade=m.get("highway_grade","三级公路")
    direction=m.get("turn_direction","右转")
    trajectory=m.get("trajectory_mode","auto")
    clearance=m.get("vertical_clearance_mode","unknown")
    for value,choices,title in [(road_type,ROAD_TYPES,"弯道类型"),(grade,HIGHWAY_GRADES,"公路等级"),
        (direction,("左转","右转"),"转弯方向"),(trajectory,("auto","center"),"走线方式"),
        (clearance,("unknown","open","obstacle"),"顶部净空情况")]:
        if value not in choices:raise ValueError("无法识别"+title)
    old=m.get("drawing_dimensions")
    if isinstance(old,dict):
        for key in ("length","width","drawbar_length"):
            if old.get(key) is not None:m["tr_"+key]=old[key]
    else:old={}
    if "tr_drawing_height" not in m and str(m.get("tr_height")) in ("0","0.0","3.815"):
        m["tr_height"]=""
    if str(m.get("tr_drawbar_length")) in ("0","0.0"):m["tr_drawbar_length"]=""
    columns={"双纵列":2,"两纵列":2,"二纵列":2,"三纵列":3,"四纵列":4}
    defaults=dict(t_column_count=columns.get(m.get("column_type"),1),tr_wheel_columns=1,
        tr_fifth_wheel_pos=0,t_axle_steer_deg=HYDRAULIC_AXLE_DEFAULT_STEER_DEG,
        hard_shoulder_w=0,left_edgeline_w=0,curve_widening_w=0,max_speed_kmh=10,right_corner_radius=0)
    def num(k,optional=False):
        value=m.get(k,defaults.get(k))
        if value is None or str(value).strip()=="":
            if optional:return None
            raise ValueError("请填写 "+k)
        try:
            x=float(value)
            if math.isfinite(x):return x
        except (TypeError,ValueError):pass
        raise ValueError(k+" 请输入有效数字")
    def opt(k):return num(k,True)
    def size(k,default,active=True):
        try:
            val=opt(k)
            if val is None:return default
            if .1<=val<=100:return val
            raise ValueError(k+" 应在 0.1 到 100 之间")
        except ValueError:
            if active:raise
            return default
    try:draw_h=float(m.get("tr_drawing_height",old.get("height",3.815)))
    except (TypeError,ValueError):draw_h=3.815
    cg=opt("combined_cg_height")
    cargo=CargoParams(length=num("c_length"),width=num("c_width"),height=num("c_height"),
        cg_height=0.0 if cg is not None else opt("c_cg_height") or 0.0,
        is_overhang=num("c_width")>num("t_width") or num("c_length")>num("t_length"),
        cargo_bearing=m.get("pad","干燥的木板"))
    locked=[]
    if hydraulic and str(m.get("t_locked_axles","")).strip():
        try:locked=[int(p) for p in str(m["t_locked_axles"]).replace("，",",").replace("、",",").split(",")]
        except ValueError:raise ValueError("锁止轴须填写轴号，多个轴用逗号分隔。") from None
    axles,spacing=opt("t_axle_count"),opt("t_axle_spacing")
    front=opt("t_front_axle_count") if full else None
    mechanical_semi=not hydraulic and not full
    trailer=TrailerParams(trailer_type=kind,coupling_type="鹅颈" if coupling=="半挂" else "连接杆",
        column_type="单纵列",length=num("t_length"),width=num("t_width"),deck_height=num("t_deck_height"),
        axle_count=axles if axles is not None else (2 if hydraulic else 1),
        front_axle_count=front if front is not None else 1,column_count=num("t_column_count"),
        axle_spacing=spacing if spacing is not None else 1.5,track_width=num("t_track_width"),
        tire_width=opt("t_tire_width") if hydraulic else None,tire_diameter=opt("t_tire_diameter") if hydraulic else None,
        tire_center_span=opt("t_tire_center_span") if hydraulic else None,
        kingpin_to_axle=opt("t_kingpin_to_axle") if mechanical_semi else None,
        kingpin_setback=(opt("t_kingpin_setback") or 0.) if mechanical_semi else 0.,
        steering_type="全轮强制转向",axle_max_steering_angle_deg=num("t_axle_steer_deg") if hydraulic else HYDRAULIC_AXLE_DEFAULT_STEER_DEG,
        front_overhang=(opt("t_front_overhang") or 0.) if hydraulic else 0.,
        rear_overhang=(opt("t_rear_overhang") or 0.) if hydraulic else 0.,locked_axles=locked)
    over=opt("tr_rear_overhang") if mechanical_semi else None
    tractor=TractorParams(axle_count=opt("tr_axle_count"),wheel_columns=num("tr_wheel_columns"),
        wheelbase=1. if hydraulic else num("tr_wheelbase"),
        max_steering_angle_deg=45. if hydraulic else num("tr_max_steering_angle_deg"),
        width=size("tr_width",2.5,False) if hydraulic and (arc or not TRACTOR_SWING_EXIT_FACTOR) else num("tr_width"),
        length=num("tr_length") if full or over is not None else size("tr_length",6.982,hydraulic),
        rear_overhang=over,height=size("tr_height",0.),drawing_height=draw_h if .1<=draw_h<=100 else 3.815,
        drawbar_length=num("tr_drawbar_length") if full else size("tr_drawbar_length",2.,hydraulic),
        track_width=None if hydraulic else opt("tr_track_width"),
        fifth_wheel_pos=num("tr_fifth_wheel_pos") if mechanical_semi else 0.)
    road=dict(road_type=road_type,highway_grade=grade,superelevation=opt("superelevation"),
        vertical_clearance_mode=clearance,vertical_clearance=num("vertical_clearance") if clearance=="obstacle" else None,
        obstacles=OBSTACLE_ADAPTER.validate_python(m.get("road_obstacles",[])),
        cad_boundary=PolygonObstacle.model_validate(m["cad_boundary"]) if m.get("cad_boundary") is not None else None)
    if clearance=="obstacle":
        if m.get("clearance_structure_type") not in VERT_SCENARIO:raise ValueError("请选择顶部障碍类型")
        road["clearance_structure_type"]=m["clearance_structure_type"]
    if arc:
        road.update(median_type=median,opposing_lane_w=opt("opposing_lane_w") if median=="划线" else None,
            hard_shoulder_w=num("hard_shoulder_w"),left_edgeline_w=num("left_edgeline_w"),
            has_curve_widening=widen,curve_widening_w=num("curve_widening_w") if widen else 0.,
            arc=ArcCorner(outer_radius=num("arc_outer_radius"),lane_width=num("arc_lane_width"),trajectory_mode=trajectory))
    else:
        left={k:opt("right_"+k) for k in ("W_section","W_lturn")} if direction=="左转" else {}
        road["right_angle"]=RightAngleCorner(trajectory_mode=trajectory,entry_width=num("right_entry_width"),
            exit_width=num("right_exit_width"),corner_radius=num("right_corner_radius"),
            intersection_angle_deg=90.0,turn_direction=direction,**left)
    return InputBundle(cargo=cargo,trailer=trailer,tractor=tractor,road=RoadParams(**road),
        full_trailer=FullTrailerParams(**{k:num("ft_"+k) for k in FullTrailerParams.model_fields}) if full else None,
        max_speed_kmh=num("max_speed_kmh"),combined_cg_height=cg)

"""Regression-only translation of the handoff's curved chair family into declarative tools."""

import argparse
import json
from pathlib import Path
import math
import shutil

from views3d.artifacts import export
from views3d.jobs import JobStore, read, put
from views3d.schema import FitOptions, Geometry, Observations, Policy, Scene

FIXTURES = Path(__file__).with_name("fixtures")

# Same limits and weak stabilizing priors as the handoff's third fitting attempt.
BOUNDS = {
    "seat_depth": (505,390,650,80), "seat_height": (440,330,540,75), "arm_width": (55,35,85,20),
    "leg_depth": (50,30,80,20), "arm_rear_z": (620,500,745,70), "arm_peak_z": (670,550,815,75),
    "crown_y": (160,70,270,55), "front_turn_z": (490,380,640,75), "front_offset": (30,0,85,30),
    "arm_thickness": (35,22,60,14), "rear_foot_offset": (28,-90,75,30), "rear_lean": (44,5,105,35),
    "back_bottom": (635,515,745,65), "back_height": (195,120,280,60), "back_width": (565,470,620,35),
    "back_thickness": (27,17,45,10), "seat_thickness": (28,18,45,10), "rail_height": (60,35,95,25),
    "curve_dip": (15,-20,55,25),
}

DERIVED = {
    "half": "outer_width/2", "inner": "half-arm_width", "back_top": "back_bottom+back_height",
    "rear": "-seat_depth/2+10", "end": "seat_depth/2+front_offset",
    "span": "crown_y-rear", "gap": "end-crown_y",
    "foot_inner": "end-leg_depth", "mid_leg_y": "end-leg_depth/2",
    "rear_seat": "-seat_depth/2+8",
    "post_depth": "max(43,leg_depth)", "post_top": "min(back_top-22,max(arm_rear_z+22,back_bottom+0.42*back_height))",
    "board_width": "max(back_width,2*inner+2)",
    "seat_bottom": "seat_height-seat_thickness", "rail_bottom": "seat_height-rail_height",
    "rail_width": "arm_width-8", "gusset_width": "min(33,rail_width)", "gusset_bottom": "rail_bottom-65",
    "plank_width": "(2*inner-1.4)/3",
}


def posterior(z):
    return f"-seat_depth/2-rear_foot_offset*(1-min(({z})/seat_height,1))-rear_lean*max(0,({z})-seat_height)/max(1,back_top-seat_height)"


def bounds(initial, lower, upper, sigma=None):
    return dict(initial=initial,lower=lower,upper=upper,prior_sigma=sigma)


def chain(x, pieces):
    return [{"kind":kind,"points":[[x,y,z] for y,z in points]} for kind,points in pieces]


def polygon(points):
    return [{"kind":"line","points":[a,b]} for a,b in zip(points,points[1:]+points[:1])]


def fixture():
    ref = read(FIXTURES/"reference-observations.json")
    nodes, components, features = {},{},{}
    derived = DERIVED | {"rear_foot_y":posterior("0"),"rear_back_bottom":posterior("back_bottom"),
                         "rear_back_top":posterior("back_top"),"rear_post_top":posterior("post_top"),
                         "rear_at_seat":posterior("seat_height")}
    derived.update({"post_foot_front":"rear_foot_y+post_depth/2","post_seat_front":"rear_at_seat+post_depth/2",
                    "post_rail_front":"post_foot_front+(post_seat_front-post_foot_front)*rail_bottom/seat_height",
                    "post_gusset_front":"post_foot_front+(post_seat_front-post_foot_front)*gusset_bottom/seat_height"})
    lower_outer = [("bezier",[("rear","arm_rear_z"),("rear+0.4*span","arm_rear_z-curve_dip"),
                               ("crown_y-0.35*span","arm_peak_z"),("crown_y","arm_peak_z")]),
                   ("bezier",[("crown_y","arm_peak_z"),("crown_y+0.56*gap","arm_peak_z"),
                               ("end","front_turn_z+0.42*(arm_peak_z-front_turn_z)"),("end","front_turn_z")]),
                   ("line",[("end","front_turn_z"),("end",0)])]
    underside = [("bezier",[("rear","arm_rear_z-arm_thickness"),("rear+0.4*span","arm_rear_z-curve_dip-arm_thickness"),
                             ("crown_y-0.35*span","arm_peak_z-arm_thickness"),("crown_y","arm_peak_z-arm_thickness")]),
                 ("bezier",[("crown_y","arm_peak_z-arm_thickness"),("crown_y+0.54*(gap-leg_depth)","arm_peak_z-arm_thickness"),
                             ("foot_inner","front_turn_z+0.38*(arm_peak_z-arm_thickness-front_turn_z)"),
                             ("foot_inner","front_turn_z")]),
                 ("line",[("foot_inner","front_turn_z"),("foot_inner",0)])]

    def extrusion(name,x,profile,width,closed=False):
        nodes[name+"_profile"] = {"op":"profile","segments":profile if closed else polygon([[x,y,z] for y,z in profile])}
        nodes[name] = {"op":"extrude","profile":name+"_profile","vector":[width,0,0]}
        return name

    def cut(name,left,right):
        nodes[name] = {"op":"subtract","left":left,"right":right}
        return name

    def box(name,origin,size):
        nodes[name] = {"op":"box","origin":origin,"size":size}
        components[name] = name

    back = [("rear_back_bottom","back_bottom"),("rear_back_bottom-back_thickness","back_bottom"),
            ("rear_back_top-back_thickness","back_top"),("rear_back_top","back_top")]
    components["Backrest"] = extrusion("Backrest","-board_width/2",back,"board_width")
    for side,x,sign in [("Left","-half","-"),("Right","inner","")]:
        arm_name = side+"Arm"
        outer_x = sign+"half"
        inside_x = sign+"inner"
        profile = lower_outer + [("line",[("end",0),("foot_inner",0)])]
        profile += [(kind,list(reversed(points))) for kind,points in reversed(underside)]
        profile += [("line",[("rear","arm_rear_z-arm_thickness"),("rear","arm_rear_z")])]
        components[arm_name] = extrusion(arm_name,x,chain(x,profile),"arm_width",True)
        post_front = [("post_foot_front",0),("post_seat_front","seat_height"),
                      ("rear","arm_rear_z-arm_thickness"),("rear","arm_rear_z"),
                      ("rear_post_top+post_depth/2","post_top")]
        post = post_front + [(y+"-post_depth",z) for y,z in reversed(post_front)]
        raw = extrusion(side+"PostRaw",x,post,"arm_width")
        trimmed = cut(side+"BoardNotch",raw,"Backrest")
        post_name = side+"RearPost"
        components[post_name] = cut(post_name,trimmed,arm_name)
        rail_x = "-half+4" if side=="Left" else "inner"
        raw = extrusion(side+"RailRaw",rail_x,[("post_rail_front","rail_bottom"),("foot_inner","rail_bottom"),
                        ("foot_inner","seat_height"),("post_seat_front","seat_height")],"rail_width")
        trimmed = cut(side+"RailFrontTrim",raw,arm_name)
        rail = side+"SideRail"
        components[rail] = cut(rail,trimmed,post_name)
        gusset_x = "-half+8" if side=="Left" else "half-8-gusset_width"
        gusset = extrusion(side+"GussetRaw",gusset_x,[("post_gusset_front","gusset_bottom"),
                             ("post_rail_front","rail_bottom"),("post_rail_front+105","rail_bottom")],"gusset_width")
        components[side+"RearGusset"] = cut(side+"RearGusset",gusset,post_name)
        mid_x = f"{sign}(half-arm_width/2)"
        for name, component, point in [
            ("back_top","Backrest",[f"{sign}back_width/2","rear_back_top","back_top"]),
            ("back_bottom","Backrest",[f"{sign}back_width/2","rear_back_bottom","back_bottom"]),
            ("frame_front",rail,[f"{sign}(half-4)","mid_leg_y","seat_height"]),
            ("seat_rear","SeatBoard1" if side=="Left" else "SeatBoard3",[inside_x,"rear_seat","seat_height"]),
            ("front_foot",arm_name,[mid_x,"mid_leg_y",0]),
            ("front_foot_outer",arm_name,[outer_x,"end",0]),
            ("front_foot_inner",arm_name,[outer_x,"foot_inner",0]),
            ("rear_foot",post_name,[mid_x,"rear_foot_y",0]),
        ]:
            features[f"{name}_{side.lower()}"] = {"component":component,"point":point}
        for edge,cx,path in [("outer",outer_x,lower_outer),("inner",inside_x,lower_outer),("underside",outer_x,underside)]:
            features[f"arm_{edge}_{side.lower()}"] = {"component":arm_name,"curve":chain(cx,path)}

    for name,y in [("FrontApron","mid_leg_y-40"),("RearApron","rear_seat")]:
        box(name,["-inner",y,"rail_bottom"],["2*inner",40,"rail_height-seat_thickness"])
    for i in range(3):
        box(f"SeatBoard{i+1}",[f"-inner+{i}*(plank_width+0.7)","rear_seat","seat_bottom"],
            ["plank_width","mid_leg_y-rear_seat","seat_thickness"])

    geometry = Geometry.model_validate(dict(
        parameters={key:bounds(initial,lo,hi,sigma/3) for key,(initial,lo,hi,sigma) in BOUNDS.items()}
                   | {"outer_width":bounds(600,600,600)}, derived=derived,
        scale={"kind":"assumed","parameter":"outer_width","note":"Assumed 600 mm outer arm width"},
        frame="X in width, Y forward, Z up. The profile centers and floor fix the gauge.",
        nodes=nodes,components=components,features=features,
        constraints=[dict(expression=expr,weight=.5) for expr in [
            "arm_rear_z-arm_peak_z+15","front_turn_z+arm_thickness+35-arm_peak_z",
            "crown_y+leg_depth+20-end","seat_height+70-arm_rear_z","arm_rear_z-back_bottom-30"]],
        assumptions=["Mirrored chairs with continuous arm/front leg profiles and coplanar feet.",
                     "Rear stand and seat rails simplified. No structural assessment."]))

    def pose_at(px,focal,elevation):
        right,up = (px[0]-647)/focal,(472-px[1])/focal
        ray_y = math.cos(elevation)+up*math.sin(elevation)
        ray_z = -math.sin(elevation)+up*math.cos(elevation)
        return right*(440-1750)/ray_z,ray_y*(440-1750)/ray_z

    instances = []
    scene_parameters = {"focal":bounds(1100,650,2200,175),"height":bounds(1750,1050,2700,175),
                        "elevation":bounds(.70,.40,1.02,.1),"roll":bounds(0,-.15,.15,.04)}
    starts = [dict(focal=1450,elevation=.79),dict(focal=900,elevation=.59)]
    for name,px,yaw in [("NW",(390,350),-2.35),("NE",(805,350),2.35),("SW",(380,635),-.8),("SE",(900,635),.8)]:
        initial_x,initial_y = pose_at(px,1100,.70)
        x,y,a = f"{name}_x",f"{name}_y",f"{name}_yaw"
        scene_parameters.update({x:bounds(initial_x,-2300,2200),y:bounds(initial_y,-500,4500),a:bounds(yaw,-3.3,3.3,.4/1.5)})
        for start in starts:
            start[x],start[y] = pose_at(px,start["focal"],start["elevation"])
        instances.append({"id":name,"image":"img1","pose":{"translation":[x,y,0],"angles":[0,0,a]},
                          "roi":ref["crop_bounds_xyxy"][name]})
    scene = Scene.model_validate(dict(
        cameras={"img1":dict(projection="perspective",position=[0,0,"height"],focal="focal",
                              elevation="elevation",roll="roll")},
        instances=instances,parameters=scene_parameters,starts=starts,
        assumptions=["One camera above the floor, no camera XY or yaw freedom, planar instances, centered principal point."]))
    items = []
    for row in ref["landmarks"]:
        key,side = row["feature"][:-1],row["feature"][-1]
        feature = key+("_left" if side=="-" else "_right")
        items.append(dict(image="img1",instance=row["instance"],component=features[feature]["component"],feature=feature,
                          kind="point",pixels=[row["used_pixel"]],confidence=row["weight"],source="manual",note=row["method"]))
    for row in ref["traces"]:
        side = "left" if row["side"] < 0 else "right"
        feature = f"arm_{row['edge']}_{side}"
        items.append(dict(image="img1",instance=row["instance"],component=features[feature]["component"],feature=feature,
                          kind="curve",pixels=row["pixels"],confidence=row["weight"],source="manual"))
    return geometry,scene,Observations(items=items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    target = parser.parse_args().output.resolve()
    target.mkdir(parents=True,exist_ok=True)
    photo = target/"four-armchairs.webp"
    shutil.copyfile(FIXTURES/photo.name,photo)
    store = JobStore(target/"jobs",target)
    job = store.create([str(photo)],"repeated","Deterministic translated armchair regression (manual observations)",
                       Policy(max_attempts=1,timeout=900))["job"]
    geometry,scene,observations = fixture()
    store.configure(job,geometry=geometry,scene=scene,observations=observations)
    store.start(job,FitOptions(starts=3,evaluations=240))
    result = store.wait(job)
    paths = export(store,job,evidence_only=True)
    fit = result["history"][-1]
    measured = fit.get("fit_rmse_px",{})
    passed = (fit["valid"] and fit["solid_count"]==14 and measured.get("point",1000)<=18 and measured.get("curve",1000)<=11)
    put(target/"regression-result.json",{"passed":passed,"result":result,"evidence":paths})
    print(json.dumps({"passed":passed, "attempt":fit, "evidence":paths},indent=2))
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    main()

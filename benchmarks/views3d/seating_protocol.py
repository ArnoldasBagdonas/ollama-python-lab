"""Photo-only measurements for the continuous-arm seating authoring family."""

import base64
from collections import defaultdict
import json
import math
from pathlib import Path
import time

from views3d.contract import dispatch
from views3d.jobs import put, read
from views3d.schema import Geometry, Observations, Scene
from refine_seating import calibrate_boxes, consistent_labels, gate_by_projection, inward_scene


REGIONS = ("far_image_left","far_image_right","near_image_left","near_image_right")
COORDINATE = {"type":"integer","minimum":0,"maximum":1000}


def vector(size):
    return {"type":"array","items":COORDINATE,"minItems":size,"maxItems":size}


PHOTO_REGIONS = {"type":"object","properties":{
    **{name:vector(4) for name in REGIONS},"visible_design":{"type":"string"},
},"required":[*REGIONS,"visible_design"]}

POINTS = ("back_top","back_bottom","frame_front","seat_rear","front_foot_outer","front_foot_inner","rear_foot")
CURVES = ("arm_outer","arm_inner","arm_underside")
FEATURES = {f"{name}_{side}":vector(2) for name in POINTS for side in ("left","right")} | {
    f"{name}_{side}":{"type":"array","items":vector(2),"minItems":2,"maxItems":7}
    for name in CURVES for side in ("left","right")
}
CHAIR_MEASUREMENTS = {"type":"object","additionalProperties":False,"properties":FEATURES}


def bounded_query(provider, deadline, seed, prompt, tool, schema, description, pictures, tokens):
    remaining = deadline-time.monotonic()
    if remaining <= 1:
        raise TimeoutError("Run reached the wall-clock limit before the vision call")
    return provider.query(prompt,tool,schema,description,pictures,max_tokens=tokens,
                          timeout=min(provider.request_timeout,remaining),seed=seed)


def pixel(value,extent):
    if type(value) is not int or not 0<=value<=1000:
        raise ValueError("Normalized image coordinates must be integer thousandths from 0 to 1000")
    return round(value*(extent-1)/1000)


def region_box(value, size, offset=(0,0)):
    left,top,right,bottom = value
    width,height = size
    x,y = offset
    box = [x+pixel(left,width),y+pixel(top,height),x+pixel(right,width)+1,y+pixel(bottom,height)+1]
    if box[2]-box[0]<32 or box[3]-box[1]<32:
        raise ValueError("A chair rectangle is too small or inverted")
    return box


def target_pair(boxes):
    far_left,far_right,near_left,near_right = boxes
    midline = sum(box[0]+box[2] for box in (near_left,near_right))/4
    return (far_left[0]+far_left[2]<2*midline<far_right[0]+far_right[2]
            and all(a[2]-a[0]>=.40*(b[2]-b[0]) for a,b in zip(boxes[:2],boxes[2:]))
            and len(set(map(tuple,boxes)))==len(REGIONS))


def locate_chairs(store, job, provider, deadline, seed, prompt, pictures, size):
    task = (prompt+"\nOnly locate the four chairs surrounding the central table. Return one bounding rectangle for "
            "each named position in the image. Include visible back, seat, arms and feet in its own box. Skip background "
            "chairs. Use normalized integer thousandths of the entire supplied image including any margins. Each array "
            "is [left,top,right,bottom] with 0 at the left/top and 1000 at the right/bottom. Briefly describe the shared "
            "design, including which curves run into the supports, the back angle, and visible board seams.")
    last_error = None
    usable_near = None
    for _ in range(2):
        try:
            answer = bounded_query(provider,deadline,seed,task,"record_photo_regions",PHOTO_REGIONS,
                                   "Return four normalized bounds and the visible shared chair design.",pictures,650)
            boxes = [region_box(answer[name],size) for name in REGIONS]
            if not isinstance(answer["visible_design"],str):
                raise ValueError("Describe only the visible shared design")
            if not target_pair(boxes):
                usable_near = boxes[2:],answer
                raise ValueError("The two far boxes appear to be small background chairs or on the same side of the table")
            return boxes,answer
        except (ValueError,TypeError,KeyError) as exc:
            last_error = exc
            task += f"\nCorrect the previous invalid response. {exc}"
    if usable_near:
        near,answer = usable_near
        width,height = size
        near_top = round(sum(box[1] for box in near)/2)
        near_height = sum(box[3]-box[1] for box in near)/2
        band_top = max(0,round(near_top-.63*near_height))
        band_bottom = min(height,round(near_top+.58*near_height))
        band = dispatch(store,"crop_image",{"job":job,"image":"img1","box":[0,band_top,width,band_bottom]})
        provider.event({"event":"region_recovery_crop","result":band})
        cropped = base64.b64encode(Path(band["view"]).read_bytes()).decode()
        schema = {"type":"object","properties":{name:vector(4) for name in REGIONS[:2]},"required":list(REGIONS[:2])}
        recovered = bounded_query(provider,deadline,seed,
            "Locate only the two wooden armchairs directly behind the round wooden table, one on its left and one on "
            "its right. Ignore chairs further back and the partial chairs in front of the table. Include their back boards, "
            "seats, arms and visible feet. Report [left,top,right,bottom] in integer thousandths of this crop.",
            "record_far_photo_regions",schema,"Return the two chairs directly behind the table.",[cropped],400)
        far = [region_box(recovered[name],(width,band_bottom-band_top),(0,band_top)) for name in REGIONS[:2]]
        if target_pair(far+near):
            answer["far_crop_recovery"] = recovered
            return far+near,answer
    raise ValueError("The vision route did not return four usable chair rectangles") from last_error


def crop_measurements(store, job, provider, deadline, seed, instance, *, priority=()):
    left,top,right,bottom = instance["roi"]
    crop = dispatch(store,"crop_image",{"job":job,"image":"img1","box":instance["roi"]})
    picture = base64.b64encode(Path(crop["view"]).read_bytes()).decode()
    instructions = (
        f"Measure only the target curved wooden armchair identified as {instance['id'].replace('_',' ')}. "
        "Its back is on the outside of the seating group and its front faces the table. Exclude the table and other chairs. "
        "Return only confidently visible points and arm profile traces; omit unknown or occluded features. "
        "Left and right are the chair occupant’s left and right when seated, even when seen from behind. "
        "Coordinates are normalized crop thousandths [x,y], [0,0] at top left and [1000,1000] at bottom right. "
        "Report at most eight points and two visible traces. For a trace, use three or four ordered points on the wood edge. "
        "Outer and inner are the outer and inner top edges of one arm. The underside is the lower outer edge. "
        "For frame_front and seat_rear use the visible side of the seat frame. Do not guess missing feet.")
    schema = CHAIR_MEASUREMENTS
    if priority:
        instructions += ("\nIndependently recheck these features because the preceding fit disagreed: "
                         +", ".join(priority)+". Omit occluded or ambiguous features.")
        schema = {**CHAIR_MEASUREMENTS,"properties":{name:FEATURES[name] for name in priority}}
    provider.event({"event":"tool_result","name":"crop_image","instance":instance["id"],"result":crop})
    try:
        reply = bounded_query(provider,deadline,seed,instructions,"record_seating_measurements",schema,
                              "Measure visible chair landmarks and curved arm profile traces in crop thousandths.",
                              [picture],260 if priority else 520)
    except ValueError as exc:
        provider.event({"event":"crop_tool_retry","instance":instance["id"],"error":str(exc)})
        reply = bounded_query(provider,deadline,seed,instructions+" Call the named tool with the measurement object.",
                              "record_seating_measurements",schema,"Return only the requested measurements.",
                              [picture],420 if priority else 850)
    if not isinstance(reply,dict):
        raise ValueError("Expected an object with visible chair measurements")
    measurements = {}
    for name,value in reply.items():
        if name not in FEATURES or not isinstance(value,list):
            continue
        is_curve = name.startswith("arm_")
        points = value if is_curve else [value]
        if is_curve and not 2<=len(points)<=7:
            continue
        try:
            samples = [[left+pixel(x,right-left),top+pixel(y,bottom-top)] for x,y in points]
        except (ValueError,TypeError):
            continue
        if is_curve and len(set(map(tuple,samples)))<2:
            continue
        measurements[name] = {"kind":"curve" if is_curve else "point","pixels":samples}
    return measurements


def observation_set(geometry, measurements):
    return Observations(items=[
        {"image":"img1","instance":instance,"component":geometry.features[name].component,
         "feature":name,"confidence":.65,"source":"vision_model",**value}
        for instance,features in measurements.items() for name,value in features.items()
    ])


def measure_worst_views(store, job, directory, provider, deadline, seed, seeds, prior, feedback, attempt):
    fixed = directory/"attempts"/f"{attempt:03}"/"fixed_metrics.json"
    bad = defaultdict(list)
    if fixed.exists():
        for residual in read(fixed)["residuals"]:
            bad[residual["instance"]].append((residual.get("rmse_px",100),residual["feature"]))
    selected = sorted(seeds,key=lambda item:max(bad[item["id"]],default=(0,"")),reverse=True)[:1]
    provider.event({"event":"iteration_review","attempt":attempt,"cad_valid":feedback.get("cad_valid"),
                    "fixed_score":feedback.get("score"),"remeasure":[item["id"] for item in selected]})
    revised = {key:dict(value) for key,value in prior.items()}
    for instance in selected:
        name = instance["id"]
        priority = [feature for _,feature in sorted(bad[name],reverse=True)[:4]]
        try:
            updated = crop_measurements(store,job,provider,deadline,seed+attempt+1,instance,priority=priority)
        except (ValueError,TypeError,KeyError,RuntimeError,TimeoutError) as exc:
            provider.event({"event":"crop_tool_error","attempt":attempt,"instance":name,"error":str(exc)})
            continue
        if updated:
            for key in priority:
                revised.setdefault(name,{}).pop(key,None)
            revised.setdefault(name,{}).update(updated)
    return revised


def seating_attempt(args, data, store, job, frozen, main, vision, pictures, size, prompt, deadline, seed, ask):
    started = time.monotonic()
    boxes, photo_findings = locate_chairs(store,job,vision,deadline,seed,prompt,pictures,size)
    centers = [((a+c)/2,(b+d)/2) for a,b,c,d in boxes]
    center_x,center_y = (sum(axis)/len(centers) for axis in zip(*centers))
    # The supplied photo shows the chairs facing into the group. Their azimuths
    # start from that layout and the fitted poses remain free to move.
    seeds = [{"id":name,"roi":box,"yaw":math.atan2(x-center_x,(y-center_y)/.65),"description":"Facing toward table"}
             for name,box,(x,y) in zip(REGIONS,boxes,centers)]
    scene_args = {"job":job,"scale_mm":600,"instances":seeds}
    scene = dispatch(store,"seed_scene",scene_args)
    main.event({"event":"tool_result","name":"seed_scene","args":scene_args,"result":scene})
    measurements = {}
    for instance in seeds:
        try:
            measurements[instance["id"]] = crop_measurements(store,job,vision,deadline,seed,instance)
        except (ValueError,TypeError,KeyError,RuntimeError) as exc:
            vision.event({"event":"crop_tool_error","instance":instance["id"],"error":str(exc)})
    data["vision_seconds"] = time.monotonic()-started
    data["vision_model"] = vision.model
    put(frozen/"photo_regions.json",photo_findings)
    put(frozen/"crop_observations.json",measurements)
    points = sum(len(items) for items in measurements.values())
    data["visual_measurements"] = {key:len(items) for key,items in measurements.items()}
    if points<8 or sum(bool(items) for items in measurements.values())<2:
        raise ValueError(f"Only {points} usable crop measurements across the visible chairs")

    hints = ("Use define_seating_frame to fit a connected wooden chair with arms that curve into the front legs. "
             "Estimate all ratios from this photo and its structured observations. Use width_mm=600 and assumed scale. "
             "depth is the overall front-to-rear depth divided by width; seat_height is ground to seat divided by width. "
             "frame_width is the timber side width divided by overall width. arm_above_seat runs from seat to the rear arm mount, "
             "back_above_arm from rear arm mount to the top of the back board. arm_rise is the height gained to the arm crown. "
             "arm_turn_fraction measures the crown position from rear toward front. back_rake is rearward displacement from seat "
             "height to top of back. back_panel_fraction is the board height divided by total height above seat. "
             "Return estimates and use the visible board seams for seat_boards.\nVisual findings: "+json.dumps(photo_findings)+
             "\nMeasurements in original pixels: "+json.dumps(measurements))
    _,configured = ask(store,job,main,"define_seating_frame",prompt,hints,[] if main is not vision else pictures,deadline,seed)
    geometry = Geometry.model_validate(read(frozen/"revisions"/configured["revision"]))
    original_scene = Scene.model_validate(read(frozen/"revisions"/scene["revision"]))
    calibrated = calibrate_boxes(geometry,inward_scene(original_scene),size)
    store.set(job,"scene",calibrated)
    for attempt in range(args.attempts):
        if deadline-time.monotonic()<=1:
            raise TimeoutError("Run reached the wall-clock limit before the next fit")
        observations = observation_set(geometry,measurements)
        observations,labels = consistent_labels(geometry,calibrated,observations,size)
        observations,gates = gate_by_projection(geometry,calibrated,observations,size)
        put(frozen/f"measurement_review_{attempt:03}.json",{"label_review":labels,"projection_gates":gates})
        revision = dispatch(store,"set_observations",{"job":job,"observations":observations.model_dump(mode="json")})
        main.event({"event":"tool_result","name":"set_observations","result":revision,"attempt":attempt})
        result = dispatch(store,"fit_geometry",{"job":job,"options":{"starts":3,"evaluations":155,"seed":seed+attempt}})
        main.event({"event":"tool_result","name":"fit_geometry","result":result})
        while (state := store.status(job))["active"] and time.monotonic()<deadline:
            time.sleep(.5)
        if state["active"]:
            store.cancel(job)
            state = store.wait(job)
        main.event({"event":"tool_result","name":"job_status","result":state})
        if state["stop_reason"] or attempt+1==args.attempts:
            break
        started = time.monotonic()
        measurements = measure_worst_views(store,job,frozen,vision,deadline,seed,seeds,measurements,state["history"][-1],attempt)
        data["vision_seconds"] += time.monotonic()-started
        put(frozen/f"crop_observations_{attempt+1:03}.json",measurements)

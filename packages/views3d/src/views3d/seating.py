"""Photo-estimated dimensions for a chair with continuous curved arm supports."""

from typing import Annotated

from annotated_types import Ge, Le
from pydantic import Field, FiniteFloat

from .schema import Geometry, Model, Text


class SeatingEstimate(Model):
    width_mm: Annotated[FiniteFloat, Field(ge=250, le=1400)]
    scale_note: Annotated[Text, Field(min_length=1)]
    depth: Annotated[FiniteFloat, Field(ge=.65, le=1.5)]
    seat_height: Annotated[FiniteFloat, Field(ge=.45, le=.95)]
    frame_width: Annotated[FiniteFloat, Field(ge=.045, le=.14)]
    arm_above_seat: Annotated[FiniteFloat, Field(ge=.18, le=.55)]
    back_above_arm: Annotated[FiniteFloat, Field(ge=.08, le=.55)]
    arm_rise: Annotated[FiniteFloat, Field(ge=0, le=.20)]
    arm_turn_fraction: Annotated[FiniteFloat, Field(ge=.36, le=.76)]
    back_rake: Annotated[FiniteFloat, Field(ge=0, le=.23)]
    back_panel_fraction: Annotated[FiniteFloat, Field(ge=.30, le=.67)]
    seat_boards: Annotated[int, Field(ge=1, le=5)] = 1


def seating_frame(estimate, scale_kind):
    """Build native profiles with touching faces and visual feature correspondences.

    This family uses normalized dimensions from the caller. It contains no photo
    coordinates or fitted design. The paired side arms continue down to the floor.
    """
    width = estimate.width_mm
    parameters = {"width_mm":{"initial":width,"lower":width,"upper":width}}
    derived = {}
    dimensions = SeatingEstimate.model_fields.keys()-{"width_mm","seat_boards","scale_note"}
    for name in sorted(dimensions):
        value = getattr(estimate,name)
        bounds = SeatingEstimate.model_fields[name].metadata
        lower = next(item.ge for item in bounds if isinstance(item,Ge))
        upper = next(item.le for item in bounds if isinstance(item,Le))
        radius = (upper-lower)*.30
        key = name if name.endswith("fraction") else name+"_ratio"
        parameters[key] = {"initial":value,"lower":max(lower,value-radius),"upper":min(upper,value+radius),"prior_sigma":radius*.50}
        if key != name:
            derived[name] = f"{key}*width_mm"
    derived.update({
        "half":"width_mm/2", "inside":"half-frame_width", "rear":"-depth/2", "front":"depth/2",
        "rear_inner":"rear+frame_width", "front_inner":"front-frame_width",
        "seat_bottom":"seat_height-.7*frame_width", "seat_span":"front_inner-rear_inner",
        "arm_height":"seat_height+arm_above_seat", "crest_height":"arm_height+arm_rise",
        "back_top":"arm_height+back_above_arm", "back_band":"(back_top-seat_height)*back_panel_fraction",
        "back_bottom":"back_top-back_band", "back_rake_slope":"back_rake/(back_top-seat_height)",
        "crest_y":"rear_inner+arm_turn_fraction*seat_span", "turn_z":"seat_height+.25*arm_above_seat",
        "root_top":"rear_inner-back_rake_slope*arm_above_seat",
        "root_bottom":"rear_inner-back_rake_slope*(arm_above_seat-frame_width)",
        "board_gap":".002*width_mm",
        "board_depth":f"(seat_span-({estimate.seat_boards}-1)*board_gap)/{estimate.seat_boards}",
    })
    nodes,components,features,contacts = {},{},{},[]

    def contact(a,b):
        contacts.append((a,b))

    def curve(x,kind,*yz):
        return {"kind":kind,"points":[[x,y,z] for y,z in yz]}

    def profile_part(name,segments,length):
        profile = name+"_Profile"
        nodes[profile] = {"op":"profile","segments":segments}
        nodes[name] = {"op":"extrude","profile":profile,"vector":[length,0,0]}
        components[name] = name

    def polygon(x,points):
        return [curve(x,"line",a,b) for a,b in zip(points,points[1:]+points[:1])]

    def box(name,origin,size):
        nodes[name] = {"op":"box","origin":origin,"size":size}
        components[name] = name

    def arm_edge(x, lower=False):
        root = "root_bottom" if lower else "root_top"
        z = "-frame_width" if lower else ""
        front = "front_inner" if lower else "front"
        return [curve(x,"bezier",(root,"arm_height"+z),
                      (root+"+.35*(crest_y-"+root+")","arm_height"+z),
                      ("crest_y-.22*seat_span","crest_height"+z),("crest_y","crest_height"+z)),
                curve(x,"bezier",("crest_y","crest_height"+z),
                      ("crest_y+.48*("+front+"-crest_y)","crest_height"+z),
                      (front,"turn_z+.55*(crest_height"+z+"-turn_z)"),(front,"turn_z")),
                curve(x,"line",(front,"turn_z"),(front,0))]

    rear_at_bottom = "rear-back_rake_slope*(back_bottom-seat_height)"
    profile_part("Backrest",polygon("-inside",[(rear_at_bottom,"back_bottom"),(rear_at_bottom+"+frame_width","back_bottom"),
                 ("rear_inner-back_rake","back_top"),("rear-back_rake","back_top")]),"2*inside")
    for index in range(estimate.seat_boards):
        name = f"SeatBoard{index+1}"
        box(name,["-inside",f"rear_inner+{index}*(board_depth+board_gap)","seat_bottom"],
            ["2*inside","board_depth","seat_height-seat_bottom"])

    for side,x,outer,inner in (("Left","-half","-half","-inside"),("Right","inside","half","inside")):
        arm,post,rail = (side+part for part in ("Arm","RearPost","SeatRail"))
        top, bottom = arm_edge(x), arm_edge(x,True)
        outline = top+[curve(x,"line",("front",0),("front_inner",0))]
        outline.extend({"kind":edge["kind"],"points":list(reversed(edge["points"]))} for edge in reversed(bottom))
        outline.append(curve(x,"line",("root_bottom","arm_height-frame_width"),("root_top","arm_height")))
        profile_part(arm,outline,"frame_width")
        profile_part(post,polygon(x,[("rear",0),("rear_inner",0),("rear_inner","seat_height"),
                    ("rear_inner-back_rake","back_top"),("rear-back_rake","back_top"),("rear","seat_height")]),"frame_width")
        box(rail,[x,"rear_inner","seat_height-frame_width"],["frame_width","seat_span","frame_width"])
        for a,b in ((arm,post),(arm,rail),(post,rail),(post,"Backrest")):
            contact(a,b)
        for index in range(estimate.seat_boards):
            contact(rail,f"SeatBoard{index+1}")
        end_board = "SeatBoard1"
        anchors = {
            "back_top":("Backrest",[inner,"rear-back_rake","back_top"]),
            "back_bottom":("Backrest",[inner,rear_at_bottom,"back_bottom"]),
            "frame_front":(rail,[outer,"front_inner","seat_height"]),
            "seat_rear":(end_board,[inner,"rear_inner","seat_height"]),
            "front_foot_outer":(arm,[outer,"front",0]), "front_foot_inner":(arm,[inner,"front",0]),
            "rear_foot":(post,[outer,"rear",0]),
        }
        for key,(component,point) in anchors.items():
            features[f"{key}_{side.lower()}"] = {"component":component,"point":point}
        for edge,cx,lower in (("outer",outer,False),("inner",inner,False),("underside",outer,True)):
            features[f"arm_{edge}_{side.lower()}"] = {"component":arm,"curve":arm_edge(cx,lower)}

    return Geometry.model_validate({"parameters":parameters,"derived":derived,"nodes":nodes,"components":components,
                                    "features":features,"expected_contacts":contacts,
                                    "frame":"X width, Y forward, Z up at floor.",
                                    "scale":{"parameter":"width_mm","kind":scale_kind,"note":estimate.scale_note},
                                    "assumptions":["Paired side arms and mirrored back supports are assumed.",
                                                   "User/model dimensional estimates seed the continuous-arm seating family.",
                                                   "Native contact checks enforce the assembled frame. Hidden joints are simplified."]})

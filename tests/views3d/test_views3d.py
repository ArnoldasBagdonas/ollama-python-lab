import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np
from PIL import Image
from pydantic import ValidationError

from views3d.cad import build
from views3d.cameras import project
from views3d.expressions import evaluate
from views3d.feedback import decision
from views3d.geometry import segment_points
from views3d.images import read_upload
from views3d.jobs import JobStore
from views3d.schema import Camera, Geometry, Observations, Policy


def pct(scores, **options):
    rows = [{"valid":score is not None,"score":score} for score in scores]
    return decision(rows,Policy(**options),0)


class StoppingTests(unittest.TestCase):
    def test_exact_boundary_and_insufficient_history(self):
        self.assertIsNone(pct([100,99,97])["stop_reason"])
        self.assertIsNone(pct([100,99,95,90])["stop_reason"])
        self.assertAlmostEqual(pct([100,99,95,90])["relative_improvement"],.10)

    def test_improvement_stagnation_regression(self):
        self.assertIsNone(pct([100,99,99,89])["stop_reason"])
        self.assertEqual(pct([100,99,98,97])["stop_reason"],"saturation")
        row = pct([100,98,101,103])
        self.assertEqual(row["stop_reason"],"saturation")
        self.assertEqual(row["best_attempt"],1)

    def test_failed_attempts_and_missing_baseline(self):
        self.assertIsNone(pct([None,100,None,None])["stop_reason"])
        self.assertEqual(pct([None,100,None,None,None])["stop_reason"],"saturation")
        self.assertEqual(pct([None,None],max_attempts=2)["stop_reason"],"no_valid_attempt")
        self.assertEqual(pct([100,None],max_attempts=2)["stop_reason"],"max_attempts")
        self.assertEqual(pct([0])["stop_reason"],"target_error")

    def test_timing(self):
        self.assertEqual(decision([],Policy(timeout=10),10)["stop_reason"],"timeout")
        self.assertEqual(decision([],Policy(),1,cancelled=True)["stop_reason"],"cancelled")


class ValidationTests(unittest.TestCase):
    def test_expressions_are_arithmetic_only(self):
        self.assertEqual(evaluate("max(w/2,2)-sqrt(4)",{"w":14}),5)
        for payload in ("a.b","a[0]","(1).__class__","2**40","[a for a in b]","sin(x=1)","1/0","1e309"):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                evaluate(payload,{})
        with self.assertRaises(ValueError):
            evaluate("+".join(["1"]*150),{})

    def test_limits_and_invalid_ids(self):
        for weight in (float("inf"),float("nan"),0,2):
            with self.assertRaises(ValidationError):
                Observations(items=[{"image":"img1","instance":"x","component":"part","feature":"point",
                                     "kind":"point","pixels":[(1,1)],"confidence":weight,"source":"manual"}])
        with self.assertRaises(ValidationError):
            Geometry.model_validate(geometry({"box": {"op":"transform","source":"absent","pose":{}}},{"part":"box"}))

    def test_camera_and_curves(self):
        person = Camera(projection="perspective",focal=10)
        pixels,z = project([[0,10,0],[1,10,1]],person,(100,100),{})
        np.testing.assert_allclose(pixels,[[50,50],[51,49]])
        np.testing.assert_allclose(z,[10,10])
        points = segment_points("arc",[[1,0,0],[0,1,0],[-1,0,0]],3)
        np.testing.assert_allclose(points,[[1,0,0],[0,1,0],[-1,0,0]],atol=1e-10)
        for kind in ("bezier","bspline"):
            points = segment_points(kind,[[0,0,0],[1,1,0],[2,1,0],[3,0,0]])
            np.testing.assert_array_equal(points[[0,-1]],[[0,0,0],[3,0,0]])

    def test_upload_and_owner_scope(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            shared = root/"shared"
            shared.mkdir()
            path = shared/"photo.webp"
            Image.new("RGB",(22,18),"darkblue").save(path)
            (shared/"alias.webp").symlink_to(path)
            (shared/"escape").symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError):
                read_upload(shared,"../photo.webp")
            for name in ("alias.webp","escape/shared/photo.webp"):
                with self.assertRaises(OSError):
                    read_upload(shared,name)
            one = JobStore(root/"state",shared,"a")
            two = JobStore(root/"state",shared,"b")
            job = one.create([str(path)],"repeated")["job"]
            info = one.inspect(job)["images"][0]
            self.assertEqual((info["width"],info["height"]),(22,18))
            self.assertEqual(one.crop(job,"img1",(2,3,7,9))["original_origin"],(2,3))
            with self.assertRaises(FileNotFoundError):
                two.inspect(job)
            with self.assertRaises(ValueError):
                one.crop(job,"img1",(0,0,100,100))
            with self.assertRaises(ValueError):
                one.start(job)

    def test_vision_point_shorthand_and_draft(self):
        from views3d.draft import DraftFeature, DraftPart, make_draft
        from views3d.geometry import derived_values, feature_points, numeric_nodes

        data = {"image":"img1","instance":"x","component":"mount","feature":"top","kind":"point",
                "pixels":[15,19],"source":"vision_model"}
        one = Observations(items=[data]).items[0]
        self.assertEqual(one.pixels,[(15.,19.)])
        with self.assertRaises(ValidationError):
            Observations(items=[{**data,"kind":"curve"}])
        geometry = make_draft([DraftPart(id="mount",origin=(0,0,0),size=(30,10,5))],
                              [DraftFeature(id="top",part="mount",anchor=(1,0,1))],60,"measured","Known 60 mm width")
        values = derived_values(geometry,{"overall_width":60})
        np.testing.assert_allclose(feature_points(geometry.features["top"],values),[[60,0,10]])
        np.testing.assert_allclose(numeric_nodes(geometry,values)["mount"]["size"],[60,20,10])

    def test_model_catalog_budgets_are_independent(self):
        from views3d.catalog import ModelSettings, model_settings

        name = "fixture:latest"
        legacy = {"context":{name:4096},"max_context":{name:8192}}
        self.assertEqual(model_settings(legacy,name),ModelSettings(4096,8192,300,3600))
        settings = {"execution_defaults":{"request_timeout_seconds":450,"run_timeout_seconds":1200},
                    "model_settings":{name:{"context":4096,"max_context":8192,"run_timeout_seconds":1400}}}
        self.assertEqual(model_settings(settings,name),ModelSettings(4096,8192,450,1400))
        settings["model_settings"][name]["request_timeout_seconds"] = 0
        with self.assertRaisesRegex(ValueError,"request_timeout_seconds"):
            model_settings(settings,name)

    def test_combined_configuration_validates_before_publishing_revisions(self):
        from views3d.schema import Scene

        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            Image.new("RGB",(22,18),"darkblue").save(root/"photo.png")
            store = JobStore(root/"state",root)
            job = store.create(["photo.png"],"single_view")["job"]
            scene = Scene(cameras={"img1":Camera(focal=10,projection="perspective")},
                          instances=[{"id":"fixture","image":"img1"}])
            malformed = Observations(items=[{"image":"img1","instance":"fixture","component":"part","feature":"point",
                                             "kind":"point","pixels":[(40,20)],"source":"manual"}])
            with self.assertRaises(ValueError):
                store.configure(job,scene=scene,observations=malformed)
            self.assertFalse((store.root(job)/"current.json").exists())
            self.assertFalse(list((store.root(job)/"revisions").iterdir()))

    def test_api_machine_authentication_and_schema(self):
        from fastapi.testclient import TestClient
        from views3d.server import app_for

        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            key = root/"key"
            key.write_text("test-only-key")
            client = TestClient(app_for(root,root/"jobs",key))
            self.assertEqual(client.get("/openapi.json").status_code,401)
            headers = {"Authorization":"Bearer test-only-key","X-User-Id":"user-a"}
            result = client.get("/openapi.json",headers=headers)
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.json()["paths"]["/views3d/create_job"]["post"]["operationId"],"views3d_create_job")
            Image.new("RGB",(9,9)).save(root/"upload.png")
            result = client.post("/views3d/create_job",headers=headers,json={"paths":["upload.png"]})
            self.assertEqual(result.status_code,200,result.text)
            job = result.json()["job"]
            result = client.post("/views3d/inspect_images",headers=headers,json={"job":job})
            self.assertEqual(result.status_code,200,result.text)
            self.assertTrue(Path(result.json()["images"][0]["view"]).is_file())
            self.assertEqual(client.post("/views3d/inspect_images",headers=headers|{"X-User-Id":"user-b"},
                                         json={"job":job}).status_code,404)


def geometry(nodes,components):
    first = next(iter(components))
    return dict(parameters={"width":{"initial":20,"lower":20,"upper":20}},
                scale={"kind":"assumed","parameter":"width","note":"Fixture scale"},
                frame="XYZ",nodes=nodes,components=components,
                features={"tip":{"component":first,"point":[0,0,0]}})


def profile(points):
    return {"op":"profile","segments":[{"kind":"line","points":[a,b]} for a,b in zip(points,points[1:]+points[:1])]}


@unittest.skipUnless(shutil.which(os.environ.get("VIEWS3D_FREECAD","freecadcmd")), "freecadcmd required")
class NativeTests(unittest.TestCase):
    def build(self,nodes,components):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work)/"cad"
            result = build(Geometry.model_validate(geometry(nodes,components)),{"width":20},target)
            self.assertTrue(result["valid"],result)
            self.assertTrue(result["native_reopen_valid"])
            self.assertTrue(result["step_valid"])
            for name in ("design.FCStd","design.step","design.stl","mesh.json"):
                self.assertGreater((target/name).stat().st_size,0)
            return result

    def test_editable_operations(self):
        box = {"op":"box","size":[20,20,20]}
        cylinder = {"op":"cylinder","radius":3,"height":24,"origin":[10,10,-2]}
        for op, count in (("union",1),("intersection",1),("subtract",1)):
            with self.subTest(operation=op):
                nodes = {"box":box,"cyl":cylinder,"final":{"op":op,"left":"box","right":"cyl"}}
                self.assertEqual(self.build(nodes,{"result":"final"})["solid_count"],count)

    def test_curved_seating_frame_has_required_contacts(self):
        from views3d.geometry import derived_values
        from views3d.seating import SeatingEstimate, seating_frame

        estimate = SeatingEstimate(width_mm=580,scale_note="Independent generated fixture",depth=1.00,
                                   seat_height=.74,frame_width=.073,arm_above_seat=.28,back_above_arm=.32,
                                   arm_rise=.092,arm_turn_fraction=.52,back_rake=.08,back_panel_fraction=.47,
                                   seat_boards=3)
        model = seating_frame(estimate,"assumed")
        parameter_values = derived_values(model,{key:value.initial for key,value in model.parameters.items()})
        with tempfile.TemporaryDirectory() as work:
            result = build(model,parameter_values,Path(work)/"seating")
        self.assertTrue(result["valid"],result)
        self.assertEqual(result["solid_count"],10)
        self.assertTrue(model.expected_contacts)
        self.assertEqual(result["missing_contacts"],[])
        self.assertEqual(result["overlaps"],[])
        self.assertTrue(result["step_valid"])

    def test_undeclared_solid_overlap_is_rejected(self):
        nodes = {"a":{"op":"box","size":[10,10,10]},
                 "b":{"op":"box","size":[10,10,10],"origin":[5,0,0]}}
        with tempfile.TemporaryDirectory() as work:
            result = build(Geometry.model_validate(geometry(nodes,{"base":"a","head":"b"})),
                           {"width":20},Path(work)/"invalid")
            self.assertFalse(result["valid"])
            self.assertAlmostEqual(result["overlaps"][0]["volume_mm3"],500)
            self.assertFalse(result["overlaps"][0]["allowed"])

    def test_repeat_mirror_transform(self):
        box = {"op":"box","size":[20,10,10],"origin":[1,2,3]}
        nodes = {"box":box,"flip":{"op":"mirror","source":"box"},
                 "trans":{"op":"transform","source":"flip","pose":{"translation":[-5,0,0],"angles":[0,0,.2]}},
                 "copies":{"op":"repeat","source":"trans","step":[0,25,0],"count":3}}
        r = self.build(nodes,{"pattern":"copies"})
        self.assertEqual(r["solid_count"],3)
        self.assertAlmostEqual(r["native_components"]["pattern"]["volume_mm3"],6000)

    def test_extrude_arc_and_spline(self):
        nodes={"lip":{"op":"profile","segments":[
                   {"kind":"arc","points":[[0,0,0],[5,-1,0],[10,0,0]]},
                   {"kind":"bezier","points":[[10,0,0],[11,3,0],[11,7,0],[10,10,0]]},
                   {"kind":"bspline","points":[[10,10,0],[7,11,0],[3,11,0],[0,10,0]]},
                   {"kind":"line","points":[[0,10,0],[0,0,0]]}]},
               "rim":{"op":"extrude","profile":"lip","vector":[0,0,6]}}
        self.assertEqual(self.build(nodes,{"rim":"rim"})["solid_count"],1)

    def test_revolution_sweep_and_loft(self):
        for op, nodes in {
            "revolve":{"profile":profile([[4,0,0],[9,0,0],[9,0,7],[4,0,7]]),
                       "body":{"op":"revolve","profile":"profile"}},
            "loft":{"bottom":profile([[0,0,0],[12,0,0],[12,12,0],[0,12,0]]),
                    "top":profile([[3,3,8],[9,3,8],[9,9,8],[3,9,8]]),
                    "body":{"op":"loft","profiles":["bottom","top"]}},
            "sweep":{"base":profile([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]]),
                     "track":{"op":"path","segments":[{"kind":"line","points":[[0,0,0],[0,0,8]]}]},
                     "body":{"op":"sweep","profile":"base","path":"track"}},
        }.items():
            with self.subTest(operation=op):
                self.assertEqual(self.build(nodes,{"body":"body"})["solid_count"],1)


if __name__ == "__main__":
    unittest.main()

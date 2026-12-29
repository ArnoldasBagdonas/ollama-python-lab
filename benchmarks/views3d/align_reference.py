"""Transfer held-out armchair annotations to another encoding of the same view."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import least_squares

from views3d.artifacts import digest
from views3d.jobs import put, read


def grayscale(path):
    with Image.open(path) as image:
        return np.asarray(image.convert("L"),dtype=float)


def register(original, supplied):
    old_height,old_width = original.shape
    new_height,new_width = supplied.shape
    content = np.flatnonzero(supplied.std(axis=1)>6)
    if not len(content):
        raise ValueError("The supplied image has no recognizable photo content")
    ratio = new_width/old_width
    x_stride,y_stride = max(1,old_width//180),max(1,old_height//135)
    # Build a sample grid in original-image coordinates, leaving the image boundaries out.
    y,x = np.meshgrid(np.arange(old_height//25,old_height-old_height//25,y_stride)/old_height,
                      np.arange(old_width//32,old_width-old_width//32,x_stride)/old_width,indexing="ij")
    y,x = y.ravel(),x.ravel()
    initial = np.array([new_width,0.,0.,0.,content[-1]-content[0]+1.,float(content[0]),1.,0.])
    for sigma in (10,4,1.5,.6):
        old_image = gaussian_filter(original,sigma/ratio)
        new_image = gaussian_filter(supplied,sigma)
        samples = map_coordinates(old_image,[y*old_height,x*old_width],order=1)

        def loss(parameters):
            a,b,c,d,e,f,gain,offset = parameters
            measured = map_coordinates(new_image,[d*x+e*y+f,a*x+b*y+c],order=1,mode="nearest")
            return measured*gain+offset-samples

        result = least_squares(loss,initial,loss="soft_l1",f_scale=12,x_scale="jac",max_nfev=100)
        initial = result.x
    rms = float(np.sqrt(np.mean(loss(initial)**2)))
    a,b,c,d,e,f,_,_ = initial
    affine = np.array([[a/old_width,b/old_height,c],[d/old_width,e/old_height,f]])
    if rms>8 or a<=0 or e<=0 or abs(b)>new_width*.1 or abs(d)>new_height*.1:
        raise ValueError(f"Images did not register as the same view (intensity RMSE {rms:.2f}/255)")
    return affine,rms


def transfer(reference, affine, size):
    def point(pair):
        return (affine@[*pair,1.]).tolist()

    for item in reference["landmarks"]:
        item["used_pixel"] = point(item["used_pixel"])
    for item in reference["traces"]:
        item["pixels"] = [point(pair) for pair in item["pixels"]]
    for name,(left,top,right,bottom) in reference["crop_bounds_xyxy"].items():
        pixels = np.array([point((x,y)) for x in (left,right) for y in (top,bottom)])
        reference["crop_bounds_xyxy"][name] = [*pixels.min(axis=0).tolist(),*pixels.max(axis=0).tolist()]
    reference["size"] = list(size)
    return reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original",type=Path,required=True)
    parser.add_argument("--supplied",type=Path,required=True)
    parser.add_argument("--reference",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    original,supplied = grayscale(args.original),grayscale(args.supplied)
    reference = read(args.reference)
    if tuple(reference["size"])!=original.shape[::-1]:
        raise ValueError("Reference annotations were authored for a different source size")
    affine,rms = register(original,supplied)
    remapped = transfer(reference,affine,supplied.shape[::-1])
    remapped["registration"] = {"affine_pixel_matrix":affine.tolist(),"texture_rmse_255":rms,
                                "source_image_sha256":digest(args.original),"target_image_sha256":digest(args.supplied),
                                "warning":"For evaluation only. Never pass these transferred annotations to a reconstruction model."}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    put(args.output,remapped)
    print(f"Registered the held-out reference. Texture RMSE {rms:.2f}/255.")


if __name__=="__main__":
    main()

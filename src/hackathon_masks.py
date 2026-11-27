"""Refine the 11-class traffic masks before they reach the review."""

import cv2
import numpy as np


GUIDELINE_NAME = "Guideline_Hackathon_11Class_CVAT_V2.md"
CAR_PROMPTS = ("car", "pickup truck")
BUS_PROMPTS = ("bus", "coach bus")


def mask_bounds(mask):
    y, x = np.nonzero(mask)
    return (int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1) if x.size else None


def distinct_masks(masks, minimum_side):
    kept, bounds = [], []
    for mask in masks:
        box = mask_bounds(mask)
        if box is None or min(box[2] - box[0], box[3] - box[1]) < minimum_side:
            continue
        area = mask.sum()
        duplicate = False
        for other, other_box, other_area in bounds:
            x0, y0 = max(box[0], other_box[0]), max(box[1], other_box[1])
            x1, y1 = min(box[2], other_box[2]), min(box[3], other_box[3])
            if x1 <= x0 or y1 <= y0:
                continue
            shared = np.count_nonzero(mask[y0:y1, x0:x1] & other[y0:y1, x0:x1])
            if shared / (area + other_area - shared) >= .55 or shared / min(area, other_area) >= .88:
                duplicate = True
                break
        if not duplicate:
            kept.append(mask)
            bounds.append((mask, box, area))
    return kept


def bus_interiors(masks):
    for mask in masks:
        box = mask_bounds(mask)
        if box is None:
            continue
        left, top, right, bottom = box
        region = mask[top:bottom, left:right].astype(np.uint8)
        if min(region.shape) < 12:
            continue
        # Filling enclosed holes covers windows even when the bus mask excludes glass.
        contours, _ = cv2.findContours(region, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        filled = cv2.drawContours(np.zeros_like(region), contours, -1, 1, cv2.FILLED)
        margin = max(2, round(min(region.shape) * .035))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1, 2 * margin + 1))
        interior = cv2.erode(filled, kernel, borderType=cv2.BORDER_CONSTANT, borderValue=0)
        yield box, interior.astype(bool)


def in_bus(mask, bounds, interiors):
    left, top, right, bottom = bounds
    area = mask.sum()
    if not area:
        return False
    for (x0, y0, x1, y1), interior in interiors:
        if not (x0 <= left < right <= x1 and y0 <= top < bottom <= y1):
            continue
        # Keep pedestrians extending toward the wheels or outside the body.
        if bottom > y0 + .88 * (y1 - y0):
            continue
        if np.count_nonzero(mask[top:bottom, left:right] &
                            interior[top-y0:bottom-y0, left-x0:right-x0]) >= .95 * area:
            return True
    return False


def propose_masks(detector, image, prompts, mask_labels, threshold):
    """Return (mask batches, suppressed passengers) for this guideline."""
    active = {label: prompt for prompt, label in mask_labels.items()}
    car = active.get("Car")
    bus = active.get("Bus")
    pedestrian = active.get("Pedestrian")
    car_sources = tuple(dict.fromkeys((car, *CAR_PROMPTS))) if car else ()
    bus_sources = tuple(dict.fromkeys((bus, *BUS_PROMPTS))) if bus and pedestrian else BUS_PROMPTS if pedestrian else ()
    queries = tuple(dict.fromkeys((*prompts, *car_sources, *bus_sources)))
    scores = {name: max(min(.1, threshold), threshold * .68) for name in CAR_PROMPTS if name in car_sources}
    scores.update({name: max(min(.1, threshold), threshold * .84)
                   for name in BUS_PROMPTS if name in bus_sources and name != bus})
    predictions = dict(detector.predict(image, queries, threshold, prompt_thresholds=scores))
    minimum_side = .0125 * max(image.size)

    def collect(sources):
        return distinct_masks((np.asarray(mask, dtype=bool) for prompt in sources
                               for mask in predictions.get(prompt, ())), minimum_side)

    cars = collect(car_sources)
    if car:
        predictions[car] = cars
    removed = 0
    if pedestrian:
        people = collect((pedestrian,))
        interiors = list(bus_interiors(collect(bus_sources)))
        outside = [mask for mask in people if not in_bus(mask, mask_bounds(mask), interiors)]
        predictions[pedestrian] = outside
        removed = len(people) - len(outside)
    return [(name, predictions.get(name, [])) for name in prompts], removed

import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hackathon_masks import propose_masks


class Predictions:
    def __init__(self, masks):
        self.masks = masks

    def predict(self, image, prompts, threshold, *, prompt_thresholds):
        self.thresholds = prompt_thresholds
        for prompt in prompts:
            yield prompt, self.masks.get(prompt, [])


def rectangle(left, top, right, bottom):
    mask = np.zeros((100, 160), dtype=bool)
    mask[top:bottom, left:right] = True
    return mask


class HackathonMasksTest(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (160, 100))

    def test_recovers_car_and_pickup_without_duplicate_instances(self):
        original = rectangle(1, 15, 28, 40)
        close_duplicate = rectangle(2, 15, 29, 40)
        adjacent = rectangle(21, 25, 49, 47)
        pickup = rectangle(80, 10, 110, 40)
        small = rectangle(140, 10, 141, 15)
        detector = Predictions({"legacy car": [original], "car": [close_duplicate, adjacent, small],
                                "pickup truck": [pickup]})
        labels = {"legacy car": "Car"}
        results, removed = propose_masks(detector, self.image, labels, labels, .5)
        self.assertEqual([prompt for prompt, _ in results], list(labels))
        self.assertLess(detector.thresholds["car"], .5)
        np.testing.assert_array_equal(results[0][1], [original, adjacent, pickup])
        self.assertEqual(removed, 0)

    def test_bus_windows_filtered_in_pedestrian_only_run(self):
        bus = rectangle(20, 15, 140, 80)
        bus[23:45, 34:118] = False
        seated = rectangle(40, 25, 49, 43)
        outside = rectangle(12, 25, 29, 68)
        by_wheels = rectangle(92, 45, 104, 78)
        near_door = rectangle(109, 31, 127, 83)
        detector = Predictions({"bus": [bus], "person": [seated, outside, by_wheels, near_door]})
        labels = {"person": "Pedestrian"}
        results, removed = propose_masks(detector, self.image, labels, labels, .5)
        self.assertEqual(removed, 1)
        self.assertEqual([prompt for prompt, _ in results], ["person"])
        np.testing.assert_array_equal(results[0][1], [outside, by_wheels, near_door])
